import asyncio
from unittest.mock import AsyncMock

import httpx

import pytest
from sqlalchemy.exc import OperationalError

from app.camera.esp32 import DeviceArmSessionMismatch, DeviceHTTPError, DeviceTimeout
from app.config import TelegramSettings
from app.database.models import AlarmStatus, NotificationStatus
from app.database.repository import Repository
from app.database.session import Database
from app.security.event_service import ArchiveError, EventService
from app.security.storage import SnapshotStore
from app.telegram.sender import FakeTelegram, TelegramSender

pytestmark = pytest.mark.anyio


@pytest.fixture
async def service(backend, backend_device):
    settings, _, repo = backend
    return EventService(repo, SnapshotStore(settings.storage_dir), backend_device, FakeTelegram())


async def test_event_persists_photo_and_commands_once(service, new_violation, test_jpeg):
    event = new_violation()
    session = service.device.arm_session_id
    result = await service.process(event, test_jpeg, arm_session_id=session)
    assert result.id == event.event_id
    assert result.image_path == f"snapshots/{event.event_id}.jpg"
    assert service.image(event.event_id) == test_jpeg
    assert result.alarm_status == AlarmStatus.APPLIED
    assert result.notification_status == NotificationStatus.SENT
    assert service.device.commands == [("TRIGGER_ALARM", str(result.id), session)]
    assert service.sender.count == 1


async def test_concurrent_duplicates_only_reserve_and_deliver_once(service, new_violation, test_jpeg):
    event = new_violation()
    session = service.device.arm_session_id
    await asyncio.gather(*(service.process(event, test_jpeg, arm_session_id=session) for _ in range(8)))
    assert len(service.repository.list_events()) == 1
    assert len(list(service.photos.root.iterdir())) == 1
    assert service.device.commands == [("TRIGGER_ALARM", str(event.event_id), session)]
    assert service.sender.count == 1


async def test_duplicate_event_sends_exactly_one_telegram_request(service, new_violation, test_jpeg):
    calls = []

    def receive(request):
        calls.append(request.url.path.rsplit("/", 1)[-1])
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 42}})

    sender = TelegramSender(TelegramSettings("123:fixture-token", "44", "44"),
                            transport=httpx.MockTransport(receive))
    service.sender = sender
    try:
        event = new_violation()
        session = service.device.arm_session_id
        await asyncio.gather(*(service.process(event, test_jpeg, arm_session_id=session) for _ in range(4)))
        assert calls == ["sendPhoto"]
        assert service.repository.get(event.event_id).notification_status == NotificationStatus.SENT
    finally:
        await sender.aclose()


async def test_restart_retains_event_photo_and_duplicate_guard(backend, service, new_violation, test_jpeg):
    settings, db, _ = backend
    event = new_violation()
    session = service.device.arm_session_id
    await service.process(event, test_jpeg, arm_session_id=session)
    db.close()
    reopened = Database(settings.database_url)
    try:
        restarted = EventService(Repository(reopened), service.photos, service.device, FakeTelegram())
        assert (await restarted.process(event, test_jpeg, arm_session_id=session)).id == event.event_id
        assert restarted.image(event.event_id) == test_jpeg
        assert restarted.sender.count == 0
        assert len(restarted.device.commands) == 1
    finally:
        reopened.close()


async def test_crash_recovery_preserves_terminal_result_and_does_not_resend(service, new_violation, test_jpeg):
    event = new_violation()
    service.repository.reserve(event, "AI_ACTIVE")
    service.repository.update(event.event_id, alarm=AlarmStatus.APPLIED)
    # A crash between writing the JPEG and attaching it must not leave the final file behind.
    orphan = service.photos.save(event.event_id, test_jpeg)
    service.recover()
    result = await service.process(event, test_jpeg, arm_session_id=service.device.arm_session_id)
    assert result.alarm_status == AlarmStatus.APPLIED
    assert result.notification_status == NotificationStatus.UNKNOWN
    assert result.image_path is None
    assert not (service.photos.root.parent / orphan).exists()
    assert not service.device.commands and service.sender.count == 0


@pytest.mark.parametrize(("error", "expected"), [
    (DeviceHTTPError(503), AlarmStatus.FAILED), (DeviceTimeout("timed out"), AlarmStatus.UNKNOWN),
])
async def test_alarm_failure_does_not_remove_event(service, new_violation, test_jpeg, monkeypatch, error, expected):
    monkeypatch.setattr(service.device, "send_control", AsyncMock(side_effect=error))
    result = await service.process(new_violation(), test_jpeg, arm_session_id=service.device.arm_session_id)
    assert result.alarm_status == expected
    assert result.notification_status == NotificationStatus.SENT and result.image_path


@pytest.mark.parametrize("notification", [
    NotificationStatus.FAILED, NotificationStatus.UNKNOWN, NotificationStatus.SKIPPED,
])
async def test_notification_failure_or_skip_preserves_event(
    service, new_violation, test_jpeg, monkeypatch, notification,
):
    monkeypatch.setattr(service.sender, "enabled", notification != NotificationStatus.SKIPPED)
    mock = AsyncMock(return_value=notification)
    monkeypatch.setattr(service.sender, "send_photo", mock)
    result = await service.process(new_violation(), test_jpeg, arm_session_id=service.device.arm_session_id)
    assert result.notification_status == notification
    assert result.alarm_status == AlarmStatus.APPLIED and result.image_path
    assert mock.await_count == (0 if notification == NotificationStatus.SKIPPED else 1)


