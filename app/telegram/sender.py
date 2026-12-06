import re
from typing import Protocol

import httpx

from app.config import TelegramSettings
from app.database.models import NotificationStatus
from app.detection.contracts import ViolationEvent


class PhotoSender(Protocol):
    @property
    def enabled(self) -> bool: ...

    async def send_photo(self, event: ViolationEvent, jpeg: bytes) -> NotificationStatus: ...


class TelegramSender:
    def __init__(
        self, settings: TelegramSettings, *, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self._settings = settings
        self._transport = transport if transport is not None else httpx.AsyncHTTPTransport(
            verify=True, retries=0, trust_env=False
        )

    @property
    def enabled(self) -> bool:
        return bool(self._settings.token and self._settings.chat_id)

    async def aclose(self) -> None:
        await self._transport.aclose()

    async def send_photo(self, event: ViolationEvent, jpeg: bytes) -> NotificationStatus:
        caption = (
            "SecureCam AI — Güvenlik bölgesi ihlali\n"
            f"Tespit: İnsan\nKişi sayısı: {event.person_count}\nGüven oranı: %{event.confidence * 100:.0f}\n"
            f"Çalışma modu: AI_ACTIVE\nOlay zamanı (UTC): {event.timestamp.isoformat()}"
        )
        return await self._send(
            "sendPhoto", {"caption": caption}, {"photo": (f"{event.event_id}.jpg", jpeg, "image/jpeg")}
        )

    async def send_message(self, text: str) -> NotificationStatus:
        return await self._send("sendMessage", {"text": text})

    async def _send(self, method: str, data: dict, files: dict | None = None) -> NotificationStatus:
        if not self.enabled:
            return NotificationStatus.SKIPPED
        if not re.fullmatch(r"[A-Za-z0-9_:-]+", self._settings.token):
            return NotificationStatus.FAILED
        # The lower-level HTTPX transport avoids AsyncClient's INFO log of
        # the complete Telegram URL, which includes the bot token.
        request = httpx.Request(
            "POST", f"https://api.telegram.org/bot{self._settings.token}/{method}",
            data={"chat_id": self._settings.chat_id, **data}, files=files,
            extensions={"timeout": httpx.Timeout(5.0, connect=3.0).as_dict()},
        )
        try:
            response = await self._transport.handle_async_request(request)
            try:
                if not response.is_success:
                    return NotificationStatus.FAILED
                await response.aread()
                data = response.json()
                if isinstance(data, dict) and data.get("ok") is True:
                    return NotificationStatus.SENT
                if isinstance(data, dict) and data.get("ok") is False:
                    return NotificationStatus.FAILED
                return NotificationStatus.UNKNOWN
            finally:
                await response.aclose()
        except (httpx.RequestError, ValueError):
            # A lost or invalid response does not establish whether Telegram sent the photo.
            return NotificationStatus.UNKNOWN


class FakeTelegram:
    enabled = True

    def __init__(self) -> None:
        self.count = 0

    async def send_photo(self, event: ViolationEvent, jpeg: bytes) -> NotificationStatus:
        self.count += 1
        return NotificationStatus.SENT
