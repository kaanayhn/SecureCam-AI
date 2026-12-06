from collections.abc import AsyncIterator
from secrets import token_urlsafe

import httpx
import pytest
from fastapi import FastAPI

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
