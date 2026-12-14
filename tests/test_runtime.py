import asyncio
from dataclasses import replace
from threading import Event as ThreadEvent
from unittest.mock import AsyncMock

import pytest

from app.camera.esp32 import DeviceHTTPError, DeviceProtocolError, DeviceTimeout
from app.camera.source import FixtureCamera
from app.config import AISettings, DeviceSettings
from app.detection.contracts import Detection
from app.detection.engine import AIEngine
from app.detection.zone import Zone
from app.detection.yolo import ModelError
from app.security.event_service import EventService
from app.security.lease import runtime_lease
from app.security.runtime import AIRuntime, open_runtime
from app.security.storage import SnapshotStore
from app.telegram.sender import FakeTelegram

pytestmark = pytest.mark.anyio
FAST = AISettings(capture_fps=1000)
PERSON = Detection("person", 0.91, 220, 150, 390, 350)


class ConstantDetector:
    def __init__(self, detections=()):
        self.detections = detections

    def detect(self, frame):
        return self.detections


def runtime_for(device, detector, settings, clock, *, events=None, source=None):
    engine = AIEngine(source if source is not None else device, detector, Zone(), FAST)
    return AIRuntime(engine, settings, FAST, device=device, events=events, clock=clock)


async def test_no_heartbeat_during_first_inference_or_after_stop(backend, backend_device, clock):
    settings, _, _ = backend
    entered, release = ThreadEvent(), ThreadEvent()

    class WaitDetector:
        def detect(self, frame):
            entered.set()
            if not release.wait(3):
                raise RuntimeError("Test did not release the detector")
            return ()

    runtime = runtime_for(backend_device, WaitDetector(), settings, clock)
    runtime.start()
    try:
        assert await asyncio.to_thread(entered.wait, 2)
        assert not runtime.health.fresh(clock(), settings.frame_max_age)
        assert backend_device.heartbeats == 0
        with pytest.raises(RuntimeError, match="already running"):
            runtime.start()
        stop = asyncio.create_task(runtime.stop())
        await asyncio.sleep(0)
    finally:
        release.set()
        await runtime.stop()
    await stop
    assert backend_device.heartbeats == 0 and not runtime.health.running


async def test_healthy_empty_detection_sends_heartbeat(backend, backend_device, clock):
    settings, _, _ = backend
    runtime = runtime_for(backend_device, ConstantDetector(), settings, clock)
    runtime.start(max_frames=1)
    await runtime.wait()
    assert backend_device.heartbeats == 1 and runtime.health.last_heartbeat_ok is True


async def test_quiet_cycles_reuse_status_until_its_deadline_or_invalidation(backend, backend_device, clock, monkeypatch):
    settings, _, _ = backend
    backend_device.armed = False
    status = AsyncMock(wraps=backend_device.get_status)
    monkeypatch.setattr(backend_device, "get_status", status)
    runtime = runtime_for(backend_device, ConstantDetector(), settings, clock)
    runtime.health.running = True
    await runtime._cycle()
    clock.advance(0.5)
    await runtime._cycle()
    assert status.await_count == 1
    clock.advance(1.51)
    await runtime._cycle()
    assert status.await_count == 2
    runtime.invalidate_device_status()
    await runtime._cycle()
    assert status.await_count == 3


async def test_shared_device_frame_expires_and_is_dropped_on_disconnect(backend, backend_device, clock, test_jpeg):
    settings, _, _ = backend
    runtime = runtime_for(backend_device, ConstantDetector(), settings, clock)
    runtime.health.running = True
    await runtime._cycle()
    assert runtime.sharing_device_frame and runtime.device_snapshot() == (test_jpeg, 250)
    clock.advance(1.751)
    assert runtime.device_snapshot() is None
    await runtime._cycle()
    assert runtime.device_snapshot() is not None
    runtime.invalidate_device_status(offline=True)
    assert runtime.device_snapshot() is None


async def test_invalid_status_contract_does_not_take_over_device(backend, backend_device, clock, monkeypatch):
    settings, _, _ = backend
    monkeypatch.setattr(backend_device, "get_status", AsyncMock(side_effect=DeviceProtocolError("no arm_session_id")))
    runtime = runtime_for(backend_device, ConstantDetector(), settings, clock)
    runtime.start(max_frames=1)
    await runtime.wait()
    assert backend_device.heartbeats == 0


