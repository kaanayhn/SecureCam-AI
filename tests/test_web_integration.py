import asyncio
from threading import Event

import httpx
import pytest

from app.camera.source import jpeg_size
from app.config import DeviceSettings
from app.main import create_app
from app.security.auth import COOKIE
from app.telegram.sender import FakeTelegram
from scripts.backend_demo import DemoDetector, running_simulator
from test_live_device import running_server

pytestmark = pytest.mark.anyio
ZONE = [[0.15, 0.2], [0.85, 0.2], [0.9, 0.9], [0.1, 0.9]]
SETTINGS = {"confidence": 0.66, "required_frames": 3, "cooldown_seconds": 45, "capture_fps": 2,
            "retention_days": 9, "max_events": 120}


async def test_real_web_http_device_archive_settings_and_logout(backend, web_account, web_login, page_token, device_key):
    settings, _, _ = backend
    credentials, _ = web_account
    enabled = Event()
    sender = FakeTelegram()

    class SwitchedDetector(DemoDetector):
        def detect(self, frame):
            return super().detect(frame) if enabled.is_set() else ()

    app = create_app(
        credentials=credentials, backend=settings, enabled=True, target=DeviceSettings(api_key=device_key),
        detector=SwitchedDetector(), sender=sender, demo=True,
    )
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8000", trust_env=False, timeout=10) as client:
        async with running_server(app, 8000):
            async with running_simulator(device_key):
                assert (await client.get("/api/device/status")).status_code == 401
                assert (await web_login(client)).status_code == 303
                dashboard = await client.get("/")
                assert dashboard.status_code == 200 and "Genel bakış" in dashboard.text
                csrf = page_token(dashboard, meta=True)
                headers = {"X-CSRF-Token": csrf}
                assert (await client.get("/api/device/status")).json()["online"]
                photo = await client.get("/api/device/snapshot")
                assert jpeg_size(photo.content) == (640, 480)
                assert (await client.post("/api/device/control", headers=headers, json={"action": "ARM"})).json()["armed"]
                async with asyncio.timeout(8):
                    while (await client.get("/api/device/status")).json()["device"]["mode"] != "AI_ACTIVE":
                        await asyncio.sleep(.05)
                enabled.set()
                async with asyncio.timeout(8):
                    while not (items := (await client.get("/api/events")).json()["items"]):
                        await asyncio.sleep(.05)
                    event_id = items[0]["id"]
                    while (await client.get("/api/events")).json()["items"][0]["notification_status"] == "PENDING":
                        await asyncio.sleep(.05)
                assert sender.count == 1
                snapshot = await client.get(f"/api/events/{event_id}/image")
                assert snapshot.status_code == 200 and jpeg_size(snapshot.content) == (640, 480)
                assert (await client.put("/api/zone", headers=headers, json={"points": ZONE})).status_code == 200
                assert (await client.put("/api/settings", headers=headers, json=SETTINGS)).status_code == 200
                status = (await client.post("/api/device/control", headers=headers, json={"action": "SILENCE"})).json()
                assert status["armed"] and not status["alarm_active"]
                status = (await client.post("/api/device/control", headers=headers, json={"action": "DISARM"})).json()
                assert not status["armed"]
            assert (await client.get("/api/device/status")).status_code == 503
            old = client.cookies.get(COOKIE)
            assert (await client.post("/logout", data={"csrf": csrf})).status_code == 303
            assert (await client.get("/api/events", headers={"Cookie": f"{COOKIE}={old}"})).status_code == 401
            print(f"WEB_HTTP_EVENT={event_id} SNAPSHOT_BYTES={len(snapshot.content)} OFFLINE=503 LOGOUT=401")
        reopened = create_app(credentials=credentials, backend=settings, enabled=False)
        async with running_server(reopened, 8000):
            assert (await web_login(client)).status_code == 303
            assert (await client.get("/api/zone")).json()["points"] == ZONE
            assert (await client.get("/api/settings")).json()["retention_days"] == 9
            assert (await client.get("/api/events")).json()["items"][0]["id"] == event_id
            print("WEB_HTTP_RESTART settings=PASS zone=PASS archive=PASS")
