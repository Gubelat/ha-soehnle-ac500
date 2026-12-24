"""AC500 wire format. No Home Assistant or Bluetooth imports here.

Command:  aa 03 <op> <arg1> <arg2> <sum> ee
Status:   aa 0d a0 <kind> fan timer flags pm(2) ?? temp total(2) used(2) <sum> ee
Kind is 0x2n; n seems to follow the air quality (0x21 clean, 0x24 at 328 ug/m3).
The checksum is the sum of all bytes between 0xaa and the checksum itself.

Sources: iPhone captures (github.com/Meaxl/AC500_bl-reverse-engineering) and the
session handshake documented by github.com/narolinus/soehnle-ac500 (MIT).
"""

from __future__ import annotations

from dataclasses import dataclass, replace

SPEED_COUNT = 4
TIMER_HOURS = (0, 2, 4, 8)

KIND_HELD = 0x20  # after a long time unplugged: ignores remote commands


def frame(op: int, arg1: int = 0, arg2: int = 0) -> bytes:
    """Build a command frame."""
    return bytes((0xAA, 0x03, op, arg1, arg2, (0x03 + op + arg1 + arg2) & 0xFF, 0xEE))


# Session handling. A2 00 02 is what the PURIFIER answers; never send it.
HELLO = frame(0xAF, 0, 1)
REQUEST_STATUS = frame(0xA2, 0, 3)
PAIR_ACK = frame(0xA2, 0, 2)
PAIR_FINISH = frame(0xA2, 0, 1)


def power(on: bool) -> bytes:
    """Power on or off."""
    return frame(0x01, 0, int(on))


def speed(index: int) -> bytes:
    """Fan speed, 0 (low) to 3 (turbo)."""
    if not 0 <= index < SPEED_COUNT:
        raise ValueError(f"invalid speed {index}")
    return frame(0x02, 0, index)


def uvc(on: bool) -> bytes:
    """UV-C lamp."""
    return frame(0x03, 0, int(on))


def timer(hours: int) -> bytes:
    """Off timer in hours, 0 to clear."""
    if hours not in TIMER_HOURS:
        raise ValueError(f"invalid timer {hours}")
    return frame(0x04, 0, hours)


def auto(on: bool) -> bytes:
    """Automatic mode."""
    return frame(0x05, 0, int(on))


def night(on: bool) -> bytes:
    """Night mode."""
    return frame(0x06, 0, int(on))


def buzzer(on: bool) -> bytes:
    """Key and status beeps."""
    return frame(0x08, 0, int(on))


# Frames for a goal, given the current status: only what is still missing.
# In night mode the purifier takes "auto on" and "power off" merely as "night
# off", so night mode is left explicitly first. Night mode ends auto mode by
# itself. Switched off, it takes neither mode, so they switch it on.


def goal_off(status: AC500Status) -> list[bytes]:
    """Switch off."""
    return [*([night(False)] if status.night else []), power(False)]


def goal_speed(status: AC500Status, index: int) -> list[bytes]:
    """Run at a fixed speed."""
    return [
        *([] if status.power else [power(True)]),
        *([night(False)] if status.night else []),
        *([auto(False)] if status.auto else []),
        *([] if status.speed == index and not status.auto else [speed(index)]),
    ]


def goal_auto(status: AC500Status) -> list[bytes]:
    """Run in automatic mode."""
    return [
        *([] if status.power else [power(True)]),
        *([night(False)] if status.night else []),
        *([] if status.auto and not status.night else [auto(True)]),
    ]


def goal_night(status: AC500Status) -> list[bytes]:
    """Run in night mode at the lowest speed.

    The purifier itself keeps whatever speed was running, so it is set first.
    """
    if is_night(status):
        return []
    return [
        *([] if status.power else [power(True)]),
        *([] if status.speed == 0 else goal_speed(replace(status, power=True), 0)),
        *([night(True)] if status.speed or not status.night else []),
    ]


def is_night(status: AC500Status) -> bool:
    """Whether night mode runs at the lowest speed."""
    return status.power and status.night and status.speed == 0


def is_auto(status: AC500Status) -> bool:
    """Whether automatic mode runs."""
    return status.power and status.auto and not status.night


@dataclass(frozen=True, slots=True)
class AC500Status:
    """One decoded live status."""

    held: bool
    speed: int
    timer_hours: int
    power: bool
    uvc: bool
    buzzer: bool
    auto: bool
    night: bool
    pm25: float
    temperature: float
    filter_total_hours: int
    filter_used_hours: int

    @property
    def filter_remaining_hours(self) -> int:
        """Hours left on the filter."""
        return max(0, self.filter_total_hours - self.filter_used_hours)

    @property
    def filter_used_percent(self) -> float | None:
        """Share of the filter life that is used up."""
        if not self.filter_total_hours:
            return None
        return round(self.filter_used_hours / self.filter_total_hours * 100, 1)


def parse_status(data: bytes) -> AC500Status | None:
    """Decode a live status; None for any other or damaged frame."""
    if len(data) != 17 or data[:3] != b"\xaa\x0d\xa0" or data[-1] != 0xEE:
        return None
    if data[3] & 0xF0 != 0x20 or sum(data[1:-2]) & 0xFF != data[-2]:
        return None
    flags = data[6]
    return AC500Status(
        held=data[3] == KIND_HELD,
        speed=data[4],
        timer_hours=data[5] if flags & 0x04 else 0,
        power=bool(flags & 0x01),
        uvc=bool(flags & 0x02),
        buzzer=bool(flags & 0x08),
        auto=bool(flags & 0x20),
        night=bool(flags & 0x40),
        pm25=int.from_bytes(data[7:9], "big") / 10,
        temperature=data[10] / 10,
        filter_total_hours=int.from_bytes(data[11:13], "big"),
        filter_used_hours=int.from_bytes(data[13:15], "big"),
    )
