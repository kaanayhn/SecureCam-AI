from collections.abc import AsyncIterator
from io import BytesIO
from uuid import uuid4

import httpx
import pytest
from PIL import Image

from app.camera.esp32 import (
    DeviceAuthError,
    DeviceHTTPError,
    DeviceOffline,
    DeviceProtocolError,
    DeviceTimeout,
    Esp32Client,
)
from app.camera.source import CameraSource, FixtureCamera, InvalidJPEG, jpeg_size
from app.config import DeviceSettings

pytestmark = pytest.mark.anyio


@pytest.fixture
async def device_client(simulator, device_key) -> AsyncIterator[Esp32Client]:
    async with Esp32Client(
        DeviceSettings(api_key=device_key), transport=httpx.ASGITransport(app=simulator)
    ) as client:
        yield client


async def test_client_health(device_client):
    health = await device_client.get_health()
    assert health.ok and health.camera_ok


async def test_client_status(device_client):
    status = await device_client.get_status()
    assert status.mode == "STANDALONE" and not status.armed


async def test_client_snapshot(device_client):
    assert jpeg_size(await device_client.get_snapshot()) == (640, 480)


async def test_client_control_commands(device_client):
    armed = await device_client.send_control("ARM")
    assert armed.armed and armed.arm_session_id is not None
    assert (await device_client.send_heartbeat()).ok
    assert (await device_client.send_control("TRIGGER_ALARM", str(uuid4()), arm_session_id=armed.arm_session_id)).alarm_active
    assert not (await device_client.send_control("SILENCE")).alarm_active
    assert not (await device_client.send_control("DISARM")).armed


async def test_client_uses_device_environment(monkeypatch, device_key):
    monkeypatch.setenv("DEVICE_API_KEY", device_key)
    monkeypatch.setenv("DEVICE_BASE_URL", "http://127.0.0.1:8123")

    def inspect_request(request):
        assert str(request.url) == "http://127.0.0.1:8123/health"
        assert request.headers["X-Device-Key"] == device_key
        assert request.extensions["timeout"]["connect"] == 3.0
        assert request.extensions["timeout"]["read"] == 5.0
        return httpx.Response(200, json={"ok": True, "camera_ok": True, "uptime_ms": 0})

    async with Esp32Client(transport=httpx.MockTransport(inspect_request)) as client:
        assert (await client.get_health()).ok


async def test_client_rejects_invalid_jpeg(device_api, device_client):
    await device_api.patch("/sim/state", json={"camera_fault": "invalid_jpeg"})
    with pytest.raises(InvalidJPEG):
        await device_client.get_snapshot()


async def test_client_rejects_png_labeled_as_jpeg():
    with BytesIO() as buffer:
        with Image.new("RGB", (2, 2)) as image:
            image.save(buffer, "PNG")
        png = buffer.getvalue()
    transport = httpx.MockTransport(
        lambda _: httpx.Response(200, content=png, headers={"Content-Type": "image/jpeg"})
    )
    async with Esp32Client(transport=transport) as client:
        with pytest.raises(InvalidJPEG):
            await client.get_snapshot()


async def test_client_rejects_truncated_jpeg():
    jpeg = await FixtureCamera().get_snapshot()
    transport = httpx.MockTransport(
        lambda _: httpx.Response(200, content=jpeg[:-200], headers={"Content-Type": "image/jpeg"})
    )
    async with Esp32Client(transport=transport) as client:
        with pytest.raises(InvalidJPEG):
            await client.get_snapshot()


async def test_fixture_camera_fulfills_source_contract():
    camera: CameraSource = FixtureCamera()
    assert jpeg_size(await camera.get_snapshot()) == (640, 480)


async def test_client_timeout():
    def timeout(request):
        raise httpx.ReadTimeout("read timed out", request=request)

    async with Esp32Client(transport=httpx.MockTransport(timeout)) as client:
        with pytest.raises(DeviceTimeout):
            await client.get_health()


async def test_client_offline():
    def offline(request):
        raise httpx.ConnectError("connection refused", request=request)

    async with Esp32Client(transport=httpx.MockTransport(offline)) as client:
        with pytest.raises(DeviceOffline):
            await client.get_status()


async def test_client_handles_auth_error(simulator):
    async with Esp32Client(
        DeviceSettings(), transport=httpx.ASGITransport(app=simulator)
    ) as client:
        with pytest.raises(DeviceAuthError) as error:
            await client.get_health()
    assert error.value.status_code == 401


async def test_client_handles_device_http_error(device_api, device_client):
    await device_api.patch("/sim/state", json={"camera_fault": "unavailable"})
    with pytest.raises(DeviceHTTPError) as error:
        await device_client.get_snapshot()
    assert error.value.status_code == 503


async def test_client_rejects_invalid_json():
    transport = httpx.MockTransport(lambda _: httpx.Response(200, content=b"not JSON"))
    async with Esp32Client(transport=transport) as client:
        with pytest.raises(DeviceProtocolError):
            await client.get_health()


async def test_client_rejects_invalid_status_schema():
    transport = httpx.MockTransport(
        lambda _: httpx.Response(200, json={
            "mode": "STANDALONE", "armed": "false", "alarm_active": False,
            "camera_ok": True, "pir_state": False, "uptime_ms": 100, "arm_session_id": None,
        })
    )
    async with Esp32Client(transport=transport) as client:
        with pytest.raises(DeviceProtocolError):
            await client.get_status()


@pytest.mark.parametrize("arm_session", [None, "invalid"])
async def test_client_rejects_armed_status_without_valid_session(arm_session):
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json={
        "mode": "AI_ACTIVE", "armed": True, "alarm_active": False,
        "camera_ok": True, "pir_state": False, "uptime_ms": 100, "arm_session_id": arm_session,
    }))
    async with Esp32Client(transport=transport) as client:
        with pytest.raises(DeviceProtocolError):
            await client.get_status()
