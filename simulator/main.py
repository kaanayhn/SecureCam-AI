import asyncio
from collections.abc import Callable
from contextlib import asynccontextmanager, suppress
from hmac import compare_digest
from time import monotonic
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from app.camera.contracts import ControlRequest, DeviceHealth, DeviceStatus, HeartbeatAck
from app.camera.source import CameraSource, FixtureCamera
from simulator.config import SimulatorSettings
from simulator.state import AlarmUnavailable, ArmSessionMismatch, CameraFault, DeviceState


class SimulatorPatch(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    pir_state: bool | None = None
    camera_fault: CameraFault | None = None
    delay_seconds: Annotated[float, Field(ge=0, le=30)] | None = None


def create_app(
    settings: SimulatorSettings | None = None, *, clock: Callable[[], float] = monotonic,
    camera: CameraSource | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        config = settings if settings is not None else SimulatorSettings.from_env()
        state = DeviceState(config, clock)
        application.state.key = config.api_key.encode("ascii")
        application.state.device = state
        application.state.camera = camera if camera is not None else FixtureCamera()

        async def maintain_timers() -> None:
            while True:
                state.tick()
                await asyncio.sleep(config.tick_interval)

        maintenance = asyncio.create_task(maintain_timers())
        try:
            yield
        finally:
            maintenance.cancel()
            with suppress(asyncio.CancelledError):
                await maintenance

    application = FastAPI(title="SecureCam AI ESP32 Simulator", lifespan=lifespan)

    @application.exception_handler(HTTPException)
    async def http_error(_, exc: HTTPException) -> JSONResponse:
        return JSONResponse({"error": exc.detail}, status_code=exc.status_code, headers=exc.headers)

    @application.exception_handler(RequestValidationError)
    async def validation_error(_, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse({"error": exc.errors()[0]["msg"]}, status_code=422)

    @application.exception_handler(ArmSessionMismatch)
    async def stale_arm_session(_, exc: ArmSessionMismatch) -> JSONResponse:
        return JSONResponse({"error": str(exc), "code": "arm_session_mismatch"}, status_code=409)

    @application.exception_handler(AlarmUnavailable)
    async def alarm_unavailable(_, exc: AlarmUnavailable) -> JSONResponse:
        return JSONResponse({"error": str(exc)}, status_code=409)

    async def authorized_state(
        key: Annotated[str | None, Header(alias="X-Device-Key")] = None,
    ) -> DeviceState:
        if key is None or not compare_digest(key.encode("utf-8"), application.state.key):
            raise HTTPException(401, "Missing or invalid device key")
        return application.state.device

    async def delayed_state(state: Annotated[DeviceState, Depends(authorized_state)]) -> DeviceState:
        if state.delay_seconds:
            await asyncio.sleep(state.delay_seconds)
        return state

    Device = Annotated[DeviceState, Depends(delayed_state)]
    Simulation = Annotated[DeviceState, Depends(authorized_state)]

    @application.get("/health")
    async def health(state: Device) -> DeviceHealth:
        return state.health()

    @application.get("/status")
    async def status(state: Device) -> DeviceStatus:
        return state.status()

    @application.get("/snapshot", response_class=Response, responses={200: {"content": {"image/jpeg": {}}}})
    async def snapshot(state: Device) -> Response:
        headers = {"Cache-Control": "no-store"}
        if not state.camera_ok:
            raise HTTPException(503, "Camera unavailable", headers=headers)
        if state.camera_fault == "invalid_jpeg":
            data = b"Simulated invalid JPEG"
        else:
            data = await application.state.camera.get_snapshot()
        return Response(data, media_type="image/jpeg", headers=headers)

    @application.post("/heartbeat")
    async def heartbeat(state: Device) -> HeartbeatAck:
        state.heartbeat()
        return HeartbeatAck(ok=True)

    @application.post("/control")
    async def control(command: ControlRequest, state: Device) -> DeviceStatus:
        return state.control(command)

    @application.patch("/sim/state")
    async def simulate(patch: SimulatorPatch, state: Simulation) -> DeviceStatus:
        if patch.camera_fault is not None:
            state.camera_fault = patch.camera_fault
        if patch.delay_seconds is not None:
            state.delay_seconds = patch.delay_seconds
        if patch.pir_state is not None:
            state.set_pir(patch.pir_state)
        return state.status()

    @application.post("/sim/reset")
    async def reset_simulation(state: Simulation) -> DeviceStatus:
        state.camera_fault = "normal"
        state.delay_seconds = 0.0
        state.set_pir(False)
        return state.status()

    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8001, proxy_headers=False)
