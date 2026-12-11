import asyncio
from contextlib import asynccontextmanager
from dataclasses import replace
from threading import Event
from unittest.mock import Mock
from uuid import uuid4

import httpx
import numpy as np
import pytest

from app.camera.source import jpeg_size
from app.config import AISettings, DeviceSettings, TelegramSettings
from app.main import create_app
from scripts.backend_demo import DemoDetector
from scripts.web_runner import webcam_options

pytestmark = pytest.mark.anyio


@pytest.fixture
def webcam(monkeypatch):
    device = Mock()
    device.isOpened.return_value = True
    read_error = Event()
    frame = np.full((48, 64, 3), 120, dtype=np.uint8)
    device.read.side_effect = lambda: (False, None) if read_error.is_set() else (True, frame)
    factory = Mock(return_value=device)
    monkeypatch.setattr("app.camera.webcam.cv2.VideoCapture", factory)
    return factory, device, read_error


@pytest.fixture
def panel(backend, web_account):
    settings, _, _ = backend
    credentials, _ = web_account

    @asynccontextmanager
    async def open_panel(**kwargs):
        options = {
            "ai": AISettings(webcam_index=3, capture_fps=12, required_frames=2),
            "backend": replace(settings, camera_source="webcam"),
            "detector": DemoDetector(),
        }
        options.update(kwargs)
        app = create_app(credentials=credentials, enabled=True, demo=True, webcam_demo=True, **options)
        async with app.router.lifespan_context(app), httpx.AsyncClient(
            base_url="http://test", transport=httpx.ASGITransport(app=app),
        ) as client:
            yield client

    return open_panel


async def until_status(client, condition):
    async with asyncio.timeout(5):
        while True:
            status = (await client.get("/api/device/status")).json()
            if condition(status):
                return status
            await asyncio.sleep(.02)


def test_webcam_launcher_uses_real_model_and_ignores_external_targets(monkeypatch):
    monkeypatch.setenv("DEVICE_BASE_URL", "http://192.0.2.10")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///production.db")
    monkeypatch.setenv("YOLO_MODEL", "other-model.pt")
    monkeypatch.setenv("AI_DEVICE", "cpu")
    run_id = uuid4()
    options = webcam_options(run_id)
    assert options["webcam_demo"] and options["enabled"]
    assert options["backend"].camera_source == "webcam"
    assert options["backend"].storage_dir.name == str(run_id)
    assert str(run_id) in options["backend"].database_url
    assert options["ai"].model == "yolo11n.pt" and options["ai"].device == "auto"
    assert not ({"target", "detector", "sender"} & options.keys())
    with pytest.raises(ValueError, match="private simulator"):
        create_app(**options, target=DeviceSettings(base_url="http://192.0.2.10"))


async def test_webcam_panel_archive_and_alarm_stay_on_local_simulator(
    monkeypatch, panel, webcam, web_login, page_token,
):
    factory, camera, read_error = webcam
    monkeypatch.setenv("DEVICE_BASE_URL", "http://192.0.2.10")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-only")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")

    def no_external(*args, **kwargs):
        pytest.fail("Webcam demo tried to open a network connection or use Telegram")

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", no_external)
    monkeypatch.setattr("app.telegram.sender.TelegramSender.__init__", no_external)
    factory.assert_not_called()
    async with panel() as client:
        assert (await client.get("/api/device/snapshot")).status_code == 401
        assert (await web_login(client)).status_code == 303
        dashboard = await client.get("/")
        assert "Webcam Demo — Sanal ESP32" in dashboard.text
        assert "Webcam Demo — Sanal ESP32" in (await client.get("/zone")).text
        headers = {"X-CSRF-Token": page_token(dashboard, meta=True)}
        assert (await client.post("/api/device/control", json={"action": "ARM"})).status_code == 403
        status = await until_status(client, lambda status: status["device"]["mode"] == "AI_ACTIVE")
        assert status["telegram"] == "test" and status["device"]["camera_ok"]
        raw = await client.get("/api/device/snapshot")
        assert raw.status_code == 200 and raw.headers["cache-control"] == "no-store"
        assert jpeg_size(raw.content) == (64, 48)
        assert (await client.post("/api/device/control", headers=headers, json={"action": "ARM"})).json()["armed"]
        async with asyncio.timeout(5):
            while True:
                items = (await client.get("/api/events")).json()["items"]
                if items and items[0]["alarm_status"] == "APPLIED" and items[0]["notification_status"] == "SENT":
                    break
                await asyncio.sleep(.02)
        image = await client.get(f"/api/events/{items[0]['id']}/image")
        assert image.status_code == 200 and jpeg_size(image.content) == (64, 48)
        assert image.content != raw.content
        assert (await client.get("/api/device/status")).json()["device"]["alarm_active"]
        read_error.set()
        failed = await until_status(client, lambda status: status["ai_status"] == "error")
        assert not failed["device"]["camera_ok"]
        assert (await client.get("/api/device/snapshot")).status_code == 503
        assert len((await client.get("/api/events")).json()["items"]) == 1
        outcome = await client.post("/api/device/control", headers=headers, json={"action": "DISARM"})
        assert not outcome.json()["armed"] and not outcome.json()["alarm_active"]
    factory.assert_called_once_with(3)
    camera.release.assert_called_once()


