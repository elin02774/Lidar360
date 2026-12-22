"""Simulated scanner that speaks the wire protocol."""

import math
import random
import time

from . import protocol

SAMPLE_RATE = 100.0  # Hz, TF-Luna default
NOISE_CM = 1.0

# Walls of a 5 x 4 m room as x_min, x_max, y_min, y_max relative to the scanner,
# and a cylindrical obstacle as x, y, radius. Units: cm.
ROOM = (-300.0, 200.0, -150.0, 250.0)
PILLAR = (-120.0, 100.0, 20.0)


def raycast(angle_deg: float) -> float:
    """Distance from the origin to the nearest surface."""
    dx, dy = math.cos(math.radians(angle_deg)), math.sin(math.radians(angle_deg))
    x_min, x_max, y_min, y_max = ROOM
    hits = []
    if abs(dx) > 1e-9:
        hits.append((x_max if dx > 0 else x_min) / dx)
    if abs(dy) > 1e-9:
        hits.append((y_max if dy > 0 else y_min) / dy)
    px, py, radius = PILLAR
    along = px * dx + py * dy
    disc = along**2 - (px**2 + py**2 - radius**2)
    if along > 0 and disc >= 0:
        hits.append(along - math.sqrt(disc))
    return min(hits)


class SimulatedPort:
    """Implements the subset of serial.Serial used by Device."""

    def __init__(self, seed: int | None = None, clock=time.monotonic) -> None:
        self._rng = random.Random(seed)
        self._clock = clock
        self._next = clock()
        self._scanning = False
        self._speed = 400.0  # steps/s
        self._position = 0.0  # steps
        self._line = bytearray()

    def write(self, data: bytes) -> int:
        self._line += data
        *lines, rest = self._line.split(b"\n")
        self._line = bytearray(rest)
        for line in lines:
            self._command(line.decode().strip().upper())
        return len(data)

    def _command(self, line: str) -> None:
        if line == "M100":
            self._scanning = True
            self._next = self._clock()
        elif line == "M101":
            self._scanning = False
        elif line.startswith("M203 "):
            limit = protocol.MAX_SPEED
            self._speed = max(-limit, min(limit, float(line[5:])))

    def read(self, size: int) -> bytes:
        out = bytearray()
        while (
            self._scanning
            and self._next <= self._clock()
            and len(out) + protocol.PACKET.size <= size
        ):
            self._next += 1 / SAMPLE_RATE
            self._position += self._speed / SAMPLE_RATE
            angle = (int(self._position) % protocol.STEPS_PER_REV) * 360 / protocol.STEPS_PER_REV
            distance = raycast(angle) + self._rng.gauss(0, NOISE_CM)
            strength = min(20000, int(4e7 / distance**2))
            out += protocol.encode(protocol.Sample(angle, round(distance), strength))
        return bytes(out)

    def flush(self) -> None:
        pass

    def close(self) -> None:
        self._scanning = False
