import asyncio
from uuid import UUID, uuid4

import httpx
import pytest

from app.camera.contracts import ControlRequest
from app.camera.source import jpeg_size
from simulator.config import SimulatorSettings
from simulator.main import create_app
from simulator.state import DeviceState

pytestmark = pytest.mark.anyio


async def control(api, action, event_id=None, *, arm_session_id=None):
    if action == "TRIGGER_ALARM" and arm_session_id is None:
        arm_session_id = (await current_status(api))["arm_session_id"] or str(uuid4())
    return await api.post("/control", json={
        "action": action, "event_id": event_id, "arm_session_id": arm_session_id,
    })


async def arm_for_ai(api):
    assert (await control(api, "ARM")).status_code == 200
    assert (await api.post("/heartbeat")).json() == {"ok": True}


async def set_pir(api, value):
    response = await api.patch("/sim/state", json={"pir_state": value})
    assert response.status_code == 200
    return response.json()


async def current_status(api):
    response = await api.get("/status")
    assert response.status_code == 200
    return response.json()


async def test_device_health_returns_200(device_api, clock):
    clock.advance(1)
    response = await device_api.get("/health")
    assert response.status_code == 200
    assert response.json() == {"ok": True, "camera_ok": True, "uptime_ms": 1000}


async def test_device_status_contract(device_api):
    assert await current_status(device_api) == {
        "mode": "STANDALONE",
        "armed": False,
        "alarm_active": False,
        "camera_ok": True,
        "pir_state": False,
        "uptime_ms": 0,
        "arm_session_id": None,
    }


async def test_starts_standalone(device_api):
    assert (await current_status(device_api))["mode"] == "STANDALONE"


async def test_starts_disarmed(device_api):
    assert (await current_status(device_api))["armed"] is False


async def test_snapshot_is_decodable_jpeg(device_api):
    response = await device_api.get("/snapshot")
    assert response.status_code == 200
    assert jpeg_size(response.content) == (640, 480)


async def test_snapshot_headers(device_api):
    response = await device_api.get("/snapshot")
    assert response.headers["Content-Type"] == "image/jpeg"
    assert response.headers["Cache-Control"] == "no-store"


async def test_camera_unavailable_returns_503(device_api):
    assert (await device_api.patch("/sim/state", json={"camera_fault": "unavailable"})).status_code == 200
    response = await device_api.get("/snapshot")
    assert response.status_code == 503
    assert response.json() == {"error": "Camera unavailable"}
    assert (await device_api.get("/health")).json()["camera_ok"] is False


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/health"), ("GET", "/status"), ("GET", "/snapshot"),
        ("POST", "/heartbeat"), ("POST", "/control"),
        ("PATCH", "/sim/state"), ("POST", "/sim/reset"),
    ],
)
async def test_missing_key_is_rejected(device_api, method, path):
    del device_api.headers["X-Device-Key"]
    response = await device_api.request(method, path)
    assert response.status_code == 401
    assert "error" in response.json()


async def test_incorrect_key_is_rejected(device_api, device_key):
    response = await device_api.get("/health", headers={"X-Device-Key": f"{device_key}-wrong"})
    assert response.status_code == 401


async def test_arm(device_api):
    response = await control(device_api, "ARM")
    assert response.status_code == 200
    assert response.json() == {**await current_status(device_api), "armed": True}


async def test_disarm_stops_active_alarm(device_api):
    await arm_for_ai(device_api)
    assert (await control(device_api, "TRIGGER_ALARM", str(uuid4()))).json()["alarm_active"]
    response = await control(device_api, "DISARM")
    assert response.status_code == 200
    assert response.json()["armed"] is False
    assert response.json()["alarm_active"] is False


async def test_silence_preserves_armed(device_api):
    await arm_for_ai(device_api)
    assert (await control(device_api, "TRIGGER_ALARM", str(uuid4()))).json()["alarm_active"]
    response = await control(device_api, "SILENCE")
    assert response.status_code == 200
    assert response.json()["armed"] is True
    assert response.json()["alarm_active"] is False


async def test_heartbeat_enables_ai_active(device_api):
    assert (await device_api.post("/heartbeat")).json() == {"ok": True}
    assert (await current_status(device_api))["mode"] == "AI_ACTIVE"


async def test_heartbeat_timeout_returns_standalone_in_background(device_api, simulator, clock):
    await device_api.post("/heartbeat")
    clock.advance(14)
    assert (await current_status(device_api))["mode"] == "AI_ACTIVE"
    clock.advance(1)
    async with asyncio.timeout(1):
        while simulator.state.device.mode != "STANDALONE":
            await asyncio.sleep(0.01)
    assert (await current_status(device_api))["mode"] == "STANDALONE"


