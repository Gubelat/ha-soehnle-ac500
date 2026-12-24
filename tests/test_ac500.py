import asyncio
from unittest.mock import patch

import pytest
from bleak.exc import BleakError
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.soehnle_ac500 import ble_client as bc
from custom_components.soehnle_ac500 import protocol as p

MAC = "48:87:2D:00:00:01"
M = "custom_components.soehnle_ac500.ble_client"


class Dev:
    """Simulated purifier: takes commands only after AF 00 01; reports periodically."""

    def __init__(s):
        s.st = dict(speed=0, timer=0, flags=0x89)
        s.kind = 0x21
        s.visible = True
        s.life = None
        s.writes = []
        s.sessions = 0
        s.fail = 0
        s.hang = 0
        s.night_needs_power = False
        s.one_shot = False
        s.ignore = False
        s.ack = False
        s.mute = False
        s.timeouts = 0

    def frame(s):
        b = bytes(
            [
                0xAA,
                0x0D,
                0xA0,
                s.kind,
                s.st["speed"],
                s.st["timer"],
                s.st["flags"],
                0,
                0x15,
                0,
                0xCE,
                0x10,
                0xE0,
                2,
                0xC2,
            ]
        )
        return b + bytes([sum(b[1:]) & 255, 0xEE])


class Cli:
    def __init__(s, d, cb):
        s.d = d
        s.cb = cb
        s.is_connected = True
        s.n = {}
        s.ctl = False
        s.spent = 0
        s.last = asyncio.get_running_loop().time()
        s.t = asyncio.ensure_future(s.run())
        d.sessions += 1
        d.cur = s

    async def run(s):
        t0 = asyncio.get_running_loop().time()
        while s.is_connected:
            await asyncio.sleep(0.02)
            if asyncio.get_running_loop().time() - s.last > 1.2:
                s.d.timeouts += 1
                s.drop()
                return
            if s.d.life and asyncio.get_running_loop().time() - t0 > s.d.life:
                s.drop()
                return
            if bc.UUID_LIVE in s.n and not s.d.mute:
                s.n[bc.UUID_LIVE](None, bytearray(s.d.frame()))

    def drop(s):
        if s.is_connected:
            s.is_connected = False
            s.cb(s)

    async def start_notify(s, u, cb, **k):
        s.n[u] = cb

    async def stop_notify(s, u):
        s.n.pop(u, None)

    async def disconnect(s):
        s.drop()
        s.t.cancel()

    async def write_gatt_char(s, u, data, response):
        if not s.is_connected:
            raise BleakError("gone")
        d = s.d
        d.writes.append(bytes(data))
        op, arg = data[2], data[4]
        assert data != p.PAIR_ACK
        if op == 0xAF:
            s.ctl = True
            s.last = asyncio.get_running_loop().time()
            if s.spent and d.one_shot:
                s.spent = 2
        elif op == 0xA2:
            if arg == 3 and d.ack and bc.UUID_ACK in s.n:
                s.n[bc.UUID_ACK](None, bytearray(p.PAIR_ACK))
        elif s.ctl and s.spent < 2 and not d.ignore and d.kind != 0x20:
            s.spent = 1
            f = d.st["flags"]
            if op == 6 and not f & 1 and d.night_needs_power:
                return
            bit = {1: 1, 3: 2, 5: 0x20, 6: 0x40, 8: 8}.get(op)
            if op in (5, 6) and arg and not f & 1:
                return
            if (op == 5 and arg or op == 1 and not arg) and f & 0x40:
                d.st["flags"] = f & ~0x40
                return
            if bit:
                d.st["flags"] = f | bit if arg else f & ~bit
            if op == 6 and arg:
                d.st["flags"] &= ~0x20
            if op == 2:
                d.st["speed"] = arg
            if op == 4:
                d.st["timer"] = arg
                d.st["flags"] = f | 4 if arg else f & ~4


@pytest.fixture(autouse=True)
def _c(enable_custom_integrations):
    yield


@pytest.fixture
def dev():
    return Dev()


