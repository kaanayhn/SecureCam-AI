import argparse
import asyncio
from contextlib import AsyncExitStack
from dataclasses import replace
from pathlib import Path
from sys import stderr
from time import perf_counter

from app.camera.esp32 import Esp32Client
from app.camera.frames import CameraError, ImageCamera
from app.camera.source import CameraSource, FixtureCamera
from app.camera.webcam import WebcamCamera
from app.config import AISettings
from app.detection.engine import AIEngine, FrameError
from app.detection.yolo import ModelError, PROJECT_ROOT, YoloDetector
from app.detection.zone import Zone


async def run_demo(args: argparse.Namespace) -> None:
    settings = AISettings.from_env()
    if args.device is not None:
        settings = replace(settings, device=args.device)
    output = args.output.resolve() if args.output is not None else None
    if output is not None:
        if (
            not output.is_relative_to((PROJECT_ROOT / "storage").resolve())
            or output.suffix.lower() not in (".jpg", ".jpeg")
        ):
            raise ValueError("--output must be a JPEG path under storage/")
        if output.exists():
            raise FileExistsError(f"Output already exists: {output}")

    started = perf_counter()
    detector = YoloDetector(settings)
    print(f"Model={detector.path.name} selected_device={detector.device} load_ms={(perf_counter() - started) * 1000:.1f}")
    if detector.fallback_reason:
        print(f"CPU fallback: {detector.fallback_reason}")

    async with AsyncExitStack() as stack:
        source: CameraSource
        match args.source:
            case "simulator":
                source = await stack.enter_async_context(Esp32Client())
            case "webcam":
                source = stack.enter_context(WebcamCamera(settings.webcam_index))
            case "image":
                source = ImageCamera(args.image)
            case _:
                source = FixtureCamera()

        engine = AIEngine(source, detector, Zone(), settings)
        for index in range(1, args.frames + 1):
            frame_started = perf_counter()
            result = await engine.process_next()
            labels = ", ".join(f"{d.class_name} {d.confidence:.3f}" for d in result.detections)
            event_id = result.event.event_id if result.event else "-"
            print(
                f"frame={index} device={detector.actual_device} size={result.width}x{result.height} "
                f"detections={len(result.detections)} [{labels}] zone_violated={result.zone_violated} "
                f"event_id={event_id} inference_ms={result.inference_seconds * 1000:.1f} "
                f"total_ms={result.processing_seconds * 1000:.1f}"
            )
            if index < args.frames:
                await asyncio.sleep(max(0.0, 1 / settings.capture_fps - (perf_counter() - frame_started)))

        if output is not None:
            output.parent.mkdir(parents=True, exist_ok=True)
            with output.open("xb") as file:
                file.write(result.annotated_jpeg)
            print(f"Annotated JPEG: {output}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a bounded, local SecureCam AI demo")
    parser.add_argument("--source", choices=("fixture", "image", "simulator", "webcam"), default="fixture")
    parser.add_argument("--image", type=Path)
    parser.add_argument("--device", choices=("auto", "cpu", "cuda:0"))
    parser.add_argument("--frames", type=int, default=1)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.frames < 1:
        parser.error("--frames must be positive")
    if (args.source == "image") != (args.image is not None):
        parser.error("--source image requires --image, other sources do not accept it")
    try:
        asyncio.run(run_demo(args))
    except (ValueError, OSError, ModelError, CameraError, FrameError) as exc:
        print(f"AI demo: {exc}", file=stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