@pytest.mark.parametrize("problem", ["unavailable", "bad JPEG", "inference"])
async def test_bad_frame_stops_heartbeat_and_fresh_frame_recovers(
    backend, backend_device, test_jpeg, clock, monkeypatch, problem,
):
    settings, _, _ = backend
    settings = replace(settings, heartbeat_interval=0.5)

    async def capture():
        clock.advance(1)
        if clock() == 2:
            if problem == "unavailable":
                raise DeviceHTTPError(503)
            if problem == "bad JPEG":
                return b"bad frame"
        return test_jpeg

    class Detector:
        def detect(self, frame):
            if clock() == 2 and problem == "inference":
                raise RuntimeError("inference failed")
            return ()

    original = backend_device.send_heartbeat
    send_times = []

    async def heartbeat():
        send_times.append(clock())
        return await original()

    monkeypatch.setattr(backend_device, "get_snapshot", capture)
    monkeypatch.setattr(backend_device, "send_heartbeat", heartbeat)
    runtime = runtime_for(backend_device, Detector(), settings, clock)
    runtime.start(max_frames=3)
    await runtime.wait()
    assert send_times == [1, 3]


async def test_stale_successful_frame_cannot_send_heartbeat(backend, backend_device, clock):
    settings, _, _ = backend

    class SlowDetector:
        def detect(self, frame):
            clock.advance(settings.frame_max_age + 0.1)
            return ()

    runtime = runtime_for(backend_device, SlowDetector(), settings, clock)
    runtime.start(max_frames=1)
    await runtime.wait()
    assert backend_device.heartbeats == 0


async def test_heartbeat_failure_does_not_record_success(backend, backend_device, clock, monkeypatch):
    settings, _, _ = backend
    monkeypatch.setattr(backend_device, "send_heartbeat", AsyncMock(side_effect=DeviceTimeout("timeout")))
    runtime = runtime_for(backend_device, ConstantDetector(), settings, clock)
    runtime.start(max_frames=1)
    await runtime.wait()
    assert runtime.health.last_heartbeat_attempt_at == 0
    assert runtime.health.last_heartbeat_at is None and runtime.health.last_heartbeat_ok is False


@pytest.mark.parametrize("source_kind", ["fixture", "webcam", "other device"])
async def test_other_sources_cannot_signal_the_device(backend, backend_device, clock, source_kind):
    settings, _, _ = backend

    class OtherCamera(FixtureCamera):
        pass

    alternate = FixtureCamera() if source_kind == "fixture" else OtherCamera()
    runtime = runtime_for(backend_device, ConstantDetector(), settings, clock, source=alternate)
    runtime.start(max_frames=1)
    await runtime.wait()
    assert backend_device.heartbeats == 0


async def test_disarm_discards_streak_and_rearm_needs_three_new_frames(
    backend, backend_device, test_jpeg, clock, monkeypatch,
):
    settings, _, repo = backend
    service = EventService(repo, SnapshotStore(settings.storage_dir), backend_device, FakeTelegram())
    attempts = []

    async def capture():
        clock.advance(0.1)
        frame_number = round(clock() * 10)
        if frame_number == 3:
            backend_device.armed = False
        if frame_number == 4:
            backend_device.armed = True
        return test_jpeg

    original = backend_device.send_control

    async def send_control(*args, **kwargs):
        attempts.append(round(clock() * 10))
        return await original(*args, **kwargs)

    monkeypatch.setattr(backend_device, "get_snapshot", capture)
    monkeypatch.setattr(backend_device, "send_control", send_control)
    runtime = runtime_for(backend_device, ConstantDetector((PERSON,)), settings, clock, events=service)
    runtime.start(max_frames=7)
    await runtime.wait()
    assert attempts == [7]
    assert len(repo.list_events()) == 1 and service.sender.count == 1


@pytest.mark.parametrize(("switch", "first_alarm"), [("between_polls", 5), ("while_processing", 6)])
async def test_fast_rearm_discards_old_frames_and_requires_three_new_ones(
    backend, backend_device, test_jpeg, clock, monkeypatch, switch, first_alarm,
):
    settings, _, repo = backend
    sender = FakeTelegram()
    service = EventService(repo, SnapshotStore(settings.storage_dir), backend_device, sender)
    old = backend_device.arm_session_id
    attempts = []
    reads_at_two = 0
    get_status, trigger = backend_device.get_status, backend_device.send_control

    def rearm():
        backend_device.armed = False
        backend_device.armed = True

    async def capture():
        clock.advance(0.1)
        if switch == "while_processing" and round(clock() * 10) == 3:
            rearm()
        return test_jpeg

    async def read_status():
        nonlocal reads_at_two
        if switch == "between_polls" and round(clock() * 10) == 2:
            reads_at_two += 1
            if reads_at_two == 2:
                rearm()
        return await get_status()

    async def send_control(*args, **kwargs):
        attempts.append((round(clock() * 10), kwargs["arm_session_id"]))
        return await trigger(*args, **kwargs)

    monkeypatch.setattr(backend_device, "get_status", read_status)
    monkeypatch.setattr(backend_device, "get_snapshot", capture)
    monkeypatch.setattr(backend_device, "send_control", send_control)
    runtime = runtime_for(backend_device, ConstantDetector((PERSON,)), settings, clock, events=service)
    runtime.start(max_frames=first_alarm)
    await runtime.wait()
    assert backend_device.arm_session_id != old
    assert attempts == [(first_alarm, backend_device.arm_session_id)]
    assert len(repo.list_events()) == sender.count == 1


