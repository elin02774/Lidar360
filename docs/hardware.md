# Hardware

Parts are listed in [`bom.csv`](../bom.csv), CAD in [`cad/`](../cad).

## Pin assignment

Defined in [`firmware/src/config.h`](../firmware/src/config.h). RX and TX are named from the ESP32 side.

| GPIO | Function | Connects to |
| ---: | :--- | :--- |
| 3 | UART1 RX | TMC2209 PDN_UART |
| 13 | UART1 TX | TMC2209 PDN_UART |
| 4 | UART2 RX | TF-Luna TXD |
| 5 | UART2 TX | TF-Luna RXD |
| 8 | Enable, active low | TMC2209 EN |
| 11 | Step | TMC2209 STEP |
| 12 | Direction | TMC2209 DIR |
| 21 | Status LED | On-board WS2812 |

The TMC2209 has a single-wire UART. RX connects directly and TX through a 1 kOhm resistor, as described in the TMCStepper documentation.

## Motion

| Parameter | Value |
| :--- | :--- |
| Motor resolution | 200 full steps/rev |
| Microstepping | 1/16 |
| Steps per revolution | 3200 |
| Motor current | 800 mA RMS |
| Speed limit | 5000 steps/s (93.75 rpm) |

The firmware assumes a 1:1 ratio between motor and rotor. If the drive is modified, adjust `kStepsPerRev` in the firmware and `STEPS_PER_REV` in `host/src/lidar360/protocol.py`.

## Status LED

| Color | State |
| :--- | :--- |
| Purple | Initializing |
| Blue | Idle |
| Green | Scanning |

## Notes

- The driver stays enabled when idle. The motor holds its position and draws current.
- `M101` is a software stop. It is not a substitute for disconnecting motor power.

## Earlier design

<img src="../assets/cad.png" alt="CAD model, December 2025" width="320">

CAD state of December 2025, before the enclosed sensor mount of v0.3.4.
