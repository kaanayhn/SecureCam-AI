import asyncio
import logging
from contextlib import AsyncExitStack, asynccontextmanager
from contextlib import suppress
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import device, events, pages, settings as settings_api
from app.camera.esp32 import Esp32Client
from app.config import AISettings, BackendSettings, DeviceSettings, TelegramSettings, ai_enabled
from app.security.auth import WebAuth, WebCredentials

ROOT = Path(__file__).resolve().parent.parent
logger = logging.getLogger(__name__)


def create_app(
    *, credentials: WebCredentials | None = None, backend: BackendSettings | None = None,
    ai: AISettings | None = None, target: DeviceSettings | None = None, enabled: bool | None = None,
    detector=None, sender=None, demo: bool = False, auth_clock=None, device_transport=None,
    webcam_demo: bool = False, webcam_telegram: TelegramSettings | None = None,
) -> FastAPI:
    if webcam_telegram is not None and (
        not webcam_demo or not webcam_telegram.valid_bot_token or not webcam_telegram.private_destination
    ):
        raise ValueError("Gerçek Telegram için webcam demosu ve .env içinde doğrulanmış özel alıcı gerekir.")
    if webcam_demo and (
        not demo or enabled is not True or backend is None or backend.camera_source != "webcam"
        or target is not None or device_transport is not None or sender is not None
    ):
        raise ValueError("Webcam demo requires its private simulator configuration")

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        auth_options = {"clock": auth_clock} if auth_clock is not None else {}
        application.state.web_auth = WebAuth(credentials or WebCredentials.from_env(), **auth_options)
        application.state.password_slots = asyncio.Semaphore(2)
        active = ai_enabled() if enabled is None else enabled
        application.state.ai_enabled = active
        application.state.ai_state = "starting" if active else "off"
        application.state.webcam_open_failed = False
        telegram = TelegramSettings.from_env()
        application.state.telegram_state = "test" if sender or demo else (
            "configured" if telegram.valid_bot_token and telegram.private_destination else "unconfigured"
        )
        if webcam_telegram is not None:
            application.state.telegram_state = "real"
        if not active and not application.state.web_auth.configured:
            yield
            return

        options, defaults = backend or BackendSettings.from_env(), ai or AISettings.from_env()
        if active and options.camera_source == "webcam" and not webcam_demo:
            raise ValueError("Web panel webcam requires explicit webcam demo mode")
        device_settings = None if webcam_demo else target or DeviceSettings.from_env()
        stopping = asyncio.Event()
        async with AsyncExitStack() as resources:
            simulator = None
            if webcam_demo:
                from simulator.webcam_demo import WebcamSimulator

                simulator = WebcamSimulator()
                await resources.enter_async_context(simulator.lifespan())
            if application.state.web_auth.configured:
                from app.database.repository import Repository
                from app.database.session import Database
                from app.security.storage import SnapshotStore

                database = await asyncio.to_thread(Database, options.database_url)
                resources.callback(database.close)
                repo = Repository(database)
                saved_ai, zone = await asyncio.to_thread(repo.load_ai, defaults)
                saved_retention = await asyncio.to_thread(repo.load_retention, options)
                client = await resources.enter_async_context(
                    simulator.client() if simulator else Esp32Client(device_settings, transport=device_transport)
                )
                application.state.panel = settings_api.Panel(
                    repo, SnapshotStore(options.storage_dir), client, saved_ai, zone, saved_retention,
                )

            async def run_ai() -> None:
                from app.camera.frames import CameraError
                from app.security.runtime import open_runtime
                from app.telegram.sender import FakeTelegram

                runtime_sender = FakeTelegram() if demo and not webcam_demo and sender is None else sender

                try:
                    async with open_runtime(
                        options, ai=defaults, detector=detector, sender=runtime_sender, device_settings=device_settings,
                        webcam_simulator=simulator, webcam_telegram=webcam_telegram,
                    ) as (runtime, _):
                        if stopping.is_set():
                            return
                        if panel := application.state.panel:
                            async with panel.lock:
                                if stopping.is_set():
                                    return
                                runtime.configure(panel.ai, panel.zone, panel.backend, reset=True)
                                application.state.ai_runtime = runtime
                        else:
                            application.state.ai_runtime = runtime
                        runtime.start()
                        await runtime.wait()
                except Exception as exc:
                    if webcam_demo and isinstance(exc, CameraError):
                        application.state.webcam_open_failed = True
                    logger.error("AI runtime stopped (%s)", type(exc).__name__)
                    application.state.ai_state = "error"
                finally:
                    application.state.ai_runtime = None

            worker = asyncio.create_task(run_ai()) if active else None
            try:
                yield
            finally:
                stopping.set()
                if application.state.ai_runtime is not None:
                    with suppress(Exception):
                        await application.state.ai_runtime.stop()
                if worker is not None:
                    await worker
                application.state.panel = None
                application.state.web_auth = None

    application = FastAPI(
        title="SecureCam AI", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None,
    )
    application.state.demo = demo
    application.state.webcam_demo = webcam_demo
    application.state.webcam_real_telegram = webcam_telegram is not None
    application.state.webcam_open_failed = False
    application.state.web_auth = None
    application.state.panel = None
    application.state.ai_runtime = None
    application.state.ai_state = "off"
    application.state.telegram_state = "unconfigured"
    application.state.ai_enabled = False
    application.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
    for router in (pages.router, device.router, events.router, settings_api.router):
        application.include_router(router)

    @application.middleware("http")
    async def security_headers(request: Request, call_next):
        content_length = request.headers.get("content-length", "")
        if request.method in ("PUT", "POST", "PATCH", "DELETE") and (
            (content_length.isdecimal() and int(content_length) > 32_768)
            or request.headers.get("transfer-encoding")
        ):
            response = JSONResponse({"detail": "İstek boyutu geçersiz."}, status_code=413)
        else:
            response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' blob:; "
            "connect-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @application.exception_handler(RequestValidationError)
    async def invalid_request(_request, _exception):
        return JSONResponse({"detail": "Gönderilen değerleri ve izin verilen aralıkları kontrol edin."}, status_code=422)

    @application.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "securecam-ai"}

    return application


app = create_app()