async def test_rearm_does_not_bypass_an_already_started_cooldown(
    backend, backend_device, test_jpeg, clock, monkeypatch,
):
    settings, _, repo = backend
    sender = FakeTelegram()
    service = EventService(repo, SnapshotStore(settings.storage_dir), backend_device, sender)

    async def capture():
        clock.advance(0.1)
        if round(clock() * 10) == 4:
            async with asyncio.timeout(3):
                while not sender.count:
                    await asyncio.sleep(0.01)
            backend_device.armed = False
            backend_device.armed = True
        return test_jpeg

    monkeypatch.setattr(backend_device, "get_snapshot", capture)
    runtime = runtime_for(backend_device, ConstantDetector((PERSON,)), settings, clock, events=service)
    runtime.start(max_frames=9)
    await runtime.wait()
    assert len(repo.list_events()) == len(backend_device.commands) == sender.count == 1


@pytest.mark.parametrize("problem", ["camera", "inference"])
async def test_unhealthy_runtime_cannot_make_event(backend, backend_device, clock, monkeypatch, problem):
    settings, _, repo = backend
    service = EventService(repo, SnapshotStore(settings.storage_dir), backend_device, FakeTelegram())

    class FailedDetector:
        def detect(self, frame):
            if problem == "inference":
                raise RuntimeError("inference failed")
            return (PERSON,)

    if problem == "camera":
        monkeypatch.setattr(backend_device, "get_snapshot", AsyncMock(side_effect=DeviceHTTPError(503)))
    runtime = runtime_for(backend_device, FailedDetector(), settings, clock, events=service)
    runtime.start(max_frames=4)
    await runtime.wait()
    assert not repo.list_events() and not backend_device.commands and backend_device.heartbeats == 0


async def test_storage_lease_prevents_second_runtime_and_releases(backend):
    settings, _, _ = backend
    path = settings.storage_dir / ".ai-runtime.lock"
    with runtime_lease(path):
        with pytest.raises(RuntimeError, match="Another SecureCam AI runtime"), runtime_lease(path):
            pytest.fail("Two holders acquired the same storage lease")
    with runtime_lease(path):
        pass


async def test_missing_model_never_starts_heartbeat_and_releases_lease(backend, monkeypatch):
    settings, _, _ = backend

    def failed_model(*_args):
        raise ModelError("missing weights")

    monkeypatch.setattr("app.security.runtime.YoloDetector", failed_model)
    target = DeviceSettings(api_key="fake-local-key")
    with pytest.raises(ModelError, match="missing weights"):
        async with open_runtime(settings, ai=FAST, detector=None, device_settings=target):
            pytest.fail("A backend without a model should not start")
    with runtime_lease(settings.storage_dir / ".ai-runtime.lock"):
        pass


async def test_webcam_context_releases_without_sending_device_traffic(backend, monkeypatch, test_jpeg):
    settings, _, _ = backend
    released = []

    class Webcam:
        def __init__(self, index):
            assert index == FAST.webcam_index

        def __enter__(self):
            return self

        def __exit__(self, *_):
            released.append(True)

        async def get_snapshot(self):
            return test_jpeg

    monkeypatch.setattr("app.security.runtime.WebcamCamera", Webcam)
    async with open_runtime(replace(settings, camera_source="webcam"), ai=FAST, detector=ConstantDetector()) as (runtime, _):
        runtime.start(max_frames=1)
        await runtime.wait()
        assert runtime.health.last_heartbeat_attempt_at is None
    assert released == [True]


async def test_slow_delivery_does_not_block_healthy_heartbeats(backend, backend_device, clock, monkeypatch):
    settings, _, repo = backend
    settings = replace(settings, heartbeat_interval=0.5)
    delay, sent = asyncio.Event(), asyncio.Event()
    service = EventService(repo, SnapshotStore(settings.storage_dir), backend_device, FakeTelegram())
    original_capture = backend_device.get_snapshot

    async def capture():
        await asyncio.sleep(0.005)
        clock.advance(0.2)
        return await original_capture()

    async def photo(*args):
        sent.set()
        await delay.wait()
        from app.database.models import NotificationStatus

        return NotificationStatus.SENT

    monkeypatch.setattr(backend_device, "get_snapshot", capture)
    monkeypatch.setattr(service.sender, "send_photo", photo)
    runtime = runtime_for(backend_device, ConstantDetector((PERSON,)), settings, clock, events=service)
    runtime.start()
    try:
        async with asyncio.timeout(3):
            await sent.wait()
            before = backend_device.heartbeats
            while backend_device.heartbeats == before:
                await asyncio.sleep(0.01)
        assert len(repo.list_events()) == 1
    finally:
        delay.set()
        await runtime.stop()
