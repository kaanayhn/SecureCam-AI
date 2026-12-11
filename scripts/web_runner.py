import argparse
import asyncio
import os
import webbrowser
from contextlib import ExitStack, contextmanager
from dataclasses import replace
from pathlib import Path
from secrets import token_urlsafe
from socket import AF_INET, SOCK_STREAM, socket
from time import monotonic, sleep
from uuid import UUID, uuid4

import httpx
import uvicorn
from dotenv import load_dotenv

from app.config import AISettings, BackendSettings, DeviceSettings, TelegramSettings
from app.main import create_app
from app.security.auth import WebAuth, WebCredentials
from app.security.lease import runtime_lease

ROOT = Path(__file__).resolve().parents[1]
CONTROL = ROOT / "storage" / "web-control"
ACTIVE = CONTROL / "active"
PANEL_URL = "http://127.0.0.1:8000"


class ManagedServer(uvicorn.Server):
    @contextmanager
    def capture_signals(self):
        yield


def listener(stack: ExitStack, port: int):
    bound = stack.enter_context(socket(AF_INET, SOCK_STREAM))
    try:
        bound.bind(("127.0.0.1", port))
    except OSError as exc:
        raise OSError(f"{port} portuna bağlanılamadı. Portun boş olduğunu kontrol edin.") from exc
    return bound


def webcam_options(generation: UUID) -> dict:
    storage = ROOT / "storage" / "web-demo" / str(generation)
    return {
        "demo": True, "webcam_demo": True, "enabled": True,
        "ai": replace(AISettings.from_env(), model="yolo11n.pt", device="auto"),
        "backend": BackendSettings(
            database_url=f"sqlite:///{(storage / 'securecam.db').as_posix()}",
            storage_dir=storage, camera_source="webcam",
        ),
    }


async def serve(demo: bool, open_browser: bool, generation: UUID, *, webcam: bool = False,
                real_telegram: bool = False) -> None:
    credentials = WebCredentials.from_env()
    if not WebAuth(credentials).configured:
        raise ValueError("Önce create_web_credentials betiğiyle web kimlik bilgilerini oluşturun.")
    shutdown = CONTROL / f"stop-{generation}"
    with ExitStack() as stack:
        panel_listener = listener(stack, 8000)
        servers = []
        application_options = {"credentials": credentials}
        probes = [(f"{PANEL_URL}/api/health", {})]
        if webcam:
            application_options.update(webcam_options(generation))
            storage = application_options["backend"].storage_dir
            if real_telegram:
                application_options["webcam_telegram"] = TelegramSettings.from_file(ROOT / ".env")
        elif demo:
            from app.telegram.sender import FakeTelegram
            from scripts.backend_demo import DemoDetector
            from simulator.config import SimulatorSettings
            from simulator.main import create_app as simulator_app

            device_listener = listener(stack, 8001)
            key = token_urlsafe(32)
            storage = ROOT / "storage" / "web-demo" / str(generation)
            backend = BackendSettings(database_url=f"sqlite:///{(storage / 'securecam.db').as_posix()}", storage_dir=storage)
            application_options.update(
                enabled=True, backend=backend, target=DeviceSettings(api_key=key),
                detector=DemoDetector(), sender=FakeTelegram(), demo=True,
            )
            simulator = simulator_app(SimulatorSettings(api_key=key))
            servers.append((simulator, 8001, device_listener))
            probes.append(("http://127.0.0.1:8001/health", {"X-Device-Key": key}))

        servers.append((create_app(**application_options), 8000, panel_listener))
        workers = [ManagedServer(uvicorn.Config(
            app, host="127.0.0.1", port=port, access_log=False, proxy_headers=False,
            timeout_graceful_shutdown=4,
        )) for app, port, _ in servers]
        running = [
            asyncio.create_task(worker.serve(sockets=[bound]))
            for worker, (_, _, bound) in zip(workers, servers, strict=True)
        ]
        try:
            async with asyncio.timeout(12):
                while not all(worker.started for worker in workers):
                    if any(task.done() for task in running):
                        raise RuntimeError("Hizmet başlatılamadı.")
                    await asyncio.sleep(.03)
            async with httpx.AsyncClient(trust_env=False, timeout=3) as client:
                for url, headers in probes:
                    health = await client.get(url, headers=headers)
                    if health.status_code != 200:
                        raise RuntimeError("Başlangıç sağlık denetimi başarısız.")
            print(f"SecureCam AI: {PANEL_URL}", flush=True)
            if webcam:
                print(f"Webcam Demo — Sanal ESP32 · geçici arşiv: {storage}", flush=True)
                if real_telegram:
                    print("Gerçek Telegram açık. İşaretli webcam ihlal fotoğrafları özel sohbete gönderilir.", flush=True)
            elif demo:
                print(f"Simülatör demosu · geçici arşiv: {storage}", flush=True)
            print("Durdurmak için Ctrl+C veya ikinci terminalde scripts/stop.ps1.", flush=True)
            if open_browser:
                await asyncio.to_thread(webbrowser.open, PANEL_URL)
            while not shutdown.exists():
                if any(task.done() for task in running):
                    raise RuntimeError("Bir hizmet beklenmedik şekilde durdu.")
                await asyncio.sleep(.15)
        finally:
            for worker in workers:
                worker.should_exit = True
            await asyncio.gather(*running, return_exceptions=True)
            shutdown.unlink(missing_ok=True)


def request_stop() -> int:
    try:
        generation = UUID(ACTIVE.read_text(encoding="ascii").strip())
    except FileNotFoundError:
        print("Bu betiğin başlattığı çalışan bir panel bulunamadı.")
        return 0
    except (OSError, UnicodeError, ValueError):
        print("Panel oturumu doğrulanamadı.")
        return 1
    (CONTROL / f"stop-{generation}").touch()
    until = monotonic() + 20
    while monotonic() < until:
        try:
            if ACTIVE.read_text(encoding="ascii").strip() != str(generation):
                break
        except FileNotFoundError:
            break
        sleep(.15)
    else:
        print("Panel durdurma isteğine henüz yanıt vermedi.")
        return 1
    print("SecureCam AI servisleri durdu.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="SecureCam AI yerel panel başlatıcısı")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--webcam", action="store_true")
    parser.add_argument("--real-telegram", action="store_true")
    parser.add_argument("--open-browser", action="store_true")
    parser.add_argument("--stop", action="store_true")
    args = parser.parse_args()
    if args.webcam and (not args.demo or args.stop):
        parser.error("--webcam requires --demo and cannot be used with --stop")
    if args.real_telegram and not (args.demo and args.webcam and not args.stop):
        parser.error("--real-telegram requires --demo --webcam and cannot be used with --stop")
    if args.stop:
        return request_stop()
    load_dotenv(ROOT / ".env", override=False, interpolate=False, encoding="utf-8-sig")
    try:
        with runtime_lease(CONTROL / "launcher.lock"):
            generation = uuid4()
            temporary = CONTROL / str(generation)
            temporary.write_text(str(generation), encoding="ascii")
            os.replace(temporary, ACTIVE)
            try:
                asyncio.run(serve(args.demo, args.open_browser, generation, webcam=args.webcam,
                                  real_telegram=args.real_telegram))
            finally:
                ACTIVE.unlink(missing_ok=True)
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError, ValueError, httpx.HTTPError) as exc:
        parser.exit(1, f"Panel başlatıcısı: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
