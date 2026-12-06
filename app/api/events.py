import asyncio
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from app.api.auth import require_session
from app.camera.source import jpeg_size

ISTANBUL = ZoneInfo("Europe/Istanbul")
router = APIRouter(prefix="/api/events", dependencies=[Depends(require_session)])


@router.get("")
async def list_events(
    request: Request,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
    type: Annotated[str | None, Query(min_length=1, max_length=40)] = None,
    start: date | None = None,
    end: date | None = None,
):
    if (start and end and start > end) or start == date.min or end == date.max:
        raise HTTPException(422, "Geçerli bir tarih aralığı seçin.")
    start_utc = datetime.combine(start, time.min, ISTANBUL).astimezone(UTC) if start else None
    end_utc = datetime.combine(end + timedelta(days=1), time.min, ISTANBUL).astimezone(UTC) if end else None
    panel = request.app.state.panel
    records = await asyncio.to_thread(
        panel.repository.list_events, limit=limit + 1, offset=offset,
        event_type=type, start=start_utc, end=end_utc,
    )
    return {"items": [{
        "id": item.id, "created_at": item.created_at.astimezone(ISTANBUL).isoformat(),
        "type": item.type, "mode": item.mode, "person_count": item.person_count,
        "confidence": item.confidence, "alarm_status": item.alarm_status,
        "notification_status": item.notification_status, "has_image": item.image_path is not None,
    } for item in records[:limit]], "has_more": len(records) > limit, "limit": limit, "offset": offset}


@router.get("/{event_id}/image")
def image(request: Request, event_id: UUID):
    panel = request.app.state.panel
    event = panel.repository.get(event_id)
    if event is None or event.image_path is None:
        raise HTTPException(404, "Olay fotoğrafı bulunamadı.")
    try:
        image = panel.photos.read(event_id, event.image_path)
        jpeg_size(image)
    except (OSError, RuntimeError, ValueError) as exc:
        raise HTTPException(404, "Olay fotoğrafı bulunamadı.") from exc
    return Response(image, media_type="image/jpeg", headers={"Cache-Control": "no-store"})
