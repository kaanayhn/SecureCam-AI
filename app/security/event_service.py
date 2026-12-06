import asyncio
import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from threading import Lock
from typing import Protocol
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError

from app.camera.contracts import Action, DeviceStatus, HeartbeatAck
from app.camera.esp32 import DeviceArmSessionMismatch, DeviceError, DeviceHTTPError
from app.config import BackendSettings
from app.database.models import AlarmStatus, Event, NotificationStatus
from app.database.repository import Repository
from app.detection.contracts import ViolationEvent
from app.security.storage import SnapshotStore
from app.telegram.sender import PhotoSender

logger = logging.getLogger(__name__)


class Device(Protocol):
    async def get_snapshot(self) -> bytes: ...
    async def get_status(self) -> DeviceStatus: ...
    async def send_heartbeat(self) -> HeartbeatAck: ...
    async def send_control(
        self, action: Action, event_id: str | None = None, *, arm_session_id: UUID | None = None,
    ) -> DeviceStatus: ...


def permits_event(status: DeviceStatus) -> bool:
    return status.armed and status.mode == "AI_ACTIVE"


class ArchiveError(RuntimeError):
    pass


class EventService:
    def __init__(self, repository: Repository, photos: SnapshotStore, device: Device, sender: PhotoSender) -> None:
        self.repository = repository
        self.photos = photos
        self.device = device
        self.sender = sender
        self._cleanup_lock = Lock()

    def log(self, level: str, message: str) -> None:
        try:
            self.repository.log(level, message)
        except SQLAlchemyError:
            logger.warning("Could not store a system log")

    async def _permission(
        self, event_id: UUID, arm_session_id: UUID, active: Callable[[], bool],
    ) -> bool | None:
        if not active():
            return False
        try:
            status = await self.device.get_status()
        except DeviceError:
            await asyncio.to_thread(self.log, "WARNING", f"Event {event_id}: device state unavailable")
            return None
        return active() and permits_event(status) and status.arm_session_id == arm_session_id

    def _store_photo(self, event_id: UUID, jpeg: bytes) -> bool:
        try:
            path = self.photos.save(event_id, jpeg)
        except (OSError, ValueError):
            self.log("ERROR", f"Event {event_id}: snapshot write failed")
            return False
        try:
            self.repository.update(event_id, image_path=path)
        except (SQLAlchemyError, LookupError):
            self._discard_photo(event_id, path)
            self.log("ERROR", f"Event {event_id}: snapshot path could not be committed")
            return False
        return True

    def _discard_photo(self, event_id: UUID, path: str) -> None:
        try:
            self.photos.discard(event_id, path)
        except (OSError, ValueError):
            self.log("WARNING", f"Event {event_id}: snapshot could not be removed safely")

    async def _alarm(
        self, event_id: UUID, arm_session_id: UUID, active: Callable[[], bool],
    ) -> tuple[AlarmStatus, bool]:
        permission = await self._permission(event_id, arm_session_id, active)
        if permission is None:
            return AlarmStatus.UNKNOWN, True
        if not permission:
            return AlarmStatus.SKIPPED, False
        try:
            status = await self.device.send_control("TRIGGER_ALARM", str(event_id), arm_session_id=arm_session_id)
        except DeviceArmSessionMismatch:
            return AlarmStatus.FAILED, False
        except DeviceHTTPError:
            return AlarmStatus.FAILED, True
        except DeviceError:
            return AlarmStatus.UNKNOWN, True
        if status.arm_session_id != arm_session_id:
            return AlarmStatus.UNKNOWN, False
        return (AlarmStatus.APPLIED if permits_event(status) and status.alarm_active else AlarmStatus.FAILED), True

    async def process(
        self, event: ViolationEvent, jpeg: bytes, *, arm_session_id: UUID,
        active: Callable[[], bool] = lambda: True,
    ) -> Event | None:
        if (
            not isinstance(event.event_id, UUID) or not isinstance(arm_session_id, UUID)
            or event.event_type != "zone_violation"
            or not event.zone_violated or event.person_count < 1 or not 0 <= event.confidence <= 1
            or event.timestamp.utcoffset() != timedelta(0)
        ):
            raise ValueError("Invalid AI violation event")
        event_id = event.event_id
        if not await self._permission(event_id, arm_session_id, active):
            return None
        try:
            reserved = await asyncio.to_thread(self.repository.reserve, event, "AI_ACTIVE")
            if not reserved:
                return await asyncio.to_thread(self.repository.get, event_id)
            stored = await asyncio.to_thread(self._store_photo, event_id, jpeg)
            alarm, may_notify = await self._alarm(event_id, arm_session_id, active)
            await asyncio.to_thread(self.repository.update, event_id, alarm=alarm)
            if alarm in (AlarmStatus.FAILED, AlarmStatus.UNKNOWN):
                await asyncio.to_thread(self.log, "WARNING", f"Event {event_id}: alarm {alarm.value}")

            notification = NotificationStatus.SKIPPED
            if may_notify and self.sender.enabled and await self._permission(event_id, arm_session_id, active):
                notification = await self.sender.send_photo(event, jpeg) if stored else NotificationStatus.FAILED
            await asyncio.to_thread(self.repository.update, event_id, notification=notification)
            if notification in (NotificationStatus.FAILED, NotificationStatus.UNKNOWN):
                await asyncio.to_thread(self.log, "WARNING", f"Event {event_id}: notification {notification.value}")
            return await asyncio.to_thread(self.repository.get, event_id)
        except (SQLAlchemyError, LookupError) as exc:
            await asyncio.to_thread(self.log, "ERROR", f"Event {event_id}: archive transaction failed")
            raise ArchiveError("Event archive transaction failed") from exc

    def image(self, event_id: UUID) -> bytes | None:
        event = self.repository.get(event_id)
        return self.photos.read(event_id, event.image_path) if event and event.image_path else None

    def recover(self) -> None:
        for event_id, path in self.repository.recover_pending():
            if path is None:
                self._discard_photo(event_id, self.photos.relative_path(event_id))
            self.log("WARNING", f"Event {event_id}: pending delivery recovered as UNKNOWN")

    def cleanup(self, settings: BackendSettings, *, now: datetime | None = None) -> int:
        timestamp = now if now is not None else datetime.now(UTC)
        with self._cleanup_lock:
            removed = self.repository.prune(
                cutoff=timestamp - timedelta(days=settings.retention_days), max_events=settings.max_events,
            )
            # Keep the receipts until old snapshots have been removed, so a
            # replay cannot claim the same filename during cleanup.
            for event_id, path in removed:
                if path is not None:
                    self._discard_photo(event_id, path)
            self.repository.prune_receipts(
                cutoff=timestamp - timedelta(days=settings.receipt_retention_days), max_receipts=settings.max_receipts,
            )
            return len(removed)
