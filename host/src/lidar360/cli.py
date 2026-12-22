"""Command line interface."""

import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import serial
from serial.tools import list_ports

from . import protocol, recording
from .device import SIMULATOR, Device


def speed(text: str) -> float:
    value = float(text)
    if not 0 <= value <= protocol.MAX_RPM:
        raise argparse.ArgumentTypeError(f"must be within 0..{protocol.MAX_RPM:g}")
    return value


def positive(text: str) -> float:
    value = float(text)
    if not value > 0:
        raise argparse.ArgumentTypeError("must be positive")
    return value


def cmd_ports(_args) -> int:
    for port in list_ports.comports():
        print(f"{port.device}\t{port.description}")
    return 0


def cmd_view(args) -> int:
    try:
        from .viewer import run
    except ImportError as exc:
        print(f"error: {exc}; install the 'viewer' extra", file=sys.stderr)
        return 1
    return run(args.port, args.rpm)


def cmd_record(args) -> int:
    started = datetime.now(timezone.utc)
    path = args.output or Path(f"experiments/data/{started:%Y%m%dT%H%M%SZ}.csv")
    metadata = {
        "started": started.isoformat(timespec="seconds"),
        "port": args.port,
        "target_rpm": args.rpm,
        "settle_s": args.settle,
        "note": args.note,
    }
    begin = time.monotonic() + args.settle
    end = begin + args.duration
    writer = recording.Writer(path, metadata)

    def on_samples(t, samples):
        if begin <= t < end:
            writer.write(t - begin, samples)

    try:
        with Device(args.port, on_samples) as device:
            device.start(args.rpm)
            try:
                while time.monotonic() < end and device.error is None:
                    time.sleep(0.05)
            except KeyboardInterrupt:
                pass
        if device.error:
            raise device.error
    finally:
        writer.close()
        if writer.count == 0:
            path.unlink()
    if writer.count == 0:
        print("error: no samples received", file=sys.stderr)
        return 1
    print(f"{path}: {writer.count} samples, {device.crc_errors} CRC errors")
    return 0


def cmd_analyze(args) -> int:
    for path in args.logs:
        metadata, data = recording.load(path)
        print(path)
        for key, value in {**metadata, **recording.analyze(data, args.bin)}.items():
            text = f"{value:.3f}" if isinstance(value, float) else value
            print(f"  {key:<17} {text}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="lidar360", description="Lidar360 host tools")
    sub = parser.add_subparsers(required=True, metavar="command")

    p = sub.add_parser("ports", help="list serial ports")
    p.set_defaults(func=cmd_ports)

    port_help = f"serial port, or '{SIMULATOR}' for the simulator"

    p = sub.add_parser("view", help="live point cloud")
    p.add_argument("port", nargs="?", help=port_help)
    p.add_argument("--rpm", type=speed, default=60.0, help="initial speed (default: 60)")
    p.set_defaults(func=cmd_view)

    p = sub.add_parser("record", help="record raw samples to CSV")
    p.add_argument("port", help=port_help)
    p.add_argument("--rpm", type=speed, default=60.0, help="rotor speed (default: 60)")
    p.add_argument("--duration", type=positive, default=30.0, help="seconds (default: 30)")
    p.add_argument(
        "--settle", type=positive, default=2.0, help="seconds discarded at start (default: 2)"
    )
    p.add_argument("--note", default="", help="free text stored in the log")
    p.add_argument("-o", "--output", type=Path, help="default: experiments/data/<UTC time>.csv")
    p.set_defaults(func=cmd_record)

    p = sub.add_parser("analyze", help="summary statistics of recorded logs")
    p.add_argument("logs", nargs="+", type=Path)
    p.add_argument("--bin", type=positive, default=1.0, help="angular bin in deg (default: 1)")
    p.set_defaults(func=cmd_analyze)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (OSError, ValueError, serial.SerialException) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
