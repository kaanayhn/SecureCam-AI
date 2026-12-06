import argparse
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from secrets import token_urlsafe
from socket import AF_INET, SOCK_STREAM, socket
from time import monotonic
from uuid import uuid4

import uvicorn

from app.camera.esp32 import Esp32Client
from app.camera.frames import ImageCamera
from app.camera.source import CameraSource
from app.config import AISettings, BackendSettings, DeviceSettings
from app.database.repository import Repository
from app.database.session import Database
from app.detection.contracts import Detection
from app.detection.yolo import MODEL_DIR, PROJECT_ROOT, YoloDetector
from app.detection.zone import Zone
from app.security.runtime import open_runtime
from app.telegram.sender import FakeTelegram
from simulator.config import SimulatorSettings
from simulator.main import create_app


class DemoDetector:
    def detect(self, frame) -> tuple[Detection, ...]:
        height, width = frame.shape[:2]
        return (Detection("person", 0.92, width * 0.40, height * 0.30, width * 0.60, height * 0.75),)


@asynccontextmanager
async def running_simulator(key: str, camera: CameraSource | None = None):
    app = create_app(SimulatorSettings(api_key=key), camera=camera)
    with socket(AF_INET, SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 8001))
        server = uvicorn.Server(uvicorn.Config(
            app, host="127.0.0.1", port=8001, proxy_headers=False, access_log=False,
            timeout_graceful_shutdown=2,
        ))
        running = asyncio.create_task(server.serve(sockets=[listener]))
        try:
            async with asyncio.timeout(5):
                while not server.started:
                    if running.done():
                        await running
                        raise RuntimeError("Simulated device did not start")
                    await asyncio.sleep(0.01)
            yield
        finally:
            server.should_exit = True
            await running


async def run_demo(args: argparse.Namespace) -> None:
    storage = (PROJECT_ROOT / "storage").resolve()
    output = args.output_dir.resolve() if args.output_dir else storage / "backend-demo" / str(uuid4())
    if not output.is_relative_to(storage) or output == storage:
        raise ValueError("Demo output must be a new subdirectory under storage/")
    output.mkdir(parents=True)
    settings = BackendSettings(database_url=f"sqlite:///{(output / 'securecam.db').as_posix()}", storage_dir=output)
    ai = AISettings(model=str(MODEL_DIR / "yolo11n.pt"), device=args.device)
    camera = ImageCamera(args.image) if args.image is not None else None
    model = await asyncio.to_thread(YoloDetector, ai) if camera is not None else DemoDetector()
    zone = Zone(((0.05, 0.05), (0.95, 0.05), (0.95, 1.0), (0.05, 1.0))) if camera is not None else Zone()
    database = Database(settings.database_url)
    try:
        Repository(database).save_ai(ai, zone)
    finally:
        database.close()

    key = token_urlsafe(24)
    device_settings = DeviceSettings(api_key=key)
    sender = FakeTelegram()
    print("Test mode: real HTTP and SQLite, simulated ESP32 alarm, fake Telegram")
    print(f"Detector: {'YOLO11n' if camera is not None else 'deterministic fake'}")
    async with running_simulator(key, camera), Esp32Client(device_settings) as control:
        await control.send_control("ARM")
        async with open_runtime(settings, ai=ai, detector=model, sender=sender, device_settings=device_settings) as (runtime, repo):
            runtime.start(max_frames=args.frames)
            await runtime.wait()
            events = repo.list_events()
            status = await control.get_status()
            print(f"Mode={status.mode} alarm_active={status.alarm_active} events={len(events)} fake_notifications={sender.count}")
            for event in events:
                print(
                    f"event={event.id} alarm={event.alarm_status} notification={event.notification_status} "
                    f"photo={output / event.image_path if event.image_path else '-'}"
                )
            if isinstance(model, YoloDetector):
                print(f"Actual YOLO device={model.actual_device}")
            if args.show_fallback and runtime.health.last_heartbeat_at is not None:
                async with asyncio.timeout(settings.heartbeat_timeout + 5):
                    while (await control.get_status()).mode != "STANDALONE":
                        await asyncio.sleep(0.05)
                print(f"STANDALONE after {monotonic() - runtime.health.last_heartbeat_at:.3f}s since last heartbeat")
    print(f"Database: {output / 'securecam.db'}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Local backend demo with a dedicated loopback ESP32 simulator")
    parser.add_argument("--test-mode", action="store_true", required=True)
    parser.add_argument("--frames", type=int, default=12)
    parser.add_argument("--image", type=Path, help="Use real YOLO11n on this local image served by the simulator")
    parser.add_argument("--device", choices=("auto", "cpu", "cuda:0"), default="auto")
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--show-fallback", action="store_true")
    args = parser.parse_args()
    if args.frames < 1:
        parser.error("--frames must be positive")
    try:
        asyncio.run(run_demo(args))
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(1, f"Backend demo: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
