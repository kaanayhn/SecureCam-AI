from unittest.mock import AsyncMock

import pytest

from app.camera.esp32 import DeviceOffline, DeviceTimeout
from app.camera.source import jpeg_size

pytestmark = pytest.mark.anyio


async def test_anonymous_cannot_read_or_control_device(web):
    _, client = web
    assert (await client.get("/api/device/status")).status_code == 401
    assert (await client.get("/api/device/snapshot")).status_code == 401
    assert (await client.post("/api/device/control", json={"action": "ARM"})).status_code == 401


async def test_device_snapshot_online_and_validation(signed_web, device_api, device_key):
    _, client, _ = signed_web
    response = await client.get("/api/device/status")
    assert response.json()["online"] and response.json()["device"]["mode"] == "STANDALONE"
    assert device_key not in response.text
    photo = await client.get("/api/device/snapshot")
    assert photo.headers["cache-control"] == "no-store" and jpeg_size(photo.content) == (640, 480)
    await device_api.patch("/sim/state", json={"camera_fault": "invalid_jpeg"})
    assert (await client.get("/api/device/snapshot")).status_code == 502


async def test_control_guards_arm_sessions_and_rejects_manual_alarm(signed_web, device_api):
    _, client, headers = signed_web
    arm = (await client.post("/api/device/control", headers=headers, json={"action": "ARM"})).json()
    assert arm["armed"] and arm["arm_session_id"]
    await device_api.post("/heartbeat")
    trig = {"action": "TRIGGER_ALARM", "event_id": "manual", "arm_session_id": arm["arm_session_id"]}
    assert (await client.post("/api/device/control", headers=headers, json=trig)).status_code == 422
    await device_api.post("/control", json=trig)
    silence = (await client.post("/api/device/control", headers=headers, json={"action": "SILENCE"})).json()
    assert silence["armed"] and not silence["alarm_active"] and silence["arm_session_id"] == arm["arm_session_id"]
    disarm = (await client.post("/api/device/control", headers=headers, json={"action": "DISARM"})).json()
    assert not disarm["armed"] and disarm["arm_session_id"] is None


@pytest.mark.parametrize(("fault", "status"), [(DeviceOffline("offline"), 503), (DeviceTimeout("timeout"), 504)])
async def test_device_failures_have_no_stale_status_and_control_timeout_is_uncertain(signed_web, monkeypatch, fault, status):
    app, client, headers = signed_web
    monkeypatch.setattr(app.state.panel.device, "get_status", AsyncMock(side_effect=fault))
    monkeypatch.setattr(app.state.panel.device, "send_control", AsyncMock(side_effect=fault))
    response = await client.get("/api/device/status")
    assert response.status_code == status and response.json()["detail"]["device"] is None
    control = await client.post("/api/device/control", headers=headers, json={"action": "ARM"})
    assert control.status_code == status
    if status == 504:
        assert "uygulanmış olabilir" in control.text
