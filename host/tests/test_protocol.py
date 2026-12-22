import pytest

from lidar360.protocol import Decoder, Sample, cmd_speed, crc8, encode

SAMPLES = [Sample(0.0, 100, 500), Sample(90.5, 250, 1200), Sample(359.875, 799, 100)]


def test_crc8_check_value():
    assert crc8(b"123456789") == 0xA1  # CRC-8/MAXIM


def test_speed_command():
    assert cmd_speed(60) == b"M203 3200.0\n"


@pytest.mark.parametrize("chunk", [1, 5, 12, 100])
def test_round_trip_in_chunks(chunk):
    stream = b"".join(map(encode, SAMPLES))
    decoder = Decoder()
    out = []
    for i in range(0, len(stream), chunk):
        out += decoder.feed(stream[i : i + chunk])
    assert out == SAMPLES
    assert decoder.crc_errors == 0


def test_resync_after_truncated_packet():
    decoder = Decoder()
    stream = b"\x00\xaa" + encode(SAMPLES[0])[:7] + encode(SAMPLES[1]) + encode(SAMPLES[2])
    assert decoder.feed(stream) == SAMPLES[1:]
    assert decoder.crc_errors == 1


@pytest.mark.parametrize(
    ("distance", "strength", "valid"),
    [(100, 500, True), (0, 500, False), (900, 500, False), (100, 50, False), (100, 65535, False)],
)
def test_validity(distance, strength, valid):
    assert Sample(0.0, distance, strength).valid is valid
