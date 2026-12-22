"""Wire protocol, see docs/protocol.md."""

import struct
from typing import NamedTuple

BAUDRATE = 115200
HEADER = b"\xaa\xbb"
PACKET = struct.Struct("<2sfHHBx")

STEPS_PER_REV = 3200
MAX_SPEED = 5000  # steps/s, enforced by the firmware
MAX_RPM = MAX_SPEED * 60 / STEPS_PER_REV

CMD_START = b"M100\n"
CMD_STOP = b"M101\n"

# Rated range of the TF-Luna and its documented lower limit for signal strength.
RANGE_CM = (20, 800)
MIN_STRENGTH = 100
SATURATED = 0xFFFF


class Sample(NamedTuple):
    angle: float  # deg
    distance: int  # cm
    strength: int

    @property
    def valid(self) -> bool:
        return (
            RANGE_CM[0] <= self.distance <= RANGE_CM[1]
            and MIN_STRENGTH <= self.strength < SATURATED
        )


def cmd_speed(rpm: float) -> bytes:
    return b"M203 %.1f\n" % (rpm * STEPS_PER_REV / 60)


def crc8(data: bytes) -> int:
    """CRC-8/MAXIM."""
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0x8C if crc & 1 else crc >> 1
    return crc


def encode(sample: Sample) -> bytes:
    body = struct.pack("<fHH", *sample)
    return HEADER + body + bytes((crc8(body), 0))


class Decoder:
    """Incremental packet decoder that resynchronises after corrupt data."""

    def __init__(self) -> None:
        self._buffer = bytearray()
        self.crc_errors = 0

    def feed(self, data: bytes) -> list[Sample]:
        buf = self._buffer
        buf += data
        samples = []
        while True:
            start = buf.find(HEADER)
            if start < 0:
                # Keep a trailing byte that may be the first half of a header.
                del buf[: len(buf) - buf.endswith(HEADER[:1])]
                return samples
            del buf[:start]
            if len(buf) < PACKET.size:
                return samples
            _, angle, distance, strength, crc = PACKET.unpack_from(buf)
            if crc8(buf[2:10]) != crc:
                self.crc_errors += 1
                del buf[0]
                continue
            del buf[: PACKET.size]
            samples.append(Sample(angle, distance, strength))
