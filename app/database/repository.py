from dataclasses import asdict, replace
from datetime import UTC, datetime
from json import dumps
from uuid import UUID

from pydantic import TypeAdapter
from sqlalchemy import delete, or_, select
from sqlalchemy.dialects.sqlite import insert

from app.config import AISettings, BackendSettings
from app.database.models import AlarmStatus, Event, EventReceipt, NotificationStatus, Setting, SystemLog
from app.database.session import Database
from app.detection.contracts import ViolationEvent
from app.detection.zone import Zone

MAX_LOGS = 500
MAX_PAGE_SIZE = 200
AI_SETTINGS_ADAPTER = TypeAdapter(AISettings)


class Repository:
    def __init__(self, database: Database) -> None:
        self._sessions = database.sessions

    def reserve(self, change: ViolationEvent, mode: str) -> bool:
        with self._sessions.begin() as session:
            receipt = session.execute(
                insert(EventReceipt).values(
                    id=change.event_id, recorded_at=change.timestamp,
                ).on_conflict_do_nothing()
            )
            if receipt.rowcount == 0:
                return False
            event = session.execute(
                insert(Event).values(
                    id=change.event_id, created_at=change.timestamp, type=change.event_type, mode=mode,
                    person_count=change.person_count, confidence=change.confidence,
                    notification_status=NotificationStatus.PENDING, alarm_status=AlarmStatus.PENDING,
                ).on_conflict_do_nothing()
            )
            return event.rowcount == 1

    def get(self, event_id: UUID) -> Event | None:
        with self._sessions() as session:
            return session.get(Event, event_id)

    def list_events(
        self, *, limit: int = 50, offset: int = 0, event_type: str | None = None,
        start: datetime | None = None, end: datetime | None = None,
    ) -> list[Event]:
        if not 1 <= limit <= MAX_PAGE_SIZE or offset < 0:
            raise ValueError("Invalid event pagination")
        if any(date is not None and date.utcoffset() is None for date in (start, end)):
            raise ValueError("Date filters must be timezone-aware")
        if start is not None and end is not None and start >= end:
            raise ValueError("Date range must be increasing")
        query = select(Event)
        if event_type is not None:
            query = query.where(Event.type == event_type)
        if start is not None:
            query = query.where(Event.created_at >= start)
        if end is not None:
            query = query.where(Event.created_at < end)
        with self._sessions() as session:
            return list(session.scalars(
                query.order_by(Event.created_at.desc(), Event.id.desc()).limit(limit).offset(offset)
            ))

    def update(
        self, event_id: UUID, *, image_path: str | None = None,
        alarm: AlarmStatus | None = None, notification: NotificationStatus | None = None,
    ) -> None:
        with self._sessions.begin() as session:
            event = session.get(Event, event_id)
            if event is None:
                raise LookupError("Event does not exist")
            if image_path is not None:
                event.image_path = image_path
            if alarm is not None:
                event.alarm_status = alarm
            if notification is not None:
                event.notification_status = notification

    def recover_pending(self) -> list[tuple[UUID, str | None]]:
        with self._sessions.begin() as session:
            events = list(session.scalars(select(Event).where(or_(
                Event.alarm_status == AlarmStatus.PENDING,
                Event.notification_status == NotificationStatus.PENDING,
            ))))
            for event in events:
                if event.alarm_status == AlarmStatus.PENDING:
                    event.alarm_status = AlarmStatus.UNKNOWN
                if event.notification_status == NotificationStatus.PENDING:
                    event.notification_status = NotificationStatus.UNKNOWN
            return [(event.id, event.image_path) for event in events]

    def save_ai(self, settings: AISettings, zone: Zone, *, backend: BackendSettings | None = None) -> None:
        value = {"config": asdict(settings), "zone": zone.points}
        AI_SETTINGS_ADAPTER.validate_json(dumps(value["config"]), strict=True)
        Zone(value["zone"])
        with self._sessions.begin() as session:
            previous = session.get(Setting, "ai")
            if backend is not None:
                value["retention"] = {"retention_days": backend.retention_days, "max_events": backend.max_events}
            elif previous is not None and "retention" in previous.value:
                value["retention"] = previous.value["retention"]
            session.merge(Setting(key="ai", value=value))

    def load_ai(self, defaults: AISettings) -> tuple[AISettings, Zone]:
        with self._sessions() as session:
            setting = session.get(Setting, "ai")
            if setting is None:
                return defaults, Zone()
            settings = AI_SETTINGS_ADAPTER.validate_json(dumps(setting.value["config"]), strict=True)
            return settings, Zone(setting.value["zone"])

    def load_retention(self, defaults: BackendSettings) -> BackendSettings:
        with self._sessions() as session:
            setting = session.get(Setting, "ai")
            if setting is None:
                return defaults
            retention = setting.value.get("retention", {})
            return replace(
                defaults, retention_days=retention.get("retention_days", defaults.retention_days),
                max_events=retention.get("max_events", defaults.max_events),
            )

    def log(self, level: str, message: str) -> None:
        with self._sessions.begin() as session:
            session.add(SystemLog(created_at=datetime.now(UTC), level=level, message=message[:300]))
            session.flush()
            overflow = select(SystemLog.id).order_by(SystemLog.id.desc()).offset(MAX_LOGS)
            session.execute(delete(SystemLog).where(SystemLog.id.in_(overflow)))

    def prune(self, *, cutoff: datetime, max_events: int) -> list[tuple[UUID, str | None]]:
        if max_events < 1:
            raise ValueError("Event limit must be positive")
        with self._sessions.begin() as session:
            overflow = select(Event.id).order_by(Event.created_at.desc(), Event.id.desc()).offset(max_events)
            deleted = session.execute(delete(Event).where(
                Event.alarm_status != AlarmStatus.PENDING,
                Event.notification_status != NotificationStatus.PENDING,
                or_(Event.created_at < cutoff, Event.id.in_(overflow)),
            ).returning(Event.id, Event.image_path))
            return [(event_id, image_path) for event_id, image_path in deleted]

    def prune_receipts(self, *, cutoff: datetime, max_receipts: int) -> int:
        if max_receipts < 1:
            raise ValueError("Receipt limit must be positive")
        outside_archive = ~select(Event.id).where(Event.id == EventReceipt.id).correlate(EventReceipt).exists()
        overflow = select(EventReceipt.id).where(outside_archive).order_by(
            EventReceipt.recorded_at.desc(), EventReceipt.id.desc(),
        ).offset(max_receipts)
        with self._sessions.begin() as session:
            result = session.execute(delete(EventReceipt).where(
                outside_archive,
                or_(EventReceipt.recorded_at < cutoff, EventReceipt.id.in_(overflow)),
            ))
            return result.rowcount
