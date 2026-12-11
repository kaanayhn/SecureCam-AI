import logging
from unittest.mock import Mock

import httpx
import pytest

from app.config import TelegramSettings
from app.database.models import NotificationStatus
from app.telegram.sender import TelegramSender

pytestmark = pytest.mark.anyio


async def test_telegram_builds_multipart_validates_ok_and_does_not_log_credentials(new_violation, test_jpeg, caplog):
    credentials = TelegramSettings(token="fake-token", chat_id="fake-chat")
    event = new_violation()

    async def receive(request):
        assert request.method == "POST"
        assert str(request.url) == "https://api.telegram.org/botfake-token/sendPhoto"
        assert request.headers["Content-Type"].startswith("multipart/form-data")
        body = await request.aread()
        assert b'name="chat_id"' in body and b"fake-chat" in body
        assert f'{event.event_id}.jpg'.encode() in body and test_jpeg in body
        assert b"AI_ACTIVE" in body and b"UTC" in body
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 12}})

    sender = TelegramSender(credentials, transport=httpx.MockTransport(receive))
    try:
        with caplog.at_level(logging.DEBUG):
            assert await sender.send_photo(event, test_jpeg) == NotificationStatus.SENT
        assert credentials.token not in caplog.text and credentials.chat_id not in caplog.text
    finally:
        await sender.aclose()


@pytest.mark.parametrize(("reply", "expected"), [
    (httpx.Response(200, json={"ok": False}), NotificationStatus.FAILED),
    (httpx.Response(429, json={"ok": False}), NotificationStatus.FAILED),
    (httpx.Response(200, content=b"invalid JSON"), NotificationStatus.UNKNOWN),
    (httpx.Response(200, json={"ok": 1}), NotificationStatus.UNKNOWN),
    (httpx.Response(200, json={"ok": True, "result": {"message_id": True}}), NotificationStatus.UNKNOWN),
    (httpx.Response(200, json={"ok": True, "result": {}}), NotificationStatus.UNKNOWN),
])
async def test_telegram_response_classification(new_violation, test_jpeg, reply, expected):
    sender = TelegramSender(
        TelegramSettings("fake-token", "fake-chat"), transport=httpx.MockTransport(lambda _: reply)
    )
    try:
        assert await sender.send_photo(new_violation(), test_jpeg) == expected
    finally:
        await sender.aclose()


async def test_telegram_timeout_is_unknown_without_credentials_in_logs(new_violation, test_jpeg, caplog):
    def timeout(request):
        raise httpx.ReadTimeout(f"Timeout at {request.url}", request=request)

    sender = TelegramSender(TelegramSettings("fake-token", "fake-chat"), transport=httpx.MockTransport(timeout))
    try:
        assert await sender.send_photo(new_violation(), test_jpeg) == NotificationStatus.UNKNOWN
        assert "fake-token" not in caplog.text and "fake-chat" not in caplog.text
    finally:
        await sender.aclose()


@pytest.mark.parametrize("credentials", [TelegramSettings(), TelegramSettings("fake-token"), TelegramSettings(chat_id="fake-chat")])
async def test_missing_telegram_settings_prevent_requests(new_violation, test_jpeg, credentials):
    request = Mock()
    sender = TelegramSender(credentials, transport=httpx.MockTransport(request))
    try:
        assert await sender.send_photo(new_violation(), test_jpeg) == NotificationStatus.SKIPPED
        request.assert_not_called()
    finally:
        await sender.aclose()


async def test_telegram_supports_send_message_without_polling():
    async def receive(request):
        assert request.url.path.endswith("/sendMessage")
        assert b"text=test" in await request.aread()
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 13}})

    sender = TelegramSender(TelegramSettings("fake-token", "fake-chat"), transport=httpx.MockTransport(receive))
    try:
        assert await sender.send_message("test") == NotificationStatus.SENT
    finally:
        await sender.aclose()
