import httpx
import pytest

from app.main import create_app
from app.security.auth import COOKIE, SESSION_SECONDS, WebCredentials
from scripts.create_web_credentials import write_env

pytestmark = pytest.mark.anyio


async def test_login_rotates_session_and_grants_page_access(web, web_login):
    _, client = web
    assert (await client.get("/")).headers["location"] == "/login"
    await client.get("/login")
    anonymous = client.cookies.get(COOKIE)
    login = await web_login(client)
    assert login.status_code == 303 and login.headers["location"] == "/"
    assert client.cookies.get(COOKIE) != anonymous
    assert (await client.get("/")).status_code == 200
    stale = await client.get("/api/settings", headers={"Cookie": f"{COOKIE}={anonymous}"})
    assert stale.status_code == 401


@pytest.mark.parametrize("unknown_user", [False, True])
async def test_bad_login_is_generic(web, web_login, unknown_user):
    _, client = web
    response = await web_login(client, phrase="incorrect phrase", username="unknown" if unknown_user else None)
    assert response.status_code == 401
    assert "Kullanıcı adı veya parola hatalı." in response.text
    assert (await client.get("/api/settings")).status_code == 401


async def test_five_minute_login_limit(web, web_login, clock):
    _, client = web
    for _ in range(5):
        assert (await web_login(client, phrase="incorrect phrase")).status_code == 401
    blocked = await web_login(client)
    assert blocked.status_code == 429 and blocked.headers["Retry-After"] == "300"
    clock.advance(300)
    assert (await web_login(client)).status_code == 303


async def test_unconfigured_auth_keeps_health_and_closes_panel():
    app = create_app(credentials=WebCredentials(), enabled=False)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            assert (await client.get("/api/health")).json() == {"status": "ok", "service": "securecam-ai"}
            assert (await client.get("/login")).status_code == 503
            assert (await client.get("/events")).status_code == 303
            assert (await client.get("/api/settings")).status_code == 401
            for path in ("/docs", "/redoc", "/openapi.json"):
                assert (await client.get(path)).status_code == 404


async def test_session_expiry_and_logout_revoke_old_cookies(signed_web, clock, page_token, web_login):
    _, client, headers = signed_web
    old = client.cookies.get(COOKIE)
    logout = await client.post("/logout", data={"csrf": headers["X-CSRF-Token"]})
    assert logout.status_code == 303 and COOKIE not in client.cookies
    assert (await client.get("/api/settings", headers={"Cookie": f"{COOKIE}={old}"})).status_code == 401
    assert (await web_login(client)).status_code == 303
    clock.advance(SESSION_SECONDS)
    assert (await client.get("/api/settings")).status_code == 401
    assert (await client.get("/")).headers["location"] == "/login"


async def test_session_cookies_have_security_attributes_and_secure_on_https(web, web_login):
    app, client = web
    login = await web_login(client)
    cookie = login.headers["Set-Cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "max-age=28800" in cookie
    assert "; secure" not in cookie
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://testserver") as secure:
        login = await web_login(secure)
        assert "; secure" in login.headers["Set-Cookie"].lower()


async def test_credential_writer_preserves_existing_data_and_refuses_overwrite(tmp_path):
    path = tmp_path / ".env"
    original = b"# keep this\r\nDEVICE_BASE_URL=http://127.0.0.1:8001\r\n"
    path.write_bytes(original)
    write_env(path, {"WEB_USERNAME": "panel-test"})
    saved = path.read_bytes()
    assert saved == original + b"WEB_USERNAME=panel-test\r\n"
    with pytest.raises(ValueError, match="korundu"):
        write_env(path, {"WEB_USERNAME": "different"})
    assert path.read_bytes() == saved
