from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict

from app.api.auth import require_csrf, require_session
from app.camera.esp32 import DeviceError, DeviceHTTPError, DeviceOffline, DeviceProtocolError, DeviceTimeout
from app.camera.source import InvalidJPEG

router = APIRouter(prefix="/api/device", dependencies=[Depends(require_session)])


class Control(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["ARM", "DISARM", "SILENCE"]


def device_failure(error: Exception, *, control: bool = False) -> HTTPException:
    if isinstance(error, DeviceTimeout):
        message = "Cihaz zaman aşımına uğradı."
        if control:
            message += " Komut uygulanmış olabilir. Cihaz durumu yeniden sorgulanıyor."
        return HTTPException(504, message)
    if isinstance(error, DeviceOffline):
        return HTTPException(503, "ESP32 çevrimdışı.")
    if isinstance(error, InvalidJPEG):
        return HTTPException(502, "Kameradan geçersiz JPEG geldi.")
    if isinstance(error, DeviceHTTPError) and error.status_code == 503:
        return HTTPException(503, "Kamera kullanılamıyor.")
    if control and not isinstance(error, DeviceHTTPError):
        return HTTPException(502, "Cihazın onayı doğrulanamadı. Komut uygulanmış olabilir.")
    return HTTPException(502, "Cihaz isteği doğrulanamadı.")


def signals(request: Request):
    runtime = request.app.state.ai_runtime
    return {
        "ai_status": runtime.panel_status() if runtime else request.app.state.ai_state,
        "telegram": request.app.state.telegram_state,
    }


@router.get("/status")
async def status(request: Request):
    try:
        response = await request.app.state.panel.device.get_status()
    except DeviceError as exc:
        error = device_failure(exc)
        raise HTTPException(error.status_code, {
            "message": error.detail, "online": False, "device": None, **signals(request),
        }) from exc
    if request.app.state.webcam_demo:
        runtime = request.app.state.ai_runtime
        response = response.model_copy(update={"camera_ok": runtime is not None and runtime.webcam_snapshot() is not None})
    return {"online": True, "device": response, **signals(request)}


@router.get("/snapshot")
async def snapshot(request: Request):
    if request.app.state.webcam_demo:
        runtime = request.app.state.ai_runtime
        image = runtime.webcam_snapshot() if runtime is not None else None
        if image is None:
            if request.app.state.webcam_open_failed:
                raise HTTPException(503, "Webcam açılamadı. Windows kamera izinlerini ve kamerayı kullanan uygulamaları kontrol edin.")
            raise HTTPException(503, "Güncel webcam görüntüsü yok. AI ve kamera durumunu kontrol edin.")
        return Response(image, media_type="image/jpeg", headers={"Cache-Control": "no-store"})
    try:
        image = await request.app.state.panel.device.get_snapshot()
    except (DeviceError, InvalidJPEG) as exc:
        raise device_failure(exc) from exc
    return Response(image, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.post("/control", dependencies=[Depends(require_csrf)])
async def control(request: Request, command: Control):
    try:
        outcome = await request.app.state.panel.device.send_control(command.action)
        if (
            (command.action == "ARM" and not outcome.armed)
            or (command.action == "DISARM" and (outcome.armed or outcome.alarm_active))
            or (command.action == "SILENCE" and outcome.alarm_active)
        ):
            raise DeviceProtocolError("Unexpected control state")
    except DeviceError as exc:
        raise device_failure(exc, control=True) from exc
    return outcome
