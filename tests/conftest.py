from collections.abc import AsyncIterator
from datetime import UTC, datetime
from secrets import token_urlsafe
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI

from app.camera.contracts import DeviceStatus, HeartbeatAck
from app.camera.source import FixtureCamera
from app.config import BackendSettings
from app.database.repository import Repository
from app.database.session import Database
from app.detection.contracts import ViolationEvent
from simulator.config import SimulatorSettings
from simulator.main import create_app


class ManualClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def device_key() -> str:
    return token_urlsafe(24)


@pytest.fixture
def clock() -> ManualClock:
    return ManualClock()


@pytest.fixture
async def simulator(clock: ManualClock, device_key: str) -> AsyncIterator[FastAPI]:
    application = create_app(SimulatorSettings(api_key=device_key, tick_interval=0.01), clock=clock)
    async with application.router.lifespan_context(application):
        yield application


@pytest.fixture
async def device_api(simulator: FastAPI, device_key: str) -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=simulator),
        base_url="http://127.0.0.1:8001",
        headers={"X-Device-Key": device_key},
    ) as client:
        yield client


@pytest.fixture
def backend(tmp_path):
    settings = BackendSettings(database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}", storage_dir=tmp_path)
    database = Database(settings.database_url)
    try:
        yield settings, database, Repository(database)
    finally:
        database.close()


@pytest.fixture
def new_violation():
    def create(timestamp=None):
        return ViolationEvent(uuid4(), timestamp or datetime.now(UTC), "zone_violation", 1, 0.91, True)

    return create


@pytest.fixture
async def test_jpeg():
    return await FixtureCamera().get_snapshot()


class BackendDeviceStub:
    def __init__(self, jpeg):
        self.jpeg = jpeg
        self.mode = "AI_ACTIVE"
        self.arm_session_id = uuid4()
        self.alarm = False
        self.heartbeats = 0
        self.commands = []

    @property
    def armed(self):
        return self.arm_session_id is not None

    @armed.setter
    def armed(self, value):
        if value and not self.armed:
            self.arm_session_id = uuid4()
        elif not value:
            self.arm_session_id = None
            self.alarm = False

    async def get_snapshot(self):
        return self.jpeg

    async def get_status(self):
        return DeviceStatus(
            mode=self.mode, armed=self.armed, alarm_active=self.alarm,
            camera_ok=True, pir_state=False, uptime_ms=0,
            arm_session_id=self.arm_session_id,
        )

    async def send_heartbeat(self):
        self.heartbeats += 1
        self.mode = "AI_ACTIVE"
        return HeartbeatAck(ok=True)

    async def send_control(self, action, event_id=None, *, arm_session_id=None):
        assert arm_session_id is not None and arm_session_id == self.arm_session_id
        self.commands.append((action, event_id, arm_session_id))
        self.alarm = True
        return await self.get_status()


@pytest.fixture
async def backend_device(test_jpeg):
    return BackendDeviceStub(test_jpeg)
