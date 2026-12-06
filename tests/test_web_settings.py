import httpx
import pytest

from app.main import create_app

pytestmark = pytest.mark.anyio
VALUES = {"confidence": 0.72, "required_frames": 4, "cooldown_seconds": 16, "capture_fps": 3,
          "retention_days": 11, "max_events": 150}


async def test_settings_persist_across_lifespans(web_account, backend, signed_web, web_login):
    _, client, headers = signed_web
    response = await client.put("/api/settings", json=VALUES, headers=headers)
    assert response.status_code == 200
    assert all(response.json()[key] == value for key, value in VALUES.items())
    settings, _, _ = backend
    credentials, _ = web_account
    reopened = create_app(credentials=credentials, backend=settings, enabled=False)
    async with reopened.router.lifespan_context(reopened):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=reopened), base_url="http://test") as second:
            assert (await web_login(second)).status_code == 303
            data = (await second.get("/api/settings")).json()
    assert all(data[key] == value for key, value in VALUES.items())


@pytest.mark.parametrize(("field", "value"), [
    ("confidence", 0.03), ("required_frames", 12), ("cooldown_seconds", 4), ("capture_fps", 30),
    ("retention_days", 0), ("max_events", 1001), ("telegram_token", "should-not-echo"),
])
async def test_settings_reject_invalid_values_and_secrets(signed_web, field, value):
    _, client, headers = signed_web
    response = await client.put("/api/settings", json={**VALUES, field: value}, headers=headers)
    assert response.status_code == 422
    if field == "telegram_token":
        assert value not in response.text
    assert (await client.get("/api/settings")).json()["confidence"] == 0.60
