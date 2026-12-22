# Lidar360

Experimental 360-degree 2D LiDAR scanner based on an ESP32-S3, a TF-Luna range sensor and a belt-driven stepper motor.

<p>
  <img src="assets/prototype.jpg" alt="Prototype v0.3.4" height="380">
  <img src="assets/render.png" alt="CAD render v0.3.4" height="380">
</p>

The repository contains the mechanical design, the firmware, and host tools to view, record and evaluate scans. It is intended as a low-cost testbed for scanning geometry, sensor characterization and mapping. Interfaces may change between revisions.

## Specifications

| Parameter | Value |
| :--- | :--- |
| Range | 0.2 to 8 m (sensor rating) |
| Sample rate | 100 Hz |
| Rotor speed | 50 to 80 rpm typical, 93.75 rpm firmware limit |
| Angular step | 3.6 deg at 60 rpm |
| Angle reference | Open loop, relative to power-up position |
| Interface | USB CDC, binary packets with CRC-8 |
| Hardware revision | v0.3.4 |

Range, sample rate and angular step are nominal values from component ratings and firmware settings, not measurements.

## Architecture

```text
TF-Luna --UART--> ESP32-S3 --USB--> host
                     |
                     +--STEP/DIR, UART--> TMC2209 --> NEMA 17 --> rotor
```

The firmware tags each range measurement with the current step position and streams it to the host. Filtering and evaluation are done on the host.

## Usage

### Firmware

Requires [PlatformIO](https://platformio.org).

```bash
pio run -d firmware -t upload
```

### Host

Requires Python 3.10 or later.

```bash
pip install -e "host[viewer]"
```

| Command | Description |
| :--- | :--- |
| `lidar360 ports` | List serial ports |
| `lidar360 view [port]` | Live point cloud |
| `lidar360 record <port>` | Record raw samples to CSV |
| `lidar360 analyze <log>` | Sample rate, speed, angular step, range noise |

Use `sim` as the port to run against a simulated scanner without hardware:

```bash
lidar360 view sim
```

<img src="assets/scan.png" alt="Indoor scan, axes in cm" width="640">

Indoor scan recorded with the prototype. Axes in cm.

## Repository structure

```text
assets/         Images
cad/            Fusion 360 source, STEP, print project
docs/           Hardware and protocol reference
experiments/    Measurement procedures and log format
firmware/       ESP32-S3 firmware (PlatformIO)
host/           Python package and tests
bom.csv         Bill of materials
```

## Documentation

- [Hardware](docs/hardware.md)
- [Serial protocol](docs/protocol.md)
- [Experiments](experiments/README.md)

## Limitations

- No homing sensor or encoder. The angle drifts if steps are lost.
- The angle is sampled when a range frame has been received. Sensor latency is not compensated.
- Angular resolution is limited by the 100 Hz sample rate and decreases with rotor speed.
