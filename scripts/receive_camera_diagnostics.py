"""Receive and validate VGA JPEG frames from the SCAM1 USB diagnostics protocol."""

import argparse
import io
import re
import sys
import time
import zlib
from pathlib import Path

from PIL import Image

READY = b"SCAM1 READY OV3660 3660"
INFO = re.compile(rb"SCAM1 INFO reset_reason=([0-9]+) sensor_pid=0x([a-fA-F0-9]+)")
FRAME = re.compile(rb"SCAM1 JPEG ([0-9]+) ([0-9]+) ([a-fA-F0-9]{8})")
END = re.compile(rb"SCAM1 END(?: [0-9]+){8}")
RESET_LOG = re.compile(rb"brown.?out|watchdog|guru meditation|panic|assert failed|rst:", re.I)
FAULT_RESET_REASONS = {0, 4, 5, 6, 7, 9, 13, 14, 15}
MAX_JPEG_BYTES = 512 * 1024
VGA = (640, 480)


def read_line(port, deadline):
    data = bytearray()
    while time.monotonic() < deadline:
        part = port.read_until(b"\n", size=256 - len(data))
        data.extend(part)
        if data.endswith(b"\n"):
            return bytes(data).rstrip(b"\r\n")
        if len(data) >= 256:
            raise ValueError("Serial line exceeds 256 bytes")
    raise TimeoutError("Timed out waiting for a serial line")


def wait_for_camera(port):
    deadline = time.monotonic() + 15
    status = None
    while True:
        line = read_line(port, deadline)
        info = INFO.fullmatch(line)
        if info:
            status = line
            if int(info[1]) in FAULT_RESET_REASONS:
                raise ValueError(f"Unexpected reset: {status.decode('ascii')}")
        elif line == READY and status is not None:
            if int(INFO.fullmatch(status)[2], 16) != 0x3660:
                raise ValueError(f"Unexpected camera PID: {status.decode('ascii')}")
            print(status.decode("ascii"), flush=True)
            print(line.decode("ascii"), flush=True)
            break
        elif line.startswith(b"SCAM1 ERROR "):
            raise ValueError(line.decode("ascii", errors="replace"))
        elif RESET_LOG.search(line) and not line.startswith(b"rst:"):
            raise ValueError(f"Unexpected device log: {line!r}")

    send_command(port, b"SCAM1 HELLO\n")
    deadline = time.monotonic() + 3
    while True:
        line = read_line(port, deadline)
        if line == b"SCAM1 HOST_READY":
            print(line.decode("ascii"), flush=True)
            return
        if line != READY and not INFO.fullmatch(line):
            raise ValueError(f"Expected host readiness confirmation, got {line!r}")


def send_command(port, command):
    if port.write(command) != len(command):
        raise OSError("Incomplete command write")


def read_frame(port, sequence):
    deadline = time.monotonic() + 20
    line = read_line(port, deadline)
    header = FRAME.fullmatch(line)
    if not header or int(header[1]) != sequence:
        raise ValueError(f"Unexpected frame header: {line!r}")
    size = int(header[2])
    if not 0 < size <= MAX_JPEG_BYTES:
        raise ValueError(f"JPEG length out of bounds: {size}")

    receive_start = time.monotonic_ns()
    payload = bytearray()
    while len(payload) < size and time.monotonic() < deadline:
        payload.extend(port.read(min(4096, size - len(payload))))
    usb_rx_us = (time.monotonic_ns() - receive_start) // 1000
    if len(payload) != size:
        raise TimeoutError(f"Incomplete JPEG: {len(payload)}/{size} bytes")
    if read_line(port, deadline) != b"":
        raise ValueError("Missing separator after JPEG payload")
    trailer = read_line(port, deadline)
    if not END.fullmatch(trailer):
        raise ValueError(f"Unexpected frame trailer: {trailer!r}")
    returned_sequence, capture_us, usb_queue_us, heap, psram, failures, uptime, returned = map(
        int, trailer.split()[2:]
    )
    if returned_sequence != sequence or failures or not returned or not heap or not psram:
        raise ValueError(f"Firmware reported an invalid capture: {trailer!r}")

    if zlib.crc32(payload) != int(header[3], 16):
        raise ValueError("JPEG CRC32 mismatch")
    if not payload.startswith(b"\xff\xd8") or not payload.endswith(b"\xff\xd9"):
        raise ValueError("Missing JPEG start or end marker")
    with Image.open(io.BytesIO(payload)) as image:
        if image.format != "JPEG" or image.size != VGA:
            raise ValueError(f"Expected a 640x480 JPEG, got {image.format} {image.size}")
        image.load()
    return payload, (capture_us, usb_queue_us, usb_rx_us, heap, psram, uptime, returned)


def receive(port, count, output_dir):
    wait_for_camera(port)
    output_dir.mkdir(parents=True, exist_ok=False)
    previous = None
    for sequence in range(1, count + 1):
        send_command(port, f"SCAM1 CAPTURE {sequence}\n".encode("ascii"))
        try:
            jpeg, measurements = read_frame(port, sequence)
            capture_us, usb_queue_us, usb_rx_us, heap, psram, uptime, returned = measurements
            if previous is not None and (uptime <= previous[0] or returned != previous[1] + 1):
                raise ValueError("Uptime or framebuffer return count is discontinuous")
        except (ValueError, OSError):
            try:
                send_command(port, f"SCAM1 NACK {sequence}\n".encode("ascii"))
            except OSError:
                pass  # The device stops on its own deadline if the port disconnected.
            raise
        send_command(port, f"SCAM1 ACK {sequence} {zlib.crc32(jpeg):08X}\n".encode("ascii"))
        acknowledged = read_line(port, time.monotonic() + 3)
        if acknowledged != f"SCAM1 ACKED {sequence}".encode("ascii"):
            raise ValueError(f"Unexpected frame acknowledgement: {acknowledged!r}")
        previous = (uptime, returned)
        destination = output_dir / f"frame-{sequence:03d}.jpg"
        with destination.open("xb") as image_file:
            image_file.write(jpeg)
        print(f"{destination.name} 640x480 {len(jpeg)} bytes capture_us={capture_us} "
              f"usb_queue_us={usb_queue_us} usb_rx_us={usb_rx_us} "
              f"heap_free={heap} psram_free={psram} uptime_ms={uptime} returned={returned}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, help="ESP32-S3 USB-Serial/JTAG port")
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--output", required=True, type=Path, help="New output directory")
    args = parser.parse_args()
    if args.count < 1:
        parser.error("--count must be positive")

    try:
        import serial
        from serial.tools.list_ports import comports

        if not any(p.device.casefold() == args.port.casefold() and
                   (p.vid, p.pid) == (0x303A, 0x1001) for p in comports()):
            raise ValueError(f"{args.port} does not identify an ESP32-S3 USB-Serial/JTAG device")
        port = serial.Serial(baudrate=115200, timeout=0.2, write_timeout=2)
        port.port = args.port
        port.dtr = False
        port.rts = False
        with port:
            receive(port, args.count, args.output)
    except (ImportError, OSError, ValueError) as error:
        print(f"Camera diagnostics: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
