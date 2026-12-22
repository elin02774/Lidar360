"""Recording and evaluation of scan logs, see experiments/README.md."""

import csv
import json
from pathlib import Path

import numpy as np

from .protocol import MIN_STRENGTH, RANGE_CM, SATURATED, Sample

COLUMNS = ("t_s", "angle_deg", "distance_cm", "strength")


class Writer:
    """CSV log. The first line holds the run metadata as JSON after '# '."""

    def __init__(self, path: Path, metadata: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        # Mode 'x': never overwrite an existing measurement.
        self._file = path.open("x", newline="", encoding="utf-8")
        self._file.write(f"# {json.dumps(metadata)}\n")
        self._csv = csv.writer(self._file)
        self._csv.writerow(COLUMNS)
        self.count = 0

    def write(self, t: float, samples: list[Sample]) -> None:
        for s in samples:
            self._csv.writerow((f"{t:.4f}", f"{s.angle:.4f}", s.distance, s.strength))
        self.count += len(samples)

    def close(self) -> None:
        self._file.close()


def load(path: Path) -> tuple[dict, np.ndarray]:
    """Return metadata and an (n, 4) array with the columns of COLUMNS."""
    with path.open(encoding="utf-8") as file:
        first = file.readline()
        if not first.startswith("# ") or file.readline().strip() != ",".join(COLUMNS):
            raise ValueError(f"{path}: not a lidar360 log")
        rows = [[float(value) for value in row] for row in csv.reader(file)]
    return json.loads(first[2:]), np.array(rows, dtype=float).reshape(-1, len(COLUMNS))


def analyze(data: np.ndarray, bin_deg: float = 1.0) -> dict[str, float]:
    """Summary statistics of a log.

    range_noise_cm is the median, over all angular bins with at least five valid
    samples, of the standard deviation of distance within the bin. It is only
    meaningful for a static scene and includes the slope of the scene per bin.
    """
    if len(data) < 2:
        raise ValueError("log contains fewer than two samples")
    t, angle, distance, strength = data.T
    valid = (
        (distance >= RANGE_CM[0])
        & (distance <= RANGE_CM[1])
        & (strength >= MIN_STRENGTH)
        & (strength < SATURATED)
    )
    duration = t[-1] - t[0]
    step = (np.diff(angle) + 180) % 360 - 180
    revolutions = abs(step.sum()) / 360

    bins = (angle[valid] % 360 // bin_deg).astype(int)
    noise = [
        distance[valid][bins == b].std(ddof=1)
        for b, n in zip(*np.unique(bins, return_counts=True), strict=True)
        if n >= 5
    ]
    nan = float("nan")
    return {
        "samples": len(data),
        "duration_s": duration,
        "sample_rate_hz": (len(data) - 1) / duration if duration > 0 else nan,
        "revolutions": revolutions,
        "mean_speed_rpm": revolutions * 60 / duration if duration > 0 else nan,
        "angular_step_deg": float(np.median(np.abs(step))),
        "valid_ratio": float(valid.mean()),
        "range_noise_cm": float(np.median(noise)) if noise else nan,
    }
