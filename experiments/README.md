# Experiments

Runs are recorded with `lidar360 record` and written to `experiments/data/`, which is not tracked by git. Commands assume the repository root as working directory.

## Log format

The first line is `# ` followed by the run metadata as JSON. The rest is CSV with unfiltered samples:

| Column | Description |
| :--- | :--- |
| `t_s` | Host receive time relative to the start of the recording |
| `angle_deg` | Rotor angle |
| `distance_cm` | Measured distance |
| `strength` | Signal strength |

`t_s` is assigned per read, so samples that arrive together share a timestamp. Existing logs are never overwritten.

## Procedures

### Range noise at rest

Point the sensor at a flat target at a known distance and keep the rotor still.

```bash
lidar360 record /dev/ttyACM0 --rpm 0 --duration 60 --note "white wall, 200 cm"
```

`range_noise_cm` is the standard deviation of the distance. Repeat over distance and target reflectivity.

### Speed sweep

Record the same static scene at several speeds.

```bash
for rpm in 15 30 45 60 75 90; do
  lidar360 record /dev/ttyACM0 --rpm $rpm --duration 60 -o experiments/data/sweep_$rpm.csv
done
```

```bash
lidar360 analyze experiments/data/sweep_*.csv
```

Compare `angular_step_deg` and `range_noise_cm`. `mean_speed_rpm` is based on commanded steps and does not reveal lost steps.

### Step loss

Mark the rotor position, run at the speed under test, and record. A static scene that rotates over the course of the log indicates lost steps.
