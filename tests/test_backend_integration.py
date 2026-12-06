import asyncio
from threading import Event as ThreadEvent
from time import monotonic
from uuid import uuid4

import httpx
import pytest

from app.camera.esp32 import DeviceArmSessionMismatch, Esp32Client
from app.camera.source import jpeg_size
from app.config import AISettings, DeviceSettings
from app.database.models import AlarmStatus, NotificationStatus
from app.database.repository import Repository
from app.database.session import Database
from app.detection.contracts import Detection, ViolationEvent
from app.security.runtime import open_runtime
from app.security.storage import SnapshotStore
from app.telegram.sender import FakeTelegram
from scripts.backend_demo import running_simulator


@pytest.mark.anyio
async def test_live_backend_event_alarm_fallback_recovery_and_restart(backend, device_key):
    settings, database, _ = backend
    database.close()
    device_settings = DeviceSettings(api_key=device_key)
    ai = AISettings()
    sender = FakeTelegram()
    enabled, third_started, release_third = ThreadEvent(), ThreadEvent(), ThreadEvent()

    class GatedDetector:
        hits = 0

        def detect(self, frame):
            if not enabled.is_set() or self.hits >= 3:
                return ()
            self.hits += 1
            if self.hits == 3:
                third_started.set()
                if not release_third.wait(5):
                    raise RuntimeError("Third frame was not released")
            return (Detection("person", 0.94, 250, 140, 390, 350),)

    detector = GatedDetector()
    async with (
        running_simulator(device_key),
        Esp32Client(device_settings) as control,
        httpx.AsyncClient(
            base_url=device_settings.base_url, headers={"X-Device-Key": device_key}, trust_env=False,
        ) as simulator,
        open_runtime(settings, ai=ai, detector=detector, sender=sender, device_settings=device_settings) as (runtime, repo),
    ):
        assert (await control.get_status()).mode == "STANDALONE"
        armed = await control.send_control("ARM")
        assert armed.armed and armed.arm_session_id is not None
        runtime.start()
        try:
            async with asyncio.timeout(6):
                while (await control.get_status()).mode != "AI_ACTIVE":
                    await asyncio.sleep(0.05)
            enabled.set()
            assert await asyncio.to_thread(third_started.wait, 5)
            assert repo.list_events() == [] and sender.count == 0
        finally:
            release_third.set()

        async with asyncio.timeout(6):
            while not sender.count:
                await asyncio.sleep(0.025)
            while repo.list_events()[0].notification_status == NotificationStatus.PENDING:
                await asyncio.sleep(0.025)
        assert detector.hits == 3
        (event,) = repo.list_events()
        assert event.alarm_status == AlarmStatus.APPLIED and event.notification_status == NotificationStatus.SENT
        assert event.image_path == f"snapshots/{event.id}.jpg"
        assert jpeg_size(runtime.events.image(event.id)) == (640, 480)
        assert (await control.get_status()).alarm_active
        alarm_observed = monotonic()
        duplicate = ViolationEvent(event.id, event.created_at, event.type, event.person_count, event.confidence, True)
        await runtime.events.process(duplicate, runtime.events.image(event.id), arm_session_id=armed.arm_session_id)
        assert len(repo.list_events()) == 1 and sender.count == 1
        assert len(list((settings.storage_dir / "snapshots").glob("*.jpg"))) == 1
        print(f"LIVE_EVENT={event.id} JPEG={event.image_path} ALARM={event.alarm_status} FAKE_TELEGRAM={sender.count}")

        (await simulator.patch("/sim/state", json={"camera_fault": "unavailable"})).raise_for_status()
        async with asyncio.timeout(5):
            while runtime.health.last_frame_at is not None:
                await asyncio.sleep(0.025)
        last_heartbeat = runtime.health.last_heartbeat_at
        assert last_heartbeat is not None
        async with asyncio.timeout(8):
            while (await control.get_status()).alarm_active:
                await asyncio.sleep(0.05)
        alarm_stopped = monotonic() - alarm_observed
        assert 4.0 <= alarm_stopped <= 6.0
        async with asyncio.timeout(15):
            while (await control.get_status()).mode != "STANDALONE":
                await asyncio.sleep(0.05)
        fallback = monotonic() - last_heartbeat
        assert runtime.health.last_heartbeat_at == last_heartbeat
        assert 14.95 <= fallback <= 17.0
        assert (await control.get_status()).armed
        print(f"ALARM_AUTO_OFF={alarm_stopped:.3f}s FALLBACK={fallback:.3f}s")

        (await simulator.post("/sim/reset")).raise_for_status()
        async with asyncio.timeout(7):
            while (await control.get_status()).mode != "AI_ACTIVE":
                await asyncio.sleep(0.05)
        assert runtime.health.last_heartbeat_at > last_heartbeat
        assert runtime.health.fresh(monotonic(), settings.frame_max_age)
        print("RECOVERY=AI_ACTIVE after fresh inference")
        await runtime.stop()
        assert runtime.health.running is False

    reopened = Database(settings.database_url)
    try:
        stored = Repository(reopened).get(event.id)
        assert stored.id == event.id and stored.alarm_status == AlarmStatus.APPLIED
        assert stored.notification_status == NotificationStatus.SENT
        photo = SnapshotStore(settings.storage_dir).read(stored.id, stored.image_path)
        assert jpeg_size(photo) == (640, 480)
        print(f"REOPENED=PASS event={stored.id} JPEG={len(photo)}B")
    finally:
        reopened.close()


@pytest.mark.anyio
async def test_live_fast_disarm_rearm_rejects_previous_session(device_key):
    settings = DeviceSettings(api_key=device_key)
    async with (
        running_simulator(device_key), Esp32Client(settings) as pc, Esp32Client(settings) as remote,
    ):
        await remote.send_control("ARM")
        old_session = (await pc.get_status()).arm_session_id
        assert old_session is not None
        assert (await pc.send_heartbeat()).ok
        await remote.send_control("DISARM")
        await remote.send_control("ARM")
        status = await pc.get_status()
        assert status.armed and status.mode == "AI_ACTIVE"
        assert status.arm_session_id is not None and status.arm_session_id != old_session

        event_id = str(uuid4())
        with pytest.raises(DeviceArmSessionMismatch) as failure:
            await pc.send_control("TRIGGER_ALARM", event_id, arm_session_id=old_session)
        assert failure.value.status_code == 409
        assert not (await pc.get_status()).alarm_active
        allowed = await pc.send_control("TRIGGER_ALARM", event_id, arm_session_id=status.arm_session_id)
        assert allowed.alarm_active and allowed.arm_session_id == status.arm_session_id
        print(f"FAST_REARM old={old_session} new={status.arm_session_id} stale_http=409 current_alarm=APPLIED")
