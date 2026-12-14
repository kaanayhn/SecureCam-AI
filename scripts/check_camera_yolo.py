"""Run the SecureCam AI image pipeline against the read-only LAN camera diagnostics."""

import argparse
import asyncio
from contextlib import closing
import http.client
from io import BytesIO
import ipaddress
import json
from math import ceil, floor
from pathlib import Path
from statistics import fmean
from time import perf_counter, process_time
from urllib.parse import urlsplit

from dotenv import load_dotenv
from PIL import JpegImagePlugin
import torch

from app.config import AISettings, DeviceSettings
from app.detection.engine import AIEngine, FrameError, FrameResult
from app.detection.yolo import ModelError, PROJECT_ROOT, YoloDetector
from app.detection.zone import Zone
from scripts.check_camera_http import MAX_JPEG, PRIVATE_LAN, get, get_status, validate_snapshot


class DiagnosticCamera:
    """Fetch one fresh JPEG per AI iteration from the dedicated camera firmware."""

    def __init__(self, connection: http.client.HTTPConnection, key: str) -> None:
        self.connection = connection
        self.key = key
        self.capture_id = 0
        self.request_ms = 0.0
        self.http_failures = 0

    async def get_snapshot(self) -> bytes:
        return await asyncio.to_thread(self._fetch)

    def _fetch(self) -> bytes:
        try:
            headers, jpeg, self.request_ms, _ = get(self.connection, "/snapshot", self.key, MAX_JPEG)
        except (OSError, ValueError, http.client.HTTPException):
            self.http_failures += 1
            self.connection.close()
            raise
        validate_snapshot(headers, jpeg)
        capture_id = int(headers["X-Capture-Id"])
        if capture_id <= self.capture_id:
            raise ValueError("Non-increasing camera capture ID")
        with JpegImagePlugin.JpegImageFile(BytesIO(jpeg)) as image:
            if image.size != (640, 480):
                raise ValueError(f"Expected 640x480 JPEG, got {image.size}")
        self.capture_id = capture_id
        return jpeg


def camera_address(settings: DeviceSettings) -> tuple[str, int]:
    url = urlsplit(settings.base_url)
    if url.scheme != "http" or url.username is not None or url.password is not None or (
        url.path not in ("", "/") or url.query or url.fragment
    ):
        raise ValueError("DEVICE_BASE_URL must be a bare HTTP URL for the diagnostic camera")
    address = ipaddress.IPv4Address(url.hostname or "")
    if not any(address in subnet for subnet in PRIVATE_LAN):
        raise ValueError("DEVICE_BASE_URL must point to an RFC 1918 IPv4 address")
    if not settings.api_key or len(settings.api_key) > 256 or any(
        not 33 <= ord(char) <= 126 for char in settings.api_key
    ):
        raise ValueError("DEVICE_API_KEY must contain 1 to 256 printable ASCII characters without spaces")
    port = url.port if url.port is not None else 80
    if not 1 <= port <= 65535:
        raise ValueError("Invalid port in DEVICE_BASE_URL")
    return str(address), port


def sample_row(frame: FrameResult, camera: DiagnosticCamera, index: int) -> dict:
    if (frame.width, frame.height) != (640, 480):
        raise ValueError("Unexpected OpenCV output dimensions")
    return dict(
        frame=index, capture_id=camera.capture_id, jpeg_bytes=len(frame.source_jpeg), http_ms=camera.request_ms,
        decode_ms=frame.decode_seconds * 1000, inference_ms=frame.inference_seconds * 1000,
        end_to_end_ms=frame.processing_seconds * 1000, inside=frame.zone_violated,
        event=frame.event is not None, people=[
            dict(confidence=d.confidence, box=[d.x1, d.y1, d.x2, d.y2])
            for d in frame.detections if d.class_name == "person"
        ],
    )


def verify_case(case: str, rows: list[dict], failures: int, required: int) -> bool:
    if failures or not rows:
        return False
    if case == "observe":
        return True
    if len(rows) < required:
        return False
    if case == "empty":
        return all(not row["people"] and not row["event"] for row in rows)
    if case == "outside":
        return sum(bool(row["people"]) for row in rows) >= required and all(
            not row["inside"] and not row["event"] for row in rows
        )
    if case == "inside":
        streak = 0
        for row in rows:
            streak = streak + 1 if row["inside"] else 0
            if row["event"] or streak >= required:
                return row["event"] and streak == required
        return False
    raise ValueError(f"Unknown diagnostic case: {case}")


def timings(rows: list[dict], name: str) -> dict:
    values = [row[name] for row in rows]
    return dict(min=min(values), mean=fmean(values), max=max(values)) if values else {}