async def test_heartbeat_renews_deadline(device_api, clock):
    await device_api.post("/heartbeat")
    clock.advance(10)
    await device_api.post("/heartbeat")
    clock.advance(14)
    assert (await current_status(device_api))["mode"] == "AI_ACTIVE"
    clock.advance(1)
    assert (await current_status(device_api))["mode"] == "STANDALONE"


async def test_mode_changes_preserve_armed(device_api, clock):
    await arm_for_ai(device_api)
    assert (await current_status(device_api))["armed"] is True
    clock.advance(15)
    status = await current_status(device_api)
    assert status["mode"] == "STANDALONE"
    assert status["armed"] is True


async def test_disarmed_blocks_alarm(device_api, clock):
    await device_api.post("/heartbeat")
    assert (await control(device_api, "TRIGGER_ALARM", str(uuid4()))).status_code == 409
    clock.advance(15)
    assert (await set_pir(device_api, True))["alarm_active"] is False


async def test_standalone_rejects_trigger(device_api):
    await control(device_api, "ARM")
    response = await control(device_api, "TRIGGER_ALARM", str(uuid4()))
    assert response.status_code == 409
    assert "AI_ACTIVE" in response.json()["error"]


async def test_armed_ai_trigger_starts_alarm(device_api):
    await arm_for_ai(device_api)
    response = await control(device_api, "TRIGGER_ALARM", str(uuid4()))
    assert response.status_code == 200
    assert response.json()["alarm_active"] is True


async def test_alarm_ends_at_configured_duration(device_api, simulator, clock):
    await arm_for_ai(device_api)
    await control(device_api, "TRIGGER_ALARM", str(uuid4()))
    clock.advance(4)
    assert (await current_status(device_api))["alarm_active"] is True
    clock.advance(1)
    async with asyncio.timeout(1):
        while simulator.state.device.alarm_active:
            await asyncio.sleep(0.01)
    assert (await current_status(device_api))["alarm_active"] is False


async def test_duplicate_event_never_restarts_or_extends_alarm(device_api, clock):
    await arm_for_ai(device_api)
    event_id = str(uuid4())
    await control(device_api, "TRIGGER_ALARM", event_id)
    clock.advance(4)
    assert (await control(device_api, "TRIGGER_ALARM", event_id)).json()["alarm_active"] is True
    clock.advance(1)
    assert (await control(device_api, "TRIGGER_ALARM", event_id)).json()["alarm_active"] is False
    clock.advance(15)
    await device_api.post("/heartbeat")
    assert (await control(device_api, "TRIGGER_ALARM", event_id)).json()["alarm_active"] is False


async def test_concurrent_retries_do_not_extend_alarm(device_api, clock):
    await arm_for_ai(device_api)
    event_id = str(uuid4())
    responses = await asyncio.gather(*(control(device_api, "TRIGGER_ALARM", event_id) for _ in range(8)))
    assert all(response.status_code == 200 and response.json()["alarm_active"] for response in responses)
    clock.advance(5)
    assert (await current_status(device_api))["alarm_active"] is False
    assert (await control(device_api, "TRIGGER_ALARM", event_id)).json()["alarm_active"] is False


@pytest.mark.parametrize("event_id", [None, "  ", "x" * 129])
async def test_trigger_requires_valid_event_id(device_api, event_id):
    await arm_for_ai(device_api)
    response = await control(device_api, "TRIGGER_ALARM", event_id)
    assert response.status_code == 422
    assert "error" in response.json()
    assert (await current_status(device_api))["alarm_active"] is False


async def test_event_history_evicts_oldest_id(device_key, clock):
    state = DeviceState(SimulatorSettings(api_key=device_key, event_history_size=2), clock)
    session = state.control(ControlRequest(action="ARM")).arm_session_id
    state.heartbeat()

    def trigger(event_id):
        return state.control(ControlRequest(action="TRIGGER_ALARM", event_id=event_id, arm_session_id=session))

    for event_id in ("first", "second", "third"):
        trigger(event_id)
        state.control(ControlRequest(action="SILENCE"))
    assert trigger("second").alarm_active is False
    assert trigger("first").alarm_active is True


async def test_first_arm_creates_uuid_and_repeat_arm_keeps_it(device_api):
    first = (await control(device_api, "ARM")).json()["arm_session_id"]
    assert UUID(first).version == 4
    assert (await control(device_api, "ARM")).json()["arm_session_id"] == first


async def test_disarm_invalidates_session_and_rearm_allocates_new_one(device_api):
    first = (await control(device_api, "ARM")).json()["arm_session_id"]
    assert (await control(device_api, "DISARM")).json()["arm_session_id"] is None
    assert (await control(device_api, "ARM")).json()["arm_session_id"] != first


