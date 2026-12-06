import asyncio

import httpx

from app.main import app


def request(path: str) -> httpx.Response:
    async def get() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.get(path)

    return asyncio.run(get())


def test_health_status_code() -> None:
    assert request("/api/health").status_code == 200


def test_health_response_body() -> None:
    assert request("/api/health").json() == {"status": "ok", "service": "securecam-ai"}


def test_unknown_endpoint() -> None:
    assert request("/api/unknown").status_code == 404
