# Soehnle Airfresh Clean Connect 500 for Home Assistant

Local Bluetooth control of the Soehnle Airfresh Clean Connect 500 (AC500) air
purifier. No cloud, no app, no account.

[Deutsche Kurzanleitung](README.de.md)

> Unofficial project, not affiliated with Soehnle or Leifheit. Use at your own risk.

## Features

- **Fan** with four speeds and the presets automatic and night
- **Switches** for power, automatic, night mode, UV-C and the buzzer
- **Off timer**: 2, 4 or 8 hours
- **Sensors**: PM2.5, temperature, air quality, filter hours used and remaining
- **Diagnostics**: connection state and duration of the previous session

The connection is held open, so a command normally takes effect within a second
and changes made at the purifier show up in Home Assistant.

Night mode always runs at the lowest speed. The purifier itself would keep
whatever speed was running.

## Requirements

- Home Assistant 2026.10 or newer
- A Bluetooth adapter in range, or an [ESPHome Bluetooth proxy](https://esphome.io/components/bluetooth_proxy.html)
  with `active: true`. The integration permanently occupies one of its
  connection slots.
- The Bluetooth symbol on the purifier is lit, and the Soehnle app is not
  connected.

Shelly devices cannot serve as the proxy here: they only forward
advertisements and cannot open connections.

## Installation

### HACS

1. HACS > three-dot menu > *Custom repositories*
2. Add `https://github.com/Gubelat/ha-soehnle-ac500` as type *Integration*
3. Download it and restart Home Assistant

### Manual

Copy `custom_components/soehnle_ac500` to `/config/custom_components/` and
restart Home Assistant.

### Setup

The purifier is discovered under *Settings > Devices & services*. If it is not,
add *Soehnle Airfresh Clean Connect 500* and enter its Bluetooth address.

Pairing was not needed on the device this was developed with. If commands are
never confirmed, press the *Pair* button in Home Assistant and then the
Bluetooth key on the purifier.

### Together with narolinus/soehnle-ac500

Both integrations use the domain `soehnle_ac500`, so only one of them can be
installed at a time.

## Troubleshooting

| Message | Meaning |
|---|---|
| Not visible over Bluetooth | Out of range, unplugged, or connected to the app |
| No status | Connected, but the purifier sends nothing |
| Not confirmed | The command had no effect after two fresh connections |
| Ignores remote commands | Switch the purifier on once at its panel |

For a bug report, enable debug logging for the integration, reproduce the
problem and attach the log. It contains the Bluetooth address of your purifier.

## Status

Developed and tested with a single AC500 through an ESP32-C3 Bluetooth proxy.
Reports from other devices are welcome.

The protocol is described in [PROTOCOL.md](PROTOCOL.md).

## Credits

- [Meaxl/AC500_bl-reverse-engineering](https://github.com/Meaxl/AC500_bl-reverse-engineering): Bluetooth captures of the app
- [narolinus/soehnle-ac500](https://github.com/narolinus/soehnle-ac500) (MIT): documentation of the session handshake. Also a Home Assistant integration, and an alternative to this one.
- [alon-pilosoph/tars](https://github.com/alon-pilosoph/tars) (MIT): session timing and the held state

## License

[MIT](LICENSE)
