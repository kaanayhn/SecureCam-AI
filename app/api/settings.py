from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING, Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from app.api.auth import require_csrf, require_session

if TYPE_CHECKING:
    from app.config import AISettings, BackendSettings
    from app.detection.zone import Zone

router = APIRouter(prefix="/api", dependencies=[Depends(require_session)])


class EditableSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    confidence: Annotated[float, Field(ge=0.10, le=0.95)]
    required_frames: Annotated[int, Field(ge=1, le=10)]
    cooldown_seconds: Annotated[float, Field(ge=5, le=300)]
    capture_fps: Annotated[float, Field(ge=1, le=5)]
    retention_days: Annotated[int, Field(ge=1, le=30)]
    max_events: Annotated[int, Field(ge=20, le=1000)]


class ZoneInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    points: Annotated[
        list[tuple[Annotated[float, Field(strict=True)], Annotated[float, Field(strict=True)]]],
        Field(min_length=3, max_length=64),
    ]


class Panel:
    def __init__(self, repository, photos, device, ai: AISettings, zone: Zone, backend: BackendSettings):
        self.repository, self.photos, self.device = repository, photos, device
        self.ai, self.zone, self.backend = ai, zone, backend
        self.lock = asyncio.Lock()

    async def save(self, app, ai: AISettings, zone: Zone, backend: BackendSettings) -> None:
        reset = ai != self.ai or zone.points != self.zone.points
        runtime = app.state.ai_runtime
        if reset and runtime is not None:
            runtime.suspend_configuration()
        writer = asyncio.create_task(asyncio.to_thread(self.repository.save_ai, ai, zone, backend=backend))
        cancelled = False
        try:
            try:
                await asyncio.shield(writer)
            except asyncio.CancelledError:
                await writer
                cancelled = True
            self.ai, self.zone, self.backend = ai, zone, backend
        finally:
            if runtime is not None:
                runtime.configure(self.ai, self.zone, self.backend, reset=reset)
        if cancelled:
            raise asyncio.CancelledError


def settings_data(request: Request):
    panel = request.app.state.panel
    return {
        "confidence": panel.ai.confidence, "required_frames": panel.ai.required_frames,
        "cooldown_seconds": panel.ai.cooldown_seconds, "capture_fps": panel.ai.capture_fps,
        "retention_days": panel.backend.retention_days, "max_events": panel.backend.max_events,
        "ai_device": panel.ai.device, "camera_source": panel.backend.camera_source,
        "ai_enabled": request.app.state.ai_enabled,
    }


@router.get("/settings")
async def get_settings(request: Request):
    return settings_data(request)


@router.put("/settings", dependencies=[Depends(require_csrf)])
async def set_settings(request: Request, changes: EditableSettings):
    panel = request.app.state.panel
    async with panel.lock:
        ai = replace(
            panel.ai, confidence=changes.confidence, required_frames=changes.required_frames,
            cooldown_seconds=changes.cooldown_seconds, capture_fps=changes.capture_fps,
        )
        backend = replace(panel.backend, retention_days=changes.retention_days, max_events=changes.max_events)
        await panel.save(request.app, ai, panel.zone, backend)
        return settings_data(request)


def zone_data(zone):
    from app.detection.zone import DEFAULT_ZONE

    return {"points": zone.points, "default_points": DEFAULT_ZONE}


@router.get("/zone")
async def get_zone(request: Request):
    return zone_data(request.app.state.panel.zone)


@router.put("/zone", dependencies=[Depends(require_csrf)])
async def set_zone(request: Request, payload: ZoneInput):
    from app.detection.zone import Zone

    try:
        zone = Zone(payload.points)
    except ValueError as exc:
        raise HTTPException(422, "En az üç farklı noktayla kesişmeyen ve alanı olan bir bölge çizin.") from exc
    panel = request.app.state.panel
    async with panel.lock:
        await panel.save(request.app, panel.ai, zone, panel.backend)
    return zone_data(zone)
