# AC500 Bluetooth protocol

What this integration relies on. Observed on one device and in published
captures, so other firmware versions may differ.

## Characteristics

| UUID | Use |
|---|---|
| `0000ef01-0000-1000-8000-00805f9b34fb` | write commands |
| `0000ef02-0000-1000-8000-00805f9b34fb` | status notifications, about two per second |
| `0000ef03-0000-1000-8000-00805f9b34fb` | acknowledgements, used for pairing |

## Commands

`aa 03 <op> <arg1> <arg2> <sum> ee`. The checksum is the sum of all bytes
between `aa` and the checksum, modulo 256.

| Op | Function | arg2 |
|---|---|---|
| `01` | power | 0 / 1 |
| `02` | speed | 0 to 3 |
| `03` | UV-C | 0 / 1 |
| `04` | off timer in hours | 0, 2, 4, 8 |
| `05` | automatic | 0 / 1 |
| `06` | night mode | 0 / 1 |
| `08` | buzzer | 0 / 1 |
| `af` | hello, opens or prolongs the session | 1 |
| `a2` | 3 requests the status or pairing, 2 is the purifier's answer, 1 finishes pairing | |

## Session

The purifier hangs up about 13 seconds after the last hello. The integration
sends one pair of hellos every 5 seconds and another before each command.

## Status

17 bytes, `aa 0d a0 <kind> ...`:

| Byte | Content |
|---|---|
| 3 | kind `2n`; `20` = held, ignores remote commands until switched on at the panel. Otherwise n seems to follow the air quality. |
| 4 | speed, 0 to 3 |
| 5 | timer in hours |
| 6 | flags: bit 0 power, 1 UV-C, 2 timer, 3 buzzer, 5 automatic, 6 night |
| 7-8 | PM2.5 in 0.1 µg/m³, big endian |
| 10 | temperature in 0.1 °C |
| 11-12 | filter life in hours |
| 13-14 | filter hours used |
| 15 | checksum |

## Quirks

- In night mode, "automatic on" and "power off" only end night mode. The command
  has to be sent again.
- "Night on" ends automatic but keeps the running speed.
- Switched off, it accepts neither automatic nor night mode.
