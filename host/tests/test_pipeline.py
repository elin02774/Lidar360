"""End-to-end tests against the simulated scanner."""

import numpy as np
import pytest

from lidar360 import recording
from lidar360.cli import main
from lidar360.protocol import CMD_START, CMD_STOP, Decoder, cmd_speed
from lidar360.simulator import NOISE_CM, SimulatedPort


def scan(rpm: float, seconds: float) -> np.ndarray:
    """Sample the simulator on a virtual clock."""
    now = 0.0
    port = SimulatedPort(seed=1, clock=lambda: now)
    port.write(cmd_speed(rpm) + CMD_START)
    decoder = Decoder()
    rows = []
    while now < seconds:
        now += 0.01
        rows += [(now, *s) for s in decoder.feed(port.read(4096))]
    port.write(CMD_STOP)
    now += 1
    assert port.read(4096) == b""
    return np.array(rows)


def test_analyze_rotating():
    result = recording.analyze(scan(rpm=60, seconds=20))
    assert result["sample_rate_hz"] == pytest.approx(100, rel=0.01)
    assert result["mean_speed_rpm"] == pytest.approx(60, rel=0.01)
    assert result["angular_step_deg"] == pytest.approx(3.6)
    assert result["valid_ratio"] == 1


def test_analyze_static():
    result = recording.analyze(scan(rpm=0, seconds=20))
    assert result["revolutions"] == 0
    assert result["range_noise_cm"] == pytest.approx(NOISE_CM, rel=0.15)


def test_record_and_analyze(tmp_path, capsys):
    log = tmp_path / "run.csv"
    args = ["record", "sim", "--rpm", "9", "--settle", "0.3", "--duration", "0.5", "-o", str(log)]
    assert main([*args, "--note", "test"]) == 0
    metadata, data = recording.load(log)
    assert metadata["note"] == "test"
    assert 40 <= len(data) <= 60
    assert main(["analyze", str(log)]) == 0
    assert "mean_speed_rpm" in capsys.readouterr().out

    before = log.read_bytes()
    assert main(args) == 1  # existing logs are never overwritten
    assert log.read_bytes() == before


def test_rejects_speed_above_firmware_limit():
    with pytest.raises(SystemExit):
        main(["record", "sim", "--rpm", "600"])