async def test_silence_and_heartbeat_mode_changes_keep_session(device_api, clock):
    session = (await control(device_api, "ARM")).json()["arm_session_id"]
    await device_api.post("/heartbeat")
    active = await current_status(device_api)
    assert active["mode"] == "AI_ACTIVE" and active["arm_session_id"] == session
    assert (await control(device_api, "SILENCE")).json()["arm_session_id"] == session
    clock.advance(15)
    fallback = await current_status(device_api)
    assert fallback["mode"] == "STANDALONE" and fallback["arm_session_id"] == session


async def test_simulator_restart_issues_a_fresh_session(device_key):
    app = create_app(SimulatorSettings(api_key=device_key))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver",
        headers={"X-Device-Key": device_key},
    ) as api:
        async with app.router.lifespan_context(app):
            first = (await control(api, "ARM")).json()["arm_session_id"]
        async with app.router.lifespan_context(app):
            assert (await current_status(api))["arm_session_id"] is None
            assert (await control(api, "ARM")).json()["arm_session_id"] != first


@pytest.mark.parametrize("bad_session", [None, "invalid"])
async def test_trigger_requires_valid_arm_session_id(device_api, bad_session):
    await arm_for_ai(device_api)
    rejected = await device_api.post("/control", json={
        "action": "TRIGGER_ALARM", "event_id": str(uuid4()), "arm_session_id": bad_session,
    })
    assert rejected.status_code == 422
    assert not (await current_status(device_api))["alarm_active"]


async def test_previous_session_and_rewrapped_duplicate_cannot_trigger(device_api):
    await arm_for_ai(device_api)
    old = (await current_status(device_api))["arm_session_id"]
    duplicate, fresh = str(uuid4()), str(uuid4())
    assert (await control(device_api, "TRIGGER_ALARM", duplicate, arm_session_id=old)).json()["alarm_active"]
    await control(device_api, "DISARM")
    new = (await control(device_api, "ARM")).json()["arm_session_id"]
    for event_id, session in [(duplicate, old), (fresh, old), (duplicate, new)]:
        response = await control(device_api, "TRIGGER_ALARM", event_id, arm_session_id=session)
        assert response.status_code == 409 and response.json()["code"] == "arm_session_mismatch"
        assert not (await current_status(device_api))["alarm_active"]
    assert (await control(device_api, "TRIGGER_ALARM", fresh, arm_session_id=new)).json()["alarm_active"]


async def test_standalone_armed_pir_rising_edge_starts_alarm(device_api, clock):
    await control(device_api, "ARM")
    clock.advance(10)
    assert (await set_pir(device_api, True))["alarm_active"] is True


async def test_pir_warmup_does_not_replay_a_high_level(device_api, clock):
    await control(device_api, "ARM")
    clock.advance(9)
    assert (await set_pir(device_api, True))["alarm_active"] is False
    clock.advance(1)
    assert (await set_pir(device_api, True))["alarm_active"] is False
    await set_pir(device_api, False)
    assert (await set_pir(device_api, True))["alarm_active"] is True


async def test_pir_cooldown_rejects_new_edges_until_30_seconds(device_api, clock):
    await control(device_api, "ARM")
    clock.advance(10)
    assert (await set_pir(device_api, True))["alarm_active"] is True
    clock.advance(29)
    await set_pir(device_api, False)
    assert (await set_pir(device_api, True))["alarm_active"] is False
    clock.advance(1)
    await set_pir(device_api, False)
    assert (await set_pir(device_api, True))["alarm_active"] is True


async def test_ai_active_pir_never_replays_after_fallback(device_api, clock):
    clock.advance(10)
    await arm_for_ai(device_api)
    assert (await set_pir(device_api, True))["alarm_active"] is False
    clock.advance(15)
    assert (await set_pir(device_api, True))["alarm_active"] is False
    await set_pir(device_api, False)
    assert (await set_pir(device_api, True))["alarm_active"] is True


async def test_simulator_reset_recovers_camera_delay_and_pir(device_api):
    await control(device_api, "ARM")
    response = await device_api.patch("/sim/state", json={
        "camera_fault": "unavailable", "delay_seconds": 30, "pir_state": True
    })
    assert response.status_code == 200
    async with asyncio.timeout(1):
        reset = await device_api.post("/sim/reset")
        snapshot = await device_api.get("/snapshot")
    assert reset.json()["armed"] is True
    assert reset.json()["pir_state"] is False
    assert reset.json()["camera_ok"] is True
    assert jpeg_size(snapshot.content) == (640, 480)
