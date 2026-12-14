"""Verify authenticated HTTP snapshots on the camera diagnostics LAN."""

import argparse
import getpass
import http.client
import io
import ipaddress
import json
import os
import statistics
import time
import zlib
from pathlib import Path

from PIL import Image

MAX_JPEG = 512 * 1024
PRIVATE_LAN = tuple(map(ipaddress.IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))


def get(connection, path, key, limit):
    started = time.perf_counter_ns()
    connection.request("GET", path, headers={"X-Device-Key": key})
    with connection.getresponse() as response:
        if response.status != 200:
            raise ValueError(f"GET {path} returned HTTP {response.status}")
        body_started = time.perf_counter_ns()
        length = response.getheader("Content-Length")
        if length is None or not length.isdecimal() or not 0 < int(length) <= limit:
            raise ValueError(f"Invalid Content-Length for {path}")
        body = response.read(int(length))
        ended = time.perf_counter_ns()
        if len(body) != int(length):
            raise ValueError(f"Incomplete response for {path}")
        return response.headers, body, (ended - started) / 1_000_000, (ended - body_started) / 1_000_000


def get_status(connection, key):
    _, body, _, _ = get(connection, "/status", key, 4096)
    status = json.loads(body)
    if status["camera_pid"] != 0x3660:
        raise ValueError("Device did not report OV3660 PID 0x3660")
    if status["acquired"] != status["returned"] or min(status["heap_free"], status["psram_free"]) <= 0:
        raise ValueError("Invalid framebuffer or memory accounting")
    return status


def validate_snapshot(headers, jpeg):
    if headers.get_content_type() != "image/jpeg":
        raise ValueError("Snapshot response is not image/jpeg")
    if not jpeg.startswith(b"\xff\xd8") or not jpeg.endswith(b"\xff\xd9"):
        raise ValueError("JPEG start or end marker missing")
    if headers["X-JPEG-CRC32"] != f"{zlib.crc32(jpeg):08X}":
        raise ValueError("JPEG CRC32 mismatch")


def capture(connection, key, previous):
    headers, jpeg, request_ms, receive_ms = get(connection, "/snapshot", key, MAX_JPEG)
    validate_snapshot(headers, jpeg)
    with Image.open(io.BytesIO(jpeg)) as image:
        if image.format != "JPEG" or image.size != (640, 480):
            raise ValueError(f"Expected 640x480 JPEG, got {image.format} {image.size}")
        image.load()

    status = get_status(connection, key)
    if (
        status["attempts"] != int(headers["X-Capture-Id"])
        or status["last_capture_us"] != int(headers["X-Capture-Us"])
        or status["last_jpeg_bytes"] != len(jpeg)
        or status["uptime_ms"] < previous["uptime_ms"]
        or status["failed"] != previous["failed"]
        or any(status[name] != previous[name] + 1 for name in ("attempts", "acquired", "returned", "sent"))
    ):
        raise ValueError("Capture counters, framebuffer return or uptime discontinuity")
    metrics = dict(jpeg_bytes=len(jpeg), capture_us=status["last_capture_us"],
                   server_send_us=status["last_send_us"], client_body_ms=receive_ms, request_ms=request_ms,
                   heap_free=status["heap_free"], psram_free=status["psram_free"], returned=status["returned"])
    return jpeg, status, metrics


def check(connection, key, count, output=None):
    _, body, _, _ = get(connection, "/health", key, 4096)
    if json.loads(body) != {"ok": True, "camera_ok": True}:
        raise ValueError("Camera health check failed")
    before = previous = get_status(connection, key)
    if output is not None:
        output.mkdir(parents=True, exist_ok=False)

    started = time.perf_counter_ns()
    rows = []
    for number in range(1, count + 1):
        jpeg, previous, metrics = capture(connection, key, previous)
        row = dict(frame=number, **metrics)
        rows.append(row)
        if output is not None:
            (output / f"frame-{number:03d}.jpg").write_bytes(jpeg)
        print(json.dumps(row), flush=True)

    elapsed_ns = time.perf_counter_ns() - started
    snapshot_ms = sum(row["request_ms"] for row in rows)
    validated_fps = 1_000_000_000 * count / elapsed_ns if elapsed_ns else None
    snapshot_only_fps = 1000 * count / snapshot_ms if snapshot_ms else None
    summary = dict(frames=count, resolution=[640, 480], validated_fps=validated_fps,
                   snapshot_only_fps=snapshot_only_fps,
                   series_at_least_2_fps=validated_fps >= 2 if validated_fps is not None else None,
                   mean_capture_us=statistics.fmean(row["capture_us"] for row in rows),
                   mean_server_send_us=statistics.fmean(row["server_send_us"] for row in rows),
                   mean_client_body_ms=statistics.fmean(row["client_body_ms"] for row in rows),
                   heap_delta=previous["heap_free"] - before["heap_free"],
                   psram_delta=previous["psram_free"] - before["psram_free"])
    print(json.dumps(summary), flush=True)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True, type=ipaddress.IPv4Address)
    parser.add_argument("--port", type=int, default=80)
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--output", type=Path, help="New directory for validated JPEGs")
    args = parser.parse_args()
    if not any(args.host in subnet for subnet in PRIVATE_LAN):
        parser.error("--host must be an RFC 1918 IPv4 address")
    if not 1 <= args.port <= 65535 or args.count < 1:
        parser.error("Invalid port or capture count")
    key = os.getenv("DEVICE_API_KEY") or getpass.getpass("Device key: ")
    if not key or len(key) > 256 or any(not 33 <= ord(char) <= 126 for char in key):
        parser.error("Device key must contain 1–256 printable ASCII characters without spaces")
    connection = http.client.HTTPConnection(str(args.host), args.port, timeout=8)
    try:
        check(connection, key, args.count, args.output)
    except (OSError, ValueError, TypeError, KeyError, http.client.HTTPException) as error:
        parser.exit(1, f"HTTP camera diagnostics: {error}\n")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
