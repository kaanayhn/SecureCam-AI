import asyncio
from threading import Event

import httpx
import pytest

from app.config import AISettings
from app.database.models import NotificationStatus
from app.detection.contracts import Detection
from app.detection.engine import AIEngine
from app.detection.zone import Zone
from app.main import create_app
from app.security.event_service import EventService
from app.security.runtime import AIRuntime
from app.security.storage import SnapshotStore
from app.telegram.sender import FakeTelegram

pytestmark = pytest.mark.anyio
POLYGON = [[0.1, 0.1], [0.9, 0.1], [0.9, 0.9], [0.1, 0.9]]
PERSON = Detection("person", 0.91, 230, 100, 390, 300)


async def test_zone_saves_and_persists_after_restart(backend, signed_web, web_account, web_login):
    _, client, headers = signed_web
    response = await client.put("/api/zone", json={"points": POLYGON}, headers=headers)
    assert response.status_code == 200 and response.json()["points"] == POLYGON
    config, _, _ = backend
    credentials, _ = web_account
    second = create_app(credentials=credentials, backend=config, enabled=False)
    async with second.router.lifespan_context(second):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=second), base_url="http://test") as reopened:
            assert (await web_login(reopened)).status_code == 303
            assert (await reopened.get("/api/zone")).json()["points"] == POLYGON


@pytest.mark.parametrize("points", [
    [[0, 0], [1, 1]], [[0, 0], [1, 1], [0, 1], [1, 0]], [[0, 0], [1.2, 0], [0, 1]],
])
async def test_zone_rejects_invalid_and_intersecting_polygons(signed_web, points):
    _, client, headers = signed_web
    original = (await client.get("/api/zone")).json()["points"]
    assert (await client.put("/api/zone", json={"points": points}, headers=headers)).status_code == 422
    assert (await client.get("/api/zone")).json()["points"] == original


@pytest.mark.parametrize("change", ["zone", "settings"])
async def test_runtime_config_change_discards_inflight_streak_and_applies_at_frame_boundary(
    backend, backend_device, clock, change, monkeypatch,
):
    settings, _, repo = backend
    old = AISettings(capture_fps=1000)
    entered, release = Event(), Event()

    class Detector:
        hits = 0

        def detect(self, frame):
            self.hits += 1
            clock.advance(0.1)
            if self.hits == 3:
                entered.set()
                if not release.wait(3):
                    raise RuntimeError("Test gate did not release")
            return (PERSON,)

    detector = Detector()
    sender = FakeTelegram()
    service = EventService(repo, SnapshotStore(settings.storage_dir), backend_device, sender)
    engine = AIEngine(backend_device, detector, Zone(), old)
    runtime = AIRuntime(engine, settings, old, device=backend_device, events=service, clock=clock)
    frames = []
    send_control = backend_device.send_control

    async def record(*args, **kwargs):
        frames.append(detector.hits)
        return await send_control(*args, **kwargs)

    monkeypatch.setattr(backend_device, "send_control", record)
    runtime.start(max_frames=6)
    try:
        assert await asyncio.to_thread(entered.wait, 2)
        assert not repo.list_events()
        from dataclasses import replace

        runtime.configure(
            replace(old, confidence=0.80) if change == "settings" else old,
            Zone(POLYGON) if change == "zone" else Zone(), settings, reset=True,
        )
    finally:
        release.set()
    await runtime.wait()
    assert frames == [6]
    assert repo.list_events()[0].notification_status == NotificationStatus.SENT


async def test_zone_write_retires_pending_event_before_it_can_trigger(
    backend, backend_device, signed_web, monkeypatch,
):
    settings, _, repo = backend
    app, client, headers = signed_web
    entered, release = Event(), Event()
    sender = FakeTelegram()
    service = EventService(repo, SnapshotStore(settings.storage_dir), backend_device, sender)
    store = service._store_photo

    def paused_store(*args):
        entered.set()
        if not release.wait(4):
            raise RuntimeError("Photo gate did not release")
        return store(*args)

    class Detector:
        def detect(self, frame):
            return (PERSON,)

    ai = AISettings(capture_fps=50)
    engine = AIEngine(backend_device, Detector(), Zone(), ai)
    runtime = AIRuntime(engine, settings, ai, device=backend_device, events=service)
    monkeypatch.setattr(service, "_store_photo", paused_store)
    app.state.ai_runtime = runtime
    runtime.start()
    try:
        assert await asyncio.to_thread(entered.wait, 3)
        changed = await client.put("/api/zone", headers=headers, json={"points": [[0, 0], [0.15, 0], [0, 0.15]]})
        assert changed.status_code == 200
        release.set()
        async with asyncio.timeout(3):
            while repo.list_events()[0].notification_status == NotificationStatus.PENDING:
                await asyncio.sleep(.01)
        assert not backend_device.commands and sender.count == 0
        assert repo.list_events()[0].alarm_status.value == "SKIPPED"
    finally:
        release.set()
        await runtime.stop()
        app.state.ai_runtime = None