@pytest.fixture
async def entry(hass, dev):
    for c in ("bluetooth", "bluetooth_adapters"):
        hass.config.components.add(c)

    async def est(cls, device, name, cb, **k):
        if dev.hang:
            dev.hang -= 1
            await asyncio.sleep(30)
        if dev.fail:
            dev.fail -= 1
            raise BleakError("connect failed")
        return Cli(dev, cb)

    e = MockConfigEntry(
        domain="soehnle_ac500",
        title="AC",
        unique_id=MAC,
        data={"address": MAC, "name": "Luftreiniger"},
    )
    e.add_to_hass(hass)
    r = er.async_get(hass)
    for dom, s in (
        ("sensor", "ef04_pair2"),
        ("sensor", "ffd2_raw_hex"),
        ("binary_sensor", "buzzer"),
        ("sensor", "fff1_raw_hex"),
    ):
        r.async_get_or_create(dom, "soehnle_ac500", f"{e.entry_id}_{s}", config_entry=e)
    r.async_get_or_create(
        "sensor",
        "soehnle_ac500",
        f"{e.entry_id}_pm25",
        config_entry=e,
        suggested_object_id="alt_pm",
    )
    with (
        patch(f"{M}.establish_connection", est),
        patch(
            f"{M}.bluetooth.async_ble_device_from_address",
            lambda *a, **k: object() if dev.visible else None,
        ),
        patch(f"{M}.RETRY_DELAYS", (0.05, 0.1, 0.2, 0.3, 0.4)),
        patch(f"{M}.NOT_VISIBLE_DELAY", 0.05),
        patch(f"{M}.CONFIRM_TIMEOUT", 0.3),
        patch(f"{M}.HELLO_INTERVAL", 0.15),
        patch(f"{M}.QUICK_CONFIRM_TIMEOUT", 0.1),
        patch(f"{M}.CONNECT_TIMEOUTS", (0.2, 0.2, 0.3)),
        patch(f"{M}.SETTLE_DELAY", 0.02),
        patch(f"{M}.REAPPEAR_TIMEOUT", 0.5),
        patch(f"{M}.DEAD_AFTER", 0.5),
        patch(f"{M}.PAIR_TIMEOUT", 0.4),
        patch(f"{M}.PAIR_INTERVAL", 0.1),
        patch(f"{M}.FIRST_FRAME_TIMEOUT", 0.5),
    ):
        yield e
        if e.state.recoverable or e.state.value == "loaded":
            await hass.config_entries.async_unload(e.entry_id)
        await asyncio.sleep(0.05)


async def up(hass, e, t=0.6):
    assert await hass.config_entries.async_setup(e.entry_id)
    await asyncio.sleep(t)
    await hass.async_block_till_done()


def eid(hass, e, dom, s):
    return er.async_get(hass).async_get_entity_id(
        dom, "soehnle_ac500", f"{e.entry_id}_{s}"
    )


async def call(hass, d, s, i, **k):
    await hass.services.async_call(d, s, {"entity_id": i, **k}, blocking=True)


async def test_states_and_cleanup(hass, entry, dev):
    await up(hass, entry)
    g = lambda d, s: hass.states.get(eid(hass, entry, d, s)).state
    assert g("sensor", "pm25") == "2.1" and g("sensor", "temperature") == "20.6"
    assert (
        g("sensor", "filter_used_hours") == "706"
        and g("sensor", "filter_remaining_hours") == "3614"
    )
    assert (
        g("sensor", "air_quality") == "good"
        and g("binary_sensor", "connectivity") == "on"
    )
    assert g("switch", "buzzer") == "on" and g("fan", "fan") == "on"
    assert eid(hass, entry, "sensor", "pm25") == "sensor.alt_pm"
    for d, s in (
        ("sensor", "ef04_pair2"),
        ("sensor", "ffd2_raw_hex"),
        ("sensor", "fff1_raw_hex"),
        ("binary_sensor", "buzzer"),
    ):
        assert eid(hass, entry, d, s) is None
    assert dev.sessions == 1 and dev.writes[0] == p.HELLO


@pytest.mark.parametrize("one_shot", [False, True])
async def test_commands(hass, entry, dev, one_shot):
    dev.one_shot = one_shot
    await up(hass, entry)
    f = eid(hass, entry, "fan", "fan")
    await call(hass, "fan", "set_preset_mode", f, preset_mode="auto")
    assert hass.states.get(f).attributes["preset_mode"] == "auto"
    await call(hass, "fan", "set_percentage", f, percentage=75)
    a = hass.states.get(f).attributes
    assert a["percentage"] == 75 and a["preset_mode"] is None and dev.st["speed"] == 2
    await call(hass, "fan", "turn_off", f)
    assert hass.states.get(f).state == "off"
    await call(hass, "fan", "turn_on", f, percentage=100)
    assert hass.states.get(f).attributes["percentage"] == 100
    for s in ("uvc", "night", "buzzer", "auto", "power"):
        i = eid(hass, entry, "switch", s)
        for on in ("on", "off"):
            await call(hass, "switch", f"turn_{on}", i)
            assert hass.states.get(i).state == on
    t = eid(hass, entry, "select", "timer")
    for o in ("8h", "2h", "off"):
        await call(hass, "select", "select_option", t, option=o)
        assert hass.states.get(t).state == o
    assert (
        (dev.sessions > 5) is one_shot
        and (one_shot or dev.sessions == 1)
        and dev.timeouts == 0
    )
    assert (
        hass.states.get(eid(hass, entry, "sensor", "last_session")).state == "unknown"
    )


