import pytest

pytestmark = pytest.mark.anyio


async def test_pages_assets_and_security_headers(signed_web, web_account, device_key):
    _, client, _ = signed_web
    credentials, phrase = web_account
    for path, title in (
        ("/", "Genel bakış"), ("/events", "Olay geçmişi"), ("/zone", "Güvenlik bölgesi"),
        ("/settings", "Sistem ayarları"),
    ):
        page = await client.get(path)
        assert page.status_code == 200 and title in page.text
        assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
        assert page.headers["cache-control"] == "no-store"
        assert all(value not in page.text for value in (credentials.password_hash, credentials.secret, phrase, device_key))
    for path in ("/static/css/app.css", "/static/js/dashboard.js", "/static/js/zone.js", "/static/js/settings.js", "/static/js/events.js"):
        assert (await client.get(path)).status_code == 200
    settings = await client.get("/api/settings")
    assert all(value not in settings.text for value in (credentials.password_hash, credentials.secret, phrase, device_key))
