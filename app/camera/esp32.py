from types import TracebackType
from typing import Self, TypeVar
from uuid import UUID

import httpx
from pydantic import ValidationError

from app.camera.contracts import (
    Action,
    ControlRequest,
    DeviceHealth,
    DeviceMessage,
    DeviceStatus,
    HeartbeatAck,
)
from app.camera.source import InvalidJPEG, jpeg_size
from app.config import DeviceSettings

Message = TypeVar("Message", bound=DeviceMessage)


class DeviceError(Exception):
    """Base error returned by the device client."""


class DeviceOffline(DeviceError):
    pass


class DeviceTimeout(DeviceError):
    pass


class DeviceHTTPError(DeviceError):
    def __init__(self, status_code: int) -> None:
        self.status_code = status_code
        super().__init__(f"Device returned HTTP {status_code}")


class DeviceAuthError(DeviceHTTPError):
    pass


class DeviceArmSessionMismatch(DeviceHTTPError):
    pass


class DeviceProtocolError(DeviceError):
    pass


class Esp32Client:
    def __init__(
        self,
        settings: DeviceSettings | None = None,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        settings = settings if settings is not None else DeviceSettings.from_env()
        headers = {"X-Device-Key": settings.api_key} if settings.api_key else {}
        self._http = httpx.AsyncClient(
            base_url=settings.base_url,
            headers=headers,
            timeout=httpx.Timeout(settings.read_timeout, connect=settings.connect_timeout),
            transport=transport,
            trust_env=False,
        )

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self._http.aclose()

    async def _request(
        self, method: str, path: str, *, body: ControlRequest | None = None
    ) -> httpx.Response:
        try:
            response = await self._http.request(
                method, path, json=body.model_dump(mode="json") if body is not None else None
            )
        except httpx.TimeoutException as exc:
            raise DeviceTimeout("Device request timed out") from exc
        except (httpx.NetworkError, httpx.ProxyError) as exc:
            raise DeviceOffline("Could not communicate with the device") from exc
        except httpx.RequestError as exc:
            raise DeviceProtocolError("Invalid HTTP response from device") from exc

        if response.status_code in (401, 403):
            raise DeviceAuthError(response.status_code)
        if response.status_code == 409:
            try:
                error = response.json()
            except ValueError:
                error = None
            if isinstance(error, dict) and error.get("code") == "arm_session_mismatch":
                raise DeviceArmSessionMismatch(409)
        if not response.is_success:
            raise DeviceHTTPError(response.status_code)
        return response

    async def _json(
        self, method: str, path: str, model: type[Message], *, body: ControlRequest | None = None
    ) -> Message:
        response = await self._request(method, path, body=body)
        try:
            return model.model_validate_json(response.content)
        except ValidationError as exc:
            raise DeviceProtocolError(f"Invalid device JSON or response schema for {path}") from exc

    async def get_health(self) -> DeviceHealth:
        return await self._json("GET", "/health", DeviceHealth)

    async def get_status(self) -> DeviceStatus:
        return await self._json("GET", "/status", DeviceStatus)

    async def get_snapshot(self) -> bytes:
        response = await self._request("GET", "/snapshot")
        content_type = response.headers.get("Content-Type", "").partition(";")[0].strip().lower()
        if content_type != "image/jpeg":
            raise InvalidJPEG("Device did not return image/jpeg")
        jpeg_size(response.content)
        return response.content

    async def send_heartbeat(self) -> HeartbeatAck:
        return await self._json("POST", "/heartbeat", HeartbeatAck)

    async def send_control(
        self, action: Action, event_id: str | None = None, *, arm_session_id: UUID | None = None,
    ) -> DeviceStatus:
        body = ControlRequest(action=action, event_id=event_id, arm_session_id=arm_session_id)
        return await self._json("POST", "/control", DeviceStatus, body=body)
