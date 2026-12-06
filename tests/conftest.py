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


@pytest.fixture(scope="session")
def web_account():
    from app.security.auth import WebCredentials, hash_password

    phrase = "temporary browser test passphrase"
    return WebCredentials("test-web-admin", hash_password(phrase), token_urlsafe(48)), phrase


@pytest.fixture
def page_token():
    import re

    def extract(response, *, meta=False):
        field = r'name="csrf-token" content="([^"]+)"' if meta else r'name="csrf" value="([^"]+)"'
        found = re.search(field, response.text)
        assert found, response.text
        return found.group(1)

    return extract


@pytest.fixture
async def web(backend, simulator, device_key, web_account, clock):
    from app.config import DeviceSettings
    from app.main import create_app

    settings, _, _ = backend
    credentials, _ = web_account
    app = create_app(
        credentials=credentials, backend=settings, enabled=False, target=DeviceSettings(api_key=device_key),
        auth_clock=clock, device_transport=httpx.ASGITransport(app=simulator),
    )
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
            yield app, client


@pytest.fixture
def web_login(web_account, page_token):
    async def sign_in(client, *, phrase=None, username=None):
        credentials, real_phrase = web_account
        page = await client.get("/login")
        return await client.post("/login", data={
            "username": credentials.username if username is None else username,
            "password": real_phrase if phrase is None else phrase,
            "csrf": page_token(page),
        })

    return sign_in


@pytest.fixture
async def signed_web(web, web_login, page_token):
    app, client = web
    response = await web_login(client)
    assert response.status_code == 303
    token = page_token(await client.get("/"), meta=True)
    return app, client, {"X-CSRF-Token": token}
