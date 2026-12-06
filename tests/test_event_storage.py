from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.camera.source import InvalidJPEG, jpeg_size
from app.database.models import AlarmStatus, NotificationStatus
from app.security.event_service import EventService
from app.security.storage import SnapshotStore
from app.telegram.sender import FakeTelegram

pytestmark = pytest.mark.anyio


async def test_snapshot_is_valid_and_relative(backend, test_jpeg):
    settings, _, _ = backend
    store = SnapshotStore(settings.storage_dir)
    event_id = uuid4()
    relative = store.save(event_id, test_jpeg)
    assert relative == f"snapshots/{event_id}.jpg"
    assert jpeg_size(store.read(event_id, relative)) == (640, 480)
    with pytest.raises(FileExistsError):
        store.save(event_id, test_jpeg)
    assert list(store.root.iterdir()) == [store.root / f"{event_id}.jpg"]


async def test_snapshot_rejects_invalid_uuid_path_and_non_jpeg(backend, test_jpeg):
    settings, _, _ = backend
    store = SnapshotStore(settings.storage_dir)
    with pytest.raises(ValueError, match="UUID"):
        store.save("../private", test_jpeg)
    with pytest.raises(InvalidJPEG):
        store.save(uuid4(), b"not a JPEG")
    with pytest.raises(ValueError):
        store.read(uuid4(), "../private.jpg")
    assert not store.root.exists()


async def test_cleanup_keeps_newest_and_active_and_never_follows_unsafe_path(
    backend, new_violation, test_jpeg, backend_device,
):
    settings, _, repo = backend
    store = SnapshotStore(settings.storage_dir)
    service = EventService(repo, store, backend_device, FakeTelegram())
    now = datetime(2026, 12, 6, tzinfo=UTC)
    old, pending, recent_a, recent_b, unsafe = [
        new_violation(now - timedelta(days=age)) for age in (10, 9, 3, 1, 8)
    ]
    outside = settings.storage_dir / "outside.jpg"
    outside.write_bytes(test_jpeg)
    for item in (old, pending, recent_a, recent_b, unsafe):
        repo.reserve(item, "AI_ACTIVE")
        path = "../outside.jpg" if item == unsafe else store.save(item.event_id, test_jpeg)
        repo.update(item.event_id, image_path=path)
        if item != pending:
            repo.update(item.event_id, alarm=AlarmStatus.APPLIED, notification=NotificationStatus.SENT)

    assert service.cleanup(replace(settings, max_events=1), now=now) == 3
    assert {row.id for row in repo.list_events()} == {recent_b.event_id, pending.event_id}
    assert not (store.root / f"{old.event_id}.jpg").exists()
    assert not (store.root / f"{recent_a.event_id}.jpg").exists()
    assert (store.root / f"{pending.event_id}.jpg").exists()
    assert outside.read_bytes() == test_jpeg
    assert not repo.reserve(old, "AI_ACTIVE")


async def test_cleanup_refuses_symlink_target(backend, new_violation, test_jpeg, backend_device):
    settings, _, repo = backend
    store = SnapshotStore(settings.storage_dir)
    service = EventService(repo, store, backend_device, FakeTelegram())
    now = datetime(2026, 12, 6, tzinfo=UTC)
    event = new_violation(now - timedelta(days=10))
    outside = settings.storage_dir / "outside.jpg"
    outside.write_bytes(test_jpeg)
    target = store.save(event.event_id, test_jpeg)
    entry = store.root / f"{event.event_id}.jpg"
    entry.unlink()
    try:
        entry.symlink_to(outside)
    except (NotImplementedError, OSError):
        pytest.skip("The OS did not allow creating a symbolic link; traversal is tested separately")
    repo.reserve(event, "AI_ACTIVE")
    repo.update(event.event_id, image_path=target, alarm=AlarmStatus.APPLIED, notification=NotificationStatus.SENT)
    assert service.cleanup(settings, now=now) == 1
    assert outside.read_bytes() == test_jpeg and entry.is_symlink()