async def test_hellos_hold_session(hass, entry, dev):
    await up(hass, entry, 3)
    assert (
        dev.sessions == 1 and dev.timeouts == 0 and p.REQUEST_STATUS not in dev.writes
    )


async def test_drops_keep_state_and_commands_reconnect(hass, entry, dev):
    dev.life = 0.5
    await up(hass, entry, 2.5)
    assert dev.sessions >= 2 and hass.states.get("sensor.alt_pm").state == "2.1"
    dev.life = None
    dev.cur.drop()
    n = dev.sessions
    i = eid(hass, entry, "switch", "uvc")
    await call(hass, "switch", "turn_on", i)
    assert hass.states.get(i).state == "on" and dev.sessions == n + 1


async def test_errors(hass, entry, dev):
    await up(hass, entry)
    i = eid(hass, entry, "switch", "uvc")

    async def key():
        with pytest.raises(HomeAssistantError) as e:
            await call(hass, "switch", "turn_on", i)
        return e.value.translation_key

    dev.ignore = True
    assert await key() == "not_confirmed"
    dev.ignore = False
    dev.kind = 0x20
    await asyncio.sleep(0.1)
    assert await key() == "held"
    dev.kind = 0x21
    dev.visible = False
    dev.cur.drop()
    await asyncio.sleep(0.2)
    assert await key() == "not_visible"
    c = hass.states.get(eid(hass, entry, "binary_sensor", "connectivity"))
    assert c.state == "off" and c.attributes["problem"] == "not_visible"
    dev.visible = True
    dev.fail = 2
    await asyncio.sleep(1.2)
    assert hass.states.get(c.entity_id).state == "on"


async def test_dead_link_rebuilt(hass, entry, dev):
    await up(hass, entry)
    dev.mute = True
    await asyncio.sleep(0.9)
    assert dev.sessions >= 1
    dev.mute = False
    await asyncio.sleep(1.5)
    assert (
        dev.sessions >= 2
        and hass.states.get(eid(hass, entry, "binary_sensor", "connectivity")).state
        == "on"
    )


async def test_pair(hass, entry, dev):
    await up(hass, entry)
    b = eid(hass, entry, "button", "pair")
    with pytest.raises(HomeAssistantError):
        await call(hass, "button", "press", b)
    dev.ack = True
    await call(hass, "button", "press", b)
    assert p.PAIR_FINISH in dev.writes


