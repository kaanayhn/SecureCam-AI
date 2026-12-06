import httpx
import pytest

pytestmark = pytest.mark.anyio


async def test_login_and_logout_require_csrf(web, web_login):
    _, client = web
    await client.get("/login")
    assert (await client.post("/login", data={"username": "incorrect"})).status_code == 403
    assert (await web_login(client)).status_code == 303
    assert (await client.post("/logout")).status_code == 403
    assert (await client.get("/api/settings")).status_code == 200


@pytest.mark.parametrize(("method", "path", "body"), [
    ("POST", "/api/device/control", {"action": "ARM"}),
    ("PUT", "/api/zone", {"points": [[0, 0], [1, 0], [0, 1]]}),
    ("PUT", "/api/settings", {"confidence": 0.7}),
])
async def test_all_api_mutations_reject_missing_or_invalid_csrf(signed_web, method, path, body):
    _, client, _ = signed_web
    assert (await client.request(method, path, json=body)).status_code == 403
    assert (await client.request(method, path, json=body, headers={"X-CSRF-Token": "wrong"})).status_code == 403


async def test_other_sessions_token_is_invalid_and_valid_token_saves(signed_web, web_login, page_token):
    app, client, headers = signed_web
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as other:
        assert (await web_login(other)).status_code == 303
        foreign = page_token(await other.get("/"), meta=True)
    body = {"points": [[0, 0], [1, 0], [0, 1]]}
    assert (await client.put("/api/zone", json=body, headers={"X-CSRF-Token": foreign})).status_code == 403
    assert (await client.put("/api/zone", json=body, headers=headers)).status_code == 200