async def test_webcam_open_error_visible_without_fake_frame(panel, webcam, web_login):
    _, camera, _ = webcam
    camera.isOpened.return_value = False
    async with panel() as client:
        assert (await web_login(client)).status_code == 303
        status = await until_status(client, lambda status: status["ai_status"] == "error")
        assert not status["device"]["camera_ok"] and status["device"]["mode"] == "STANDALONE"
        response = await client.get("/api/device/snapshot")
        assert response.status_code == 503 and "Webcam açılamadı" in response.json()["detail"]
    camera.release.assert_called_once()


async def test_webcam_rejects_stale_cached_frame_during_slow_read(panel, webcam, backend, web_login):
    _, camera, _ = webcam
    settings, _, _ = backend
    release_read = Event()
    async with panel(backend=replace(settings, camera_source="webcam", frame_max_age=.35)) as client:
        try:
            assert (await web_login(client)).status_code == 303
            await until_status(client, lambda status: status["device"]["camera_ok"])
            assert (await client.get("/api/device/snapshot")).status_code == 200
            camera.read.side_effect = lambda: (release_read.wait(3), None)
            stale = await until_status(client, lambda status: status["ai_status"] == "stale")
            assert not stale["device"]["camera_ok"]
            assert (await client.get("/api/device/snapshot")).status_code == 503
        finally:
            release_read.set()


@pytest.mark.parametrize("accepted", [True, False])
async def test_explicit_real_telegram_sends_only_the_marked_event_image(
    monkeypatch, panel, webcam, web_login, page_token, accepted,
):
    requests = []

    async def telegram_only(_transport, request):
        assert request.url.host == "api.telegram.org" and request.url.path.endswith("/sendPhoto")
        requests.append(await request.aread())
        return httpx.Response(200, json={"ok": accepted, "result": {"message_id": 22}})

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", telegram_only)
    settings = TelegramSettings("123:fixture-token", "58", "58")
    async with panel(webcam_telegram=settings) as client:
        assert (await web_login(client)).status_code == 303
        dashboard = await client.get("/")
        assert "Gerçek Telegram açık" in dashboard.text
        headers = {"X-CSRF-Token": page_token(dashboard, meta=True)}
        status = await until_status(client, lambda status: status["device"]["camera_ok"])
        assert status["telegram"] == "real"
        assert (await client.get("/api/device/snapshot")).status_code == 200
        assert not requests
        assert (await client.post("/api/device/control", headers=headers, json={"action": "ARM"})).status_code == 200
        async with asyncio.timeout(5):
            while True:
                events = (await client.get("/api/events")).json()["items"]
                if events and events[0]["notification_status"] in ("SENT", "FAILED"):
                    break
                await asyncio.sleep(.02)
        event = events[0]
        assert event["alarm_status"] == "APPLIED"
        assert event["notification_status"] == ("SENT" if accepted else "FAILED")
        assert (await client.get("/api/device/status")).json()["ai_status"] == "healthy"
        marked = await client.get(f"/api/events/{event['id']}/image")
        assert len(requests) == 1 and marked.content in requests[0]
        assert all(label.encode() in requests[0] for label in ("Kişi sayısı", "Güven oranı", "Olay zamanı"))