async def run(args: argparse.Namespace, settings: DeviceSettings) -> bool:
    host, port = camera_address(settings)
    ai = AISettings(device="cuda:0")
    detector = YoloDetector(ai)
    zone = Zone(json.loads(args.zone_file.read_text(encoding="utf-8-sig"))) if args.zone_file else Zone()
    gpu = torch.cuda.get_device_name(0)
    with closing(http.client.HTTPConnection(host, port, timeout=settings.read_timeout)) as connection:
        camera = DiagnosticCamera(connection, settings.api_key)
        _, health, _, _ = get(connection, "/health", camera.key, 4096)
        if json.loads(health) != {"ok": True, "camera_ok": True}:
            raise ValueError("Camera health check failed")
        engine = AIEngine(camera, detector, zone, ai, rotate_180=args.rotate_180)
        warmup = await engine.process_next(allow_events=False)
        if detector.actual_device != "cuda:0":
            raise ValueError("YOLO predictor did not use cuda:0")
        sample_row(warmup, camera, 0)
        before = get_status(connection, camera.key)
        print(json.dumps(dict(model=detector.path.name, device=detector.actual_device, gpu=gpu,
                              confidence=ai.confidence, required_frames=ai.required_frames,
                              capture_target_fps=ai.capture_fps, rotate_180=args.rotate_180,
                              zone=zone.points)), flush=True)
        torch.cuda.reset_peak_memory_stats()
        start = perf_counter()
        cpu_started = process_time()
        end = start + args.duration
        next_frame = start
        period = 1 / ai.capture_fps
        rows: list[dict] = []
        failures = consecutive_failures = missed_slots = 0
        marked = None
        marked_event = False
        while True:
            await asyncio.sleep(max(0.0, min(next_frame, end) - perf_counter()))
            frame_started = perf_counter()
            if frame_started >= end:
                break
            try:
                result = await engine.process_next()
                row = sample_row(result, camera, len(rows) + 1)
            except FrameError as exc:
                failures += 1
                consecutive_failures += 1
                print(json.dumps(dict(error=str(exc), stage=exc.stage)), flush=True)
                if exc.stage != "capture" or consecutive_failures >= 3:
                    break
            else:
                consecutive_failures = 0
                rows.append(row)
                print(json.dumps(row), flush=True)
                if marked is None or (row["people"] and marked[0] == 0) or (row["event"] and not marked_event):
                    marked = (len(row["people"]), result.annotated_jpeg)
                    marked_event = row["event"]
            next_frame += period
            finished = perf_counter()
            if next_frame <= finished and next_frame < end:
                # Skip elapsed capture slots, so a delayed request cannot create a backlog.
                elapsed_slots = floor((finished - next_frame) / period) + 1
                missed = min(elapsed_slots, ceil((end - next_frame) / period))
                missed_slots += missed
                next_frame += missed * period
        elapsed = perf_counter() - start
        cpu_seconds = process_time() - cpu_started
        after = get_status(connection, camera.key)
        continuity = after["uptime_ms"] > before["uptime_ms"] and after["reset_reason"] == before["reset_reason"]
        counters_ok = all(after[key] - before[key] == len(rows) for key in (
            "attempts", "acquired", "returned", "sent",
        )) and after["failed"] == before["failed"]
        passed = elapsed >= args.duration and continuity and counters_ok and verify_case(
            args.case, rows, failures, ai.required_frames,
        )
        print(json.dumps(dict(
            case=args.case, passed=passed, frames=len(rows), errors=failures, http_failures=camera.http_failures,
            elapsed_s=elapsed, fps=len(rows) / elapsed, missed_capture_slots=missed_slots,
            cpu_percent_one_core=100 * cpu_seconds / elapsed,
            cuda_memory_peak_bytes=torch.cuda.max_memory_allocated(), http_ms=timings(rows, "http_ms"),
            jpeg_decode_ms=timings(rows, "decode_ms"), yolo_ms=timings(rows, "inference_ms"),
            end_to_end_ms=timings(rows, "end_to_end_ms"), event_frames=[r["frame"] for r in rows if r["event"]],
            people_frames=sum(bool(r["people"]) for r in rows), inside_frames=sum(r["inside"] for r in rows),
            before=before, after=after, continuity=continuity, counters_ok=counters_ok,
        )), flush=True)
        if args.output is not None and marked is not None:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("xb") as output:
                output.write(marked[1])
        return passed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration", type=int, default=60, help="Seconds in the measured run")
    parser.add_argument("--case", choices=("observe", "empty", "outside", "inside"), default="observe")
    parser.add_argument("--rotate-180", action="store_true", help="Correct an upside-down camera for this run")
    parser.add_argument("--zone-file", type=Path, help="JSON array of normalized polygon points for this run")
    parser.add_argument("--output", type=Path, help="New annotated JPEG path under storage/")
    args = parser.parse_args()
    if args.duration < 1:
        parser.error("--duration must be positive")
    if args.output is not None:
        args.output = args.output.resolve()
        if not args.output.is_relative_to((PROJECT_ROOT / "storage").resolve()) or (
            args.output.suffix.lower() not in (".jpg", ".jpeg") or args.output.exists()
        ):
            parser.error("--output must be a new JPEG path under storage/")
    load_dotenv(PROJECT_ROOT / ".env", encoding="utf-8-sig", interpolate=False)
    try:
        return 0 if asyncio.run(run(args, DeviceSettings.from_env())) else 1
    except (FrameError, ModelError, OSError, ValueError, KeyError, TypeError, http.client.HTTPException) as exc:
        parser.exit(1, f"Camera AI diagnostics: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
