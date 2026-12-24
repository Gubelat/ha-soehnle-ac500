"""Bluetooth session with one AC500."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import contextlib
import logging

from bleak.exc import BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection

from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from . import protocol
from .const import (
    CONFIRM_TIMEOUT,
    CONNECT_TIMEOUTS,
    DEAD_AFTER,
    DOMAIN,
    FIRST_FRAME_TIMEOUT,
    FRESH_STATUS,
    HELLO_INTERVAL,
    NOT_VISIBLE_DELAY,
    PAIR_INTERVAL,
    PAIR_TIMEOUT,
    QUICK_CONFIRM_TIMEOUT,
    REAPPEAR_TIMEOUT,
    RETRY_DELAYS,
    SETTLE_DELAY,
    STABLE_SESSION,
    UNAVAILABLE_AFTER,
    UUID_ACK,
    UUID_LIVE,
    UUID_WRITE,
)
from .protocol import AC500Status, parse_status

_LOGGER = logging.getLogger(__name__)


class AC500Error(HomeAssistantError):
    """An operation failed; the key names the translated message."""

    def __init__(self, key: str, detail: str = "") -> None:
        """Initialize the error."""
        super().__init__(
            f"{key}: {detail}" if detail else key,
            translation_domain=DOMAIN,
            translation_key=key,
            translation_placeholders={"detail": detail},
        )
        self.key = key


class AC500Client:
    """Keeps a session open, rebuilds it when it drops, and sends commands.

    Two habits of the purifier shape this (measured by github.com/alon-pilosoph/tars):
    it hangs up about 13 seconds after the last hello, so hellos keep the session
    up; and it reliably takes commands only as the first request on a connection,
    so a request refused on a used connection is repeated on a fresh one.

    If it keeps hanging up anyway, the back-off turns the permanent session into
    a short visit every five minutes.
    """

    def __init__(
        self, hass: HomeAssistant, address: str, on_update: Callable[[], None]
    ) -> None:
        """Initialize the client."""
        self._hass = hass
        self._address = address
        self._on_update = on_update
        self._client: BleakClientWithServiceCache | None = None
        self._lock = asyncio.Lock()
        self._frame = asyncio.Event()
        self._ack = asyncio.Event()
        self._dropped = asyncio.Event()
        self._last_frame_at: float | None = None
        self._session_start = 0.0
        self._used = False
        self._hung_up_at = float("-inf")
        self._short_sessions = 0
        self._logged_problem: str | None = None
        self.status: AC500Status | None = None
        self.last_session_seconds: int | None = None
        self.problem: str | None = None

    # -- state ---------------------------------------------------------------

    @property
    def connected(self) -> bool:
        """Whether a session is open."""
        return self._client is not None and self._client.is_connected

    @property
    def available(self) -> bool:
        """Whether the last known state is recent enough to show."""
        return self.status is not None and self._silence() < UNAVAILABLE_AFTER

    def _now(self) -> float:
        return self._hass.loop.time()

    def _silence(self) -> float:
        if self._last_frame_at is None:
            return float("inf")
        return self._now() - self._last_frame_at

    # -- background session ----------------------------------------------------

    async def run(self) -> None:
        """Hold the session open until cancelled."""
        while True:
            if not self.connected:
                try:
                    async with self._lock:
                        await self._open()
                except AC500Error as err:
                    self._set_problem(err)
                    await asyncio.sleep(
                        NOT_VISIBLE_DELAY
                        if err.key == "not_visible"
                        else self._retry_delay()
                    )
                    continue

            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._dropped.wait(), HELLO_INTERVAL)
            if not self.connected:
                await asyncio.sleep(self._retry_delay())
                continue
            async with self._lock:
                silence = self._silence()
                if silence > DEAD_AFTER:
                    _LOGGER.debug("%s: silent for %.0fs", self._address, silence)
                    await self._close()
                    continue
                with contextlib.suppress(AC500Error):
                    await self._hello()

    def _retry_delay(self) -> float:
        index = max(1, min(self._short_sessions, len(RETRY_DELAYS)))
        return RETRY_DELAYS[index - 1]

    def _set_problem(self, err: AC500Error) -> None:
        """Log a lasting problem once, not on every retry."""
        self.problem = err.key
        level = logging.DEBUG if self._logged_problem == err.key else logging.WARNING
        self._logged_problem = err.key
        _LOGGER.log(level, "%s: %s", self._address, err)
        self._on_update()

    async def stop(self) -> None:
        """Close the session."""
        async with self._lock:
            await self._close()

    # -- commands --------------------------------------------------------------

    async def command(
        self,
        frames: Callable[[AC500Status], list[bytes]],
        done: Callable[[AC500Status], bool],
    ) -> None:
        """Reach a goal and return once the purifier reports it.

        `frames` is asked at the moment of sending, so that a request that had to
        wait for another one starts from what that one achieved.
        """
        async with self._lock:
            if (
                self.connected
                and self.status is not None
                and self._silence() < FRESH_STATUS
                and done(self.status)
            ):
                return
            # A connection that has carried a request may refuse the next one, but
            # often takes it, and connecting again makes the purifier beep.
            if self.connected and self._used:
                with contextlib.suppress(AC500Error):
                    if await self._request(frames, done, QUICK_CONFIRM_TIMEOUT):
                        return
                    _LOGGER.debug("%s: refused on a used connection", self._address)
            error = AC500Error("not_confirmed")
            for _ in range(2):
                try:
                    if self._used:
                        await self._close(planned=True)
                    await self._open()
                    if await self._request(frames, done, CONFIRM_TIMEOUT):
                        return
                    error = AC500Error("not_confirmed")
                except AC500Error as err:
                    if err.key in ("held", "not_visible"):
                        raise
                    error = err
                    await self._close()
            if (
                error.key == "not_confirmed"
                and self.status is not None
                and not self.status.power
                and protocol.power(True) not in frames(self.status)
            ):
                raise AC500Error("powered_off")
            raise error

    async def _request(
        self,
        frames: Callable[[AC500Status], list[bytes]],
        done: Callable[[AC500Status], bool],
        timeout: float,  # noqa: ASYNC109
    ) -> bool:
        """Send one request over the open connection; whether it took effect."""
        if self.status is None:
            raise AC500Error("no_status")
        if self.status.held:
            raise AC500Error("held")
        self._used = True
        await self._hello()
        for data in frames(self.status):
            await self._write(data)
            await asyncio.sleep(0.15)
        return await self._confirmed(done, timeout)

    async def _confirmed(
        self,
        done: Callable[[AC500Status], bool],
        timeout: float,  # noqa: ASYNC109
    ) -> bool:
        """Wait for a status received from now on that satisfies `done`."""
        deadline = self._now() + timeout
        while (left := deadline - self._now()) > 0:
            self._frame.clear()
            try:
                await asyncio.wait_for(self._frame.wait(), left)
            except TimeoutError:
                break
            if self.status is not None and done(self.status):
                return True
        return False

    async def _hello(self) -> None:
        """Open or prolong the control session; the app sends it twice."""
        await self._write(protocol.HELLO)
        await asyncio.sleep(0.12)
        await self._write(protocol.HELLO)
        await asyncio.sleep(0.12)

    async def pair(self) -> None:
        """Run the handshake the app does once; needs the key on the purifier."""
        async with self._lock:
            await self._open()
            assert self._client is not None
            self._used = True
            self._ack.clear()
            try:
                await self._client.start_notify(
                    UUID_ACK, self._handle_ack, bluez={"use_start_notify": True}
                )
            except (BleakError, TimeoutError, EOFError) as err:
                raise AC500Error("connection_failed", str(err)) from err
            try:
                deadline = self._now() + PAIR_TIMEOUT
                while self._now() < deadline:
                    await self._write(protocol.REQUEST_STATUS)
                    with contextlib.suppress(TimeoutError):
                        await asyncio.wait_for(self._ack.wait(), PAIR_INTERVAL)
                        await self._write(protocol.PAIR_FINISH)
                        await asyncio.sleep(0.3)
                        await self._write(protocol.HELLO)
                        _LOGGER.info("%s: pairing confirmed", self._address)
                        return
                raise AC500Error("pair_timeout")
            finally:
                if self.connected:
                    with contextlib.suppress(Exception):
                        await self._client.stop_notify(UUID_ACK)

    # -- link --------------------------------------------------------------------

    def _find_device(self):
        return bluetooth.async_ble_device_from_address(
            self._hass, self._address, connectable=True
        )

    async def _wait_visible(self):
        """Return the device; just after hanging up, wait for it to reappear."""
        while (device := self._find_device()) is None:
            if self._now() - self._hung_up_at > REAPPEAR_TIMEOUT:
                raise AC500Error("not_visible")
            await asyncio.sleep(0.25)
        return device

    async def _connect(self) -> BleakClientWithServiceCache:
        """Connect, giving up and repeating a try that hangs."""
        settle = SETTLE_DELAY - (self._now() - self._hung_up_at)
        if settle > 0:
            await asyncio.sleep(settle)
        error: Exception | None = None
        for limit in CONNECT_TIMEOUTS:
            device = await self._wait_visible()
            started = self._now()
            try:
                async with asyncio.timeout(limit):
                    client = await establish_connection(
                        BleakClientWithServiceCache,
                        device,
                        f"AC500 {self._address}",
                        self._handle_disconnect,
                        max_attempts=3,
                    )
            except (BleakError, TimeoutError, EOFError) as err:
                error = err
                _LOGGER.debug(
                    "%s: no connection after %.1fs: %s %s",
                    self._address,
                    self._now() - started,
                    type(err).__name__,
                    err,
                )
                continue
            _LOGGER.debug(
                "%s: connected in %.1fs", self._address, self._now() - started
            )
            return client
        self._short_sessions += 1
        raise AC500Error("connection_failed", str(error) or "timeout") from error

    async def _open(self) -> None:
        """Make sure a session is open and has delivered a status."""
        if self.connected:
            return
        client = await self._connect()
        self._client = client
        self._used = False
        self._session_start = self._now()
        self._dropped.clear()
        self._frame.clear()
        try:
            await client.start_notify(
                UUID_LIVE, self._handle_live, bluez={"use_start_notify": True}
            )
            await self._hello()
            await asyncio.wait_for(self._frame.wait(), FIRST_FRAME_TIMEOUT)
        except (BleakError, EOFError) as err:
            await self._close()
            raise AC500Error("connection_failed", str(err)) from err
        except TimeoutError as err:
            await self._close()
            raise AC500Error("no_status") from err
        except BaseException:
            await self._close()
            raise
        if self._logged_problem:
            _LOGGER.info("%s: connected again", self._address)
        self._logged_problem = None
        self.problem = None
        self._on_update()

    async def _close(self, *, planned: bool = False) -> None:
        """Hang up. A planned close is not booked as a lost session."""
        client = self._client
        if client is None:
            return
        if planned:
            _LOGGER.debug("%s: replacing the used connection", self._address)
            self._client = None
        with contextlib.suppress(BleakError, TimeoutError, EOFError):
            await client.disconnect()
        self._hung_up_at = self._now()
        self._session_ended(client)

    async def _write(self, data: bytes) -> None:
        if not self.connected:
            raise AC500Error("connection_failed", "link dropped")
        assert self._client is not None
        _LOGGER.debug("%s: TX %s", self._address, data.hex())
        try:
            await self._client.write_gatt_char(UUID_WRITE, data, response=True)
        except (BleakError, TimeoutError, EOFError) as err:
            raise AC500Error("connection_failed", str(err)) from err

    # -- callbacks -----------------------------------------------------------------

    def _handle_disconnect(self, client: BleakClientWithServiceCache) -> None:
        self._session_ended(client)

    def _session_ended(self, client: BleakClientWithServiceCache) -> None:
        """Book the end of a session, once per session."""
        if client is not self._client:
            return
        self._client = None
        seconds = self._now() - self._session_start
        self.last_session_seconds = round(seconds)
        self._short_sessions = (
            1 if seconds >= STABLE_SESSION else self._short_sessions + 1
        )
        _LOGGER.debug("%s: session ended after %.1fs", self._address, seconds)
        self._dropped.set()
        self._on_update()

    def _handle_live(self, _char, raw: bytearray) -> None:
        data = bytes(raw)
        status = parse_status(data)
        if status is None:
            _LOGGER.debug("%s: ignored frame %s", self._address, data.hex())
            return
        was_available = self.available
        changed = status != self.status
        self.status = status
        self._last_frame_at = self._now()
        self._frame.set()
        if changed or not was_available:
            _LOGGER.debug("%s: RX %s", self._address, data.hex())
            self._on_update()

    def _handle_ack(self, _char, raw: bytearray) -> None:
        _LOGGER.debug("%s: EF03 %s", self._address, bytes(raw).hex())
        if bytes(raw) == protocol.PAIR_ACK:
            self._ack.set()
