import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from socket import AF_INET, SOCK_STREAM, socket
from time import monotonic
from uuid import uuid4

import httpx
import pytest
import uvicorn
from fastapi import FastAPI

from app.camera.esp32 import DeviceHTTPError, DeviceOffline, DeviceTimeout, Esp32Client
from app.camera.source import InvalidJPEG, jpeg_size
from app.config import DeviceSettings
from app.main import app as pc_app
from simulator.main import app as simulator


@asynccontextmanager
async def running_server(app: FastAPI, port: int) -> AsyncIterator[None]:
    with socket(AF_INET, SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", port))
        server = uvicorn.Server(uvicorn.Config(
            app, host="127.0.0.1", port=port, log_level="info", access_log=False,
            proxy_headers=False, timeout_graceful_shutdown=2,
        ))
        serving = asyncio.create_task(server.serve(sockets=[listener]))
        try:
            async with asyncio.timeout(5):
                while not server.started:
                    if serving.done():
                        await serving
                        raise RuntimeError(f"Uvicorn stopped before starting on port {port}")
                    await asyncio.sleep(0.01)
            yield
        finally:
            server.should_exit = True
            await serving


@pytest.mark.anyio
async def test_live_device_workflow(device_key, monkeypatch):
    monkeypatch.setenv("DEVICE_API_KEY", device_key)
    monkeypatch.setenv("DEVICE_BASE_URL", "http://127.0.0.1:8001")
    for variable in ("HEARTBEAT_TIMEOUT", "SIM_ALARM_SECONDS", "SIM_PIR_WARMUP_SECONDS", "COOLDOWN_SECONDS"):
        monkeypatch.delenv(variable, raising=False)
    settings = DeviceSettings.from_env()
    async with (
        running_server(pc_app, 8000),
        Esp32Client(settings) as device,
        httpx.AsyncClient(
            base_url=settings.base_url, headers={"X-Device-Key": device_key},
            timeout=5.0, trust_env=False,
        ) as simulation,
    ):
        async with running_server(simulator, 8001):
            health = await device.get_health()
            assert health.ok and health.camera_ok
            initial = await device.get_status()
            assert initial.mode == "STANDALONE" and not initial.armed and not initial.alarm_active
            image = await device.get_snapshot()
            assert jpeg_size(image) == (640, 480)
            print(f"Device health={health.model_dump_json()} initial={initial.model_dump_json()} JPEG={len(image)}B 640x480")

            armed = await device.send_control("ARM")
            assert armed.armed and armed.arm_session_id is not None
            started = monotonic()
            assert (await device.send_heartbeat()).ok
            assert (await device.get_status()).mode == "AI_ACTIVE"
            event_id = str(uuid4())
            assert (await device.send_control("TRIGGER_ALARM", event_id, arm_session_id=armed.arm_session_id)).alarm_active
            assert (await device.get_status()).alarm_active
            silenced = await device.send_control("SILENCE")
            assert silenced.armed and not silenced.alarm_active
            assert not (await device.send_control("TRIGGER_ALARM", event_id, arm_session_id=armed.arm_session_id)).alarm_active
            print("ARM, heartbeat, TRIGGER_ALARM, SILENCE and duplicate event verified")

            await asyncio.sleep(max(0.0, 14.0 - (monotonic() - started)))
            assert (await device.get_status()).mode == "AI_ACTIVE"
            async with asyncio.timeout(5):
                status = await device.get_status()
                while status.mode != "STANDALONE":
                    await asyncio.sleep(0.05)
                    status = await device.get_status()
            elapsed = monotonic() - started
            assert 15.0 <= elapsed < 17.0
            assert status.armed and not status.alarm_active
            print(f"Heartbeat timeout={elapsed:.3f}s, STANDALONE with armed preserved")

            pir = await simulation.patch("/sim/state", json={"pir_state": True})
            assert pir.status_code == 200
            assert pir.json()["pir_state"] and (await device.get_status()).alarm_active
            disarmed = await device.send_control("DISARM")
            assert not disarmed.armed and not disarmed.alarm_active
            print("PIR rising edge triggered alarm; DISARM stopped it")

            assert (await simulation.patch("/sim/state", json={"camera_fault": "unavailable"})).status_code == 200
            with pytest.raises(DeviceHTTPError) as unavailable:
                await device.get_snapshot()
            assert unavailable.value.status_code == 503
            assert (await simulation.patch("/sim/state", json={"camera_fault": "invalid_jpeg"})).status_code == 200
            with pytest.raises(InvalidJPEG):
                await device.get_snapshot()

            assert (await simulation.patch("/sim/state", json={"delay_seconds": 0.4})).status_code == 200
            async with Esp32Client(DeviceSettings(api_key=device_key, read_timeout=0.15)) as short_timeout:
                with pytest.raises(DeviceTimeout):
                    await short_timeout.get_health()
            assert (await simulation.post("/sim/reset")).status_code == 200
            assert jpeg_size(await device.get_snapshot()) == (640, 480)
            print("Camera 503, invalid JPEG, delayed HTTP timeout and recovery verified")

        with pytest.raises(DeviceOffline):
            await device.get_health()
        async with httpx.AsyncClient(trust_env=False) as http:
            pc_health = await http.get("http://127.0.0.1:8000/api/health")
        assert pc_health.status_code == 200
        assert pc_health.json() == {"status": "ok", "service": "securecam-ai"}
        print("Simulator stopped; PC client reported offline and PC /api/health returned 200")
