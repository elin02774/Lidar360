"""Scanner access over a serial port or the built-in simulator."""

import threading
import time
from collections.abc import Callable

import serial

from . import protocol
from .protocol import Sample
from .simulator import SimulatedPort

SIMULATOR = "sim"

RAMP_RPM_PER_S = 90.0
RAMP_INTERVAL = 0.02
POLL_INTERVAL = 0.002


class Device:
    """Owns the port. All I/O happens on one background thread.

    on_samples(t, samples) is called on that thread, with t in seconds from
    time.monotonic() at the moment the batch was read by the host.
    """

    def __init__(self, port: str, on_samples: Callable[[float, list[Sample]], None]) -> None:
        self._port = (
            SimulatedPort()
            if port == SIMULATOR
            else serial.Serial(port, protocol.BAUDRATE, timeout=0, write_timeout=1)
        )
        self._on_samples = on_samples
        self._decoder = protocol.Decoder()
        self._scan = threading.Event()
        self._quit = threading.Event()
        self._target = 0.0
        self.error: Exception | None = None
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def __enter__(self) -> "Device":
        return self

    def __exit__(self, *_) -> None:
        self.close()

    @property
    def crc_errors(self) -> int:
        return self._decoder.crc_errors

    def start(self, rpm: float) -> None:
        self.set_speed(rpm)
        self._scan.set()

    def set_speed(self, rpm: float) -> None:
        """Set the target speed. The device ramps to it."""
        if not 0 <= rpm <= protocol.MAX_RPM:
            raise ValueError(f"speed must be within 0..{protocol.MAX_RPM:g} rpm")
        self._target = rpm

    def stop(self) -> None:
        self._scan.clear()

    def close(self) -> None:
        """Stop the motor and release the port."""
        self._quit.set()
        self._thread.join()

    def _run(self) -> None:
        try:
            self._loop()
        except (OSError, serial.SerialException) as exc:
            self.error = exc
        finally:
            try:
                self._port.write(protocol.CMD_STOP)
                self._port.flush()
            except (OSError, serial.SerialException) as exc:
                self.error = self.error or exc
            self._port.close()

    def _loop(self) -> None:
        running = False
        speed = 0.0
        next_ramp = 0.0
        while not self._quit.is_set():
            now = time.monotonic()
            if self._scan.is_set() != running:
                running = not running
                if running:
                    speed = 0.0
                    self._port.write(protocol.cmd_speed(speed) + protocol.CMD_START)
                else:
                    self._port.write(protocol.CMD_STOP)
            if running and speed != self._target and now >= next_ramp:
                step = RAMP_RPM_PER_S * RAMP_INTERVAL
                speed += max(-step, min(step, self._target - speed))
                self._port.write(protocol.cmd_speed(speed))
                next_ramp = now + RAMP_INTERVAL

            data = self._port.read(4096)
            if samples := self._decoder.feed(data):
                self._on_samples(now, samples)
            if not data:
                time.sleep(POLL_INTERVAL)
