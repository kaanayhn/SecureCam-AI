from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone

import pytest
from sqlalchemy import inspect, select

from app.config import AISettings, BackendSettings
from app.database.models import AlarmStatus, NotificationStatus, Setting, SystemLog
from app.database.repository import Repository
from app.database.session import Database
from app.detection.zone import Zone


def test_sqlite_tables_and_indexes(backend):
    _, database, _ = backend
    schema = inspect(database.engine)
    assert set(schema.get_table_names()) == {"events", "settings", "system_logs", "event_receipts"}
    assert {index["name"] for index in schema.get_indexes("events")} == {
        "ix_events_created_at", "ix_events_type_created_at",
    }


def test_event_utc_and_unique_id_survive_reopening(backend, new_violation):
    settings, database, repo = backend
    instant = datetime(2026, 12, 6, 18, 10, tzinfo=timezone(timedelta(hours=3)))
    event = new_violation(instant)
    assert repo.reserve(event, "AI_ACTIVE")
    repo.update(event.event_id, alarm=AlarmStatus.APPLIED, notification=NotificationStatus.SENT)
    database.close()
    reopened = Database(settings.database_url)
    try:
        archive = Repository(reopened)
        stored = archive.get(event.event_id)
        assert stored.id == event.event_id and stored.created_at.tzinfo == UTC
        assert stored.created_at.hour == 15 and stored.created_at == instant
        assert not archive.reserve(event, "AI_ACTIVE")
        assert stored.alarm_status == AlarmStatus.APPLIED
        assert stored.notification_status == NotificationStatus.SENT
    finally:
        reopened.close()


def test_filtered_events_and_pagination(backend, new_violation):
    _, _, repo = backend
    start = datetime(2026, 12, 1, tzinfo=UTC)
    events = [new_violation(start + timedelta(days=day)) for day in range(4)]
    for item in events:
        assert repo.reserve(item, "AI_ACTIVE")
    assert repo.reserve(replace(new_violation(start + timedelta(days=1)), event_type="other"), "AI_ACTIVE")
    results = repo.list_events(
        event_type="zone_violation", start=start, end=start + timedelta(days=3), limit=1, offset=1
    )
    assert [item.id for item in results] == [events[1].event_id]
    with pytest.raises(ValueError, match="pagination"):
        repo.list_events(limit=201)
    with pytest.raises(ValueError, match="timezone-aware"):
        repo.list_events(start=start.replace(tzinfo=None))


def test_ai_settings_and_zone_are_validated_on_read_and_write(backend):
    _, database, repo = backend
    ai = AISettings(device="cpu", confidence=0.73)
    zone = Zone(((0, 0), (1, 0), (1, 1)))
    repo.save_ai(ai, zone)
    stored, stored_zone = repo.load_ai(AISettings())
    assert stored == ai and stored_zone.points == zone.points
    with pytest.raises(ValueError):
        repo.save_ai(replace(ai, confidence=1.01), zone)
    with database.sessions.begin() as session:
        row = session.get(Setting, "ai")
        row.value = {**row.value, "zone": [[0, 0], [0, 0], [0, 0]]}
    with pytest.raises(ValueError):
        repo.load_ai(ai)


def test_logs_are_capped_and_separate_from_events(backend, monkeypatch):
    _, database, repo = backend
    monkeypatch.setattr("app.database.repository.MAX_LOGS", 3)
    for index in range(5):
        repo.log("INFO", f"Diagnostic {index}")
    with database.sessions() as session:
        logs = list(session.scalars(select(SystemLog).order_by(SystemLog.id)))
    assert [item.message for item in logs] == ["Diagnostic 2", "Diagnostic 3", "Diagnostic 4"]
    assert repo.list_events() == []


@pytest.mark.parametrize("settings", [
    {"camera_source": "random"}, {"frame_max_age": float("nan")}, {"max_events": 0},
    {"heartbeat_interval": 16}, {"retention_days": 0},
])
def test_invalid_backend_settings_are_rejected(settings):
    with pytest.raises(ValueError):
        BackendSettings(**settings)
