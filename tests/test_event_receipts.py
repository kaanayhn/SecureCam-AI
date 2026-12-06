import asyncio
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from sqlite3 import connect
from uuid import uuid4

import pytest
from sqlalchemy import inspect, select

from app.database.models import AlarmStatus, EventReceipt, NotificationStatus
from app.database.repository import Repository
from app.database.session import Database
from app.security.event_service import EventService
from app.security.storage import SnapshotStore
from app.telegram.sender import FakeTelegram

NOW = datetime(2026, 12, 6, tzinfo=UTC)
CUTOFF = NOW - timedelta(days=30)


def receipt_ids(database):
    with database.sessions() as session:
        return set(session.scalars(select(EventReceipt.id)))


def add_receipts(database, *events):
    with database.sessions.begin() as session:
        session.add_all(EventReceipt(id=event.event_id, recorded_at=event.timestamp) for event in events)


def test_expired_orphan_receipt_is_pruned_but_cutoff_day_is_retained(backend, new_violation):
    _, database, repo = backend
    old, boundary = (new_violation(NOW - timedelta(days=age)) for age in (31, 30))
    add_receipts(database, old, boundary)
    assert repo.prune_receipts(cutoff=CUTOFF, max_receipts=10_000) == 1
    assert receipt_ids(database) == {boundary.event_id}
    assert repo.reserve(old, "AI_ACTIVE")


def test_max_receipt_count_keeps_newest_orphans_and_protects_archive(backend, new_violation):
    _, database, repo = backend
    oldest, recent, newest = (new_violation(NOW - timedelta(days=age)) for age in (7, 3, 1))
    archived = new_violation(NOW - timedelta(days=45))
    assert repo.reserve(archived, "AI_ACTIVE")
    repo.update(archived.event_id, alarm=AlarmStatus.APPLIED, notification=NotificationStatus.SENT)
    add_receipts(database, oldest, recent, newest)
    assert repo.prune_receipts(cutoff=CUTOFF, max_receipts=2) == 1
    assert receipt_ids(database) == {recent.event_id, newest.event_id, archived.event_id}
    assert not repo.reserve(archived, "AI_ACTIVE")


@pytest.mark.anyio
async def test_cleanup_and_concurrent_duplicates_preserve_pending_receipt(
    backend, new_violation, backend_device,
):
    settings, database, repo = backend
    service = EventService(repo, SnapshotStore(settings.storage_dir), backend_device, FakeTelegram())
    orphan = new_violation(NOW - timedelta(days=40))
    pending = new_violation(NOW - timedelta(days=35))
    add_receipts(database, orphan)
    assert repo.reserve(pending, "AI_ACTIVE")

    removed, *replays = await asyncio.gather(
        asyncio.to_thread(service.cleanup, replace(settings, max_receipts=1), now=NOW),
        *(asyncio.to_thread(repo.reserve, pending, "AI_ACTIVE") for _ in range(8)),
    )
    assert removed == 0 and not any(replays)
    assert receipt_ids(database) == {pending.event_id}
    assert repo.get(pending.event_id).alarm_status == AlarmStatus.PENDING


@pytest.mark.anyio
async def test_cleanup_retains_recent_receipt_and_blocks_replay_after_restart(
    backend, new_violation, backend_device, test_jpeg,
):
    settings, database, repo = backend
    service = EventService(repo, SnapshotStore(settings.storage_dir), backend_device, FakeTelegram())
    event = new_violation(NOW - timedelta(days=8))
    session = backend_device.arm_session_id
    assert (await service.process(event, test_jpeg, arm_session_id=session)).image_path
    assert service.cleanup(settings, now=NOW) == 1
    assert repo.get(event.event_id) is None
    assert receipt_ids(database) == {event.event_id}
    assert list(service.photos.root.iterdir()) == []

    database.close()
    reopened = Database(settings.database_url)
    try:
        restarted = EventService(Repository(reopened), service.photos, backend_device, FakeTelegram())
        assert await restarted.process(event, test_jpeg, arm_session_id=session) is None
        assert len(backend_device.commands) == 1 and restarted.sender.count == 0
    finally:
        reopened.close()


def test_legacy_receipt_upgrade_backfills_existing_events_and_keeps_other_ids(backend, new_violation, tmp_path):
    settings, database, repo = backend
    archived = new_violation(NOW - timedelta(days=10))
    old_orphan = uuid4()
    assert repo.reserve(archived, "AI_ACTIVE")
    database.close()
    with closing(connect(tmp_path / "test.db")) as connection, connection:
        connection.execute("DROP TABLE event_receipts")
        connection.execute("CREATE TABLE event_receipts (id CHAR(32) NOT NULL PRIMARY KEY)")
        connection.executemany(
            "INSERT INTO event_receipts VALUES (?)", [(archived.event_id.hex,), (old_orphan.hex,)]
        )

    before = datetime.now(UTC)
    upgraded = Database(settings.database_url)
    try:
        with upgraded.sessions() as session:
            archive_time = session.get(EventReceipt, archived.event_id).recorded_at
            orphan_time = session.get(EventReceipt, old_orphan).recorded_at
        assert archive_time == archived.timestamp
        assert before <= orphan_time <= datetime.now(UTC)
        assert Repository(upgraded).get(archived.event_id) is not None
        assert "ix_event_receipts_recorded_at" in {
            index["name"] for index in inspect(upgraded.engine).get_indexes("event_receipts")
        }
    finally:
        upgraded.close()

    reopened = Database(settings.database_url)
    try:
        with reopened.sessions() as session:
            assert session.get(EventReceipt, old_orphan).recorded_at == orphan_time
    finally:
        reopened.close()
