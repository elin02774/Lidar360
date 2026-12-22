# Serial protocol

USB CDC, nominally 115200 baud. Commands are ASCII, measurements are binary.

## Host to device

Commands are terminated by `\n` and are not acknowledged.

| Command | Effect |
| :--- | :--- |
| `M100` | Start rotation and streaming |
| `M101` | Stop rotation and streaming |
| `M203 <v>` | Set speed in steps/s, clamped to 5000 |

60 rpm corresponds to `M203 3200`. Speed changes apply immediately; the host is responsible for ramping. `M203 0` followed by `M100` streams measurements with the rotor at rest.

## Device to host

One 12-byte little-endian packet per range measurement.

| Offset | Type | Field | Unit |
| ---: | :--- | :--- | :--- |
| 0 | `uint8[2]` | Header `AA BB` | |
| 2 | `float32` | Angle | deg |
| 6 | `uint16` | Distance | cm |
| 8 | `uint16` | Signal strength | |
| 10 | `uint8` | CRC | |
| 11 | `uint8` | Padding | |

The CRC is CRC-8/MAXIM (reflected polynomial `0x8C`, initial value 0) over bytes 2 to 9.

Distance and strength are forwarded from the TF-Luna without filtering. The host treats a sample as valid if the distance is within 20 to 800 cm and the strength is at least 100 and not 65535.

The angle is derived from the commanded step count and is relative to the rotor position at power-up. There is no homing sensor or encoder, so lost steps are not detected.