@pytest.mark.parametrize(("armed", "mode"), [(False, "AI_ACTIVE"), (True, "STANDALONE")])
async def test_disarmed_or_standalone_suppresses_archive_alarm_and_notification(
    service, new_violation, test_jpeg, armed, mode,
):
    session = service.device.arm_session_id
    service.device.armed, service.device.mode = armed, mode
    assert await service.process(new_violation(), test_jpeg, arm_session_id=session) is None
    assert not service.repository.list_events() and not service.device.commands and service.sender.count == 0


async def test_unverified_device_status_suppresses_side_effects(service, new_violation, test_jpeg, monkeypatch):
    monkeypatch.setattr(service.device, "get_status", AsyncMock(side_effect=DeviceTimeout("status timed out")))
    assert await service.process(new_violation(), test_jpeg, arm_session_id=service.device.arm_session_id) is None
    assert not service.repository.list_events() and not service.device.commands and service.sender.count == 0


async def test_disarm_during_alarm_skips_later_notification(service, new_violation, test_jpeg, monkeypatch):
    original = service.device.send_control

    async def arm_then_disarm(*args, **kwargs):
        result = await original(*args, **kwargs)
        service.device.armed = False
        return result

    monkeypatch.setattr(service.device, "send_control", arm_then_disarm)
    result = await service.process(new_violation(), test_jpeg, arm_session_id=service.device.arm_session_id)
    assert result.alarm_status == AlarmStatus.APPLIED
    assert result.notification_status == NotificationStatus.SKIPPED
    assert service.sender.count == 0


async def test_bad_photo_retains_event_without_image_path(service, new_violation):
    result = await service.process(new_violation(), b"invalid image", arm_session_id=service.device.arm_session_id)
    assert result.image_path is None
    assert result.alarm_status == AlarmStatus.APPLIED
    assert result.notification_status == NotificationStatus.FAILED and service.sender.count == 0


async def test_photo_write_failure_retains_event_without_false_path(service, new_violation, test_jpeg, monkeypatch):
    def disk_error(*args):
        raise OSError("disk full")

    monkeypatch.setattr(service.photos, "save", disk_error)
    result = await service.process(new_violation(), test_jpeg, arm_session_id=service.device.arm_session_id)
    assert result.image_path is None
    assert result.alarm_status == AlarmStatus.APPLIED
    assert result.notification_status == NotificationStatus.FAILED


async def test_database_reservation_failure_creates_no_file_or_delivery(service, new_violation, test_jpeg, monkeypatch):
    def fail(*args, **kwargs):
        raise OperationalError("insert", {}, RuntimeError("database locked"))

    monkeypatch.setattr(service.repository, "reserve", fail)
    with pytest.raises(ArchiveError, match="archive transaction failed"):
        await service.process(new_violation(), test_jpeg, arm_session_id=service.device.arm_session_id)
    assert not service.photos.root.exists() and not service.device.commands


async def test_failed_photo_path_commit_removes_file_and_keeps_row(service, new_violation, test_jpeg, monkeypatch):
    update = service.repository.update

    def fail_attach(event_id, **fields):
        if fields.get("image_path"):
            raise OperationalError("update", {}, RuntimeError("database locked"))
        update(event_id, **fields)

    monkeypatch.setattr(service.repository, "update", fail_attach)
    result = await service.process(new_violation(), test_jpeg, arm_session_id=service.device.arm_session_id)
    assert result.image_path is None and list(service.photos.root.iterdir()) == []
    assert result.alarm_status == AlarmStatus.APPLIED


async def test_pending_old_session_is_never_dispatched_after_rearm(service, new_violation, test_jpeg, monkeypatch):
    old = service.device.arm_session_id
    store_photo = service._store_photo

    def rearm_during_photo(*args):
        service.device.armed = False
        service.device.armed = True
        return store_photo(*args)

    monkeypatch.setattr(service, "_store_photo", rearm_during_photo)
    result = await service.process(new_violation(), test_jpeg, arm_session_id=old)
    assert service.device.arm_session_id != old
    assert result.image_path and result.alarm_status == AlarmStatus.SKIPPED
    assert result.notification_status == NotificationStatus.SKIPPED
    assert not service.device.commands and service.sender.count == 0


async def test_device_stale_session_rejection_records_failure_and_never_notifies(
    service, new_violation, test_jpeg, monkeypatch,
):
    old = service.device.arm_session_id
    rejected = AsyncMock(side_effect=DeviceArmSessionMismatch(409))
    monkeypatch.setattr(service.device, "send_control", rejected)
    event = new_violation()
    result = await service.process(event, test_jpeg, arm_session_id=old)
    rejected.assert_awaited_once_with("TRIGGER_ALARM", str(event.event_id), arm_session_id=old)
    assert result.alarm_status == AlarmStatus.FAILED
    assert result.notification_status == NotificationStatus.SKIPPED and service.sender.count == 0


async def test_alarm_ack_for_a_different_session_is_not_success(service, new_violation, test_jpeg, monkeypatch):
    old = service.device.arm_session_id

    async def rearmed_ack(*args, **kwargs):
        service.device.armed = False
        service.device.armed = True
        service.device.alarm = True
        return await service.device.get_status()

    monkeypatch.setattr(service.device, "send_control", rearmed_ack)
    result = await service.process(new_violation(), test_jpeg, arm_session_id=old)
    assert result.alarm_status == AlarmStatus.UNKNOWN
    assert result.notification_status == NotificationStatus.SKIPPED and service.sender.count == 0