async def test_unload_releases(hass, entry, dev):
    await up(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert not dev.cur.is_connected
    n = dev.sessions
    await asyncio.sleep(0.5)
    assert dev.sessions == n


async def test_flow(hass, entry):
    with patch(
        "custom_components.soehnle_ac500.config_flow.async_discovered_service_info",
        return_value=[],
    ):
        r = await hass.config_entries.flow.async_init(
            "soehnle_ac500", context={"source": "user"}
        )
        assert r["type"] == "form"
        r2 = await hass.config_entries.flow.async_configure(
            r["flow_id"], {"address": "x", "name": "a"}
        )
        assert r2["errors"] == {"address": "invalid_address"}
        r3 = await hass.config_entries.flow.async_configure(
            r["flow_id"], {"address": MAC.lower(), "name": "a"}
        )
        assert r3["reason"] == "already_configured"


@pytest.mark.parametrize(
    "raw,pm",
    [
        ("aa0da0240000890cd100c410e0024734ee", 328.1),
        ("aa0da0240000890c3e00c410e00247a1ee", 313.4),
    ],
)
def test_live_device_frames(raw, pm):
    s = p.parse_status(bytes.fromhex(raw))
    assert (s.pm25, s.temperature, s.filter_total_hours, s.filter_used_hours) == (
        pm,
        19.6,
        4320,
        583,
    )
    assert (
        s.power
        and s.buzzer
        and not s.held
        and not s.auto
        and not s.night
        and s.speed == 0
    )


async def test_kind_24_session(hass, entry, dev):
    dev.kind = 0x24
    await up(hass, entry)
    assert hass.states.get("sensor.alt_pm").state == "2.1"
    i = eid(hass, entry, "switch", "uvc")
    await call(hass, "switch", "turn_on", i)
    assert hass.states.get(i).state == "on"


async def test_reconnect_hangs_and_reappears(hass, entry, dev):
    await up(hass, entry)
    i = eid(hass, entry, "switch", "uvc")
    await call(hass, "switch", "turn_on", i)
    dev.one_shot = True
    dev.hang = 1
    await call(hass, "switch", "turn_off", i)
    assert hass.states.get(i).state == "off"
    dev.visible = False
    asyncio.get_running_loop().call_later(0.3, lambda: setattr(dev, "visible", True))
    await call(hass, "switch", "turn_on", i)
    assert hass.states.get(i).state == "on"


async def test_night_while_off_says_why(hass, entry, dev):
    dev.st["flags"] = 0x88
    await up(hass, entry)
    dev.ignore = True
    with pytest.raises(HomeAssistantError) as e:
        await call(hass, "switch", "turn_on", eid(hass, entry, "switch", "uvc"))
    assert e.value.translation_key == "powered_off"
    dev.ignore = False
    f = eid(hass, entry, "fan", "fan")
    await call(hass, "fan", "turn_on", f, preset_mode="night")
    assert hass.states.get(f).attributes["preset_mode"] == "night"


def cmds(dev, n):
    return [w for w in dev.writes[n:] if w != p.HELLO]


async def test_modes_send_only_what_is_needed(hass, entry, dev):
    await up(hass, entry)
    f = eid(hass, entry, "fan", "fan")
    a = eid(hass, entry, "switch", "auto")
    g = eid(hass, entry, "switch", "night")
    await call(hass, "switch", "turn_on", g)
    await asyncio.sleep(0.8)
    n = len(dev.writes)
    await call(hass, "switch", "turn_on", a)
    assert (
        cmds(dev, n) == [p.night(False), p.auto(True)]
        and hass.states.get(a).state == "on"
        and hass.states.get(g).state == "off"
    )
    await asyncio.sleep(0.8)
    n = len(dev.writes)
    await call(hass, "switch", "turn_on", a)
    assert cmds(dev, n) == []
    await call(hass, "fan", "set_percentage", f, percentage=50)
    assert cmds(dev, n) == [p.auto(False), p.speed(1)]
    await asyncio.sleep(0.8)
    n = len(dev.writes)
    await call(hass, "fan", "set_percentage", f, percentage=75)
    assert cmds(dev, n) == [p.speed(2)]
    await asyncio.sleep(0.8)
    await call(hass, "fan", "turn_off", f)
    await asyncio.sleep(0.8)
    n = len(dev.writes)
    await asyncio.gather(
        call(hass, "fan", "set_preset_mode", f, preset_mode="auto"),
        call(hass, "fan", "set_preset_mode", f, preset_mode="night"),
    )
    assert cmds(dev, n).count(p.power(True)) == 1 and dev.st["flags"] & 1


@pytest.mark.parametrize("mode", ["auto", "night"])
async def test_mode_switches_on_and_night_can_be_switched_off(hass, entry, dev, mode):
    dev.st["flags"] = 0x88
    await up(hass, entry)
    m = eid(hass, entry, "switch", mode)
    w = eid(hass, entry, "switch", "power")
    await call(hass, "switch", "turn_on", m)
    assert hass.states.get(m).state == "on" and hass.states.get(w).state == "on"
    n = len(dev.writes)
    await call(hass, "switch", "turn_off", w)
    assert hass.states.get(w).state == "off"
    assert (
        cmds(dev, n) == ([p.night(False)] if mode == "night" else []) + [p.power(False)]
        and dev.sessions == 1
    )


@pytest.mark.parametrize("how", ["switch", "fan"])
async def test_night_runs_at_lowest_speed(hass, entry, dev, how):
    dev.st.update(speed=2, flags=0xA9)
    await up(hass, entry)
    f = eid(hass, entry, "fan", "fan")
    g = eid(hass, entry, "switch", "night")

    async def night():
        if how == "fan":
            await call(hass, "fan", "set_preset_mode", f, preset_mode="night")
        else:
            await call(hass, "switch", "turn_on", g)
        assert (
            hass.states.get(f).attributes["percentage"] == 25
            and hass.states.get(f).attributes["preset_mode"] == "night"
        )

    n = len(dev.writes)
    await night()
    assert cmds(dev, n) == [p.auto(False), p.speed(0), p.night(True)]
    dev.st["speed"] = 1
    await asyncio.sleep(0.1)
    n = len(dev.writes)
    await night()
    assert cmds(dev, n) == [p.night(False), p.speed(0), p.night(True)]
    n = len(dev.writes)
    await night()
    assert cmds(dev, n) == []
    dev.st.update(speed=3, flags=0x88)
    await asyncio.sleep(0.1)
    n = len(dev.writes)
    await night()
    assert cmds(dev, n) == [p.power(True), p.speed(0), p.night(True)]
    dev.st.update(speed=0, flags=0xA9)
    await asyncio.sleep(0.1)
    n = len(dev.writes)
    await night()
    assert cmds(dev, n) == [p.night(True)] and dev.sessions == 1
