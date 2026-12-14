import asyncio
import re
from dataclasses import dataclass, field
from typing import Protocol

import httpx

from app.config import TelegramSettings
from app.database.models import NotificationStatus
from app.detection.contracts import ViolationEvent


class PhotoSender(Protocol):
    @property
    def enabled(self) -> bool: ...

    async def send_photo(self, event: ViolationEvent, jpeg: bytes) -> NotificationStatus: ...


@dataclass(frozen=True)
class BotReply:
    status: int | None = None
    ok: bool | None = None
    result: object = field(default=None, repr=False)

    @property
    def accepted(self) -> bool:
        return self.status is not None and 200 <= self.status < 300 and self.ok is True

    @property
    def delivery(self) -> NotificationStatus:
        if self.status is not None and (not 200 <= self.status < 300 or self.ok is False):
            return NotificationStatus.FAILED
        if self.accepted and isinstance(self.result, dict):
            message_id = self.result.get("message_id")
            if type(message_id) is int and message_id > 0:
                return NotificationStatus.SENT
        return NotificationStatus.UNKNOWN


class TelegramAPI:
    def __init__(self, token: str, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._token = token
        self._transport = transport if transport is not None else httpx.AsyncHTTPTransport(
            verify=True, retries=0, trust_env=False,
        )

    async def aclose(self) -> None:
        await self._transport.aclose()

    async def request(self, method: str, data: dict | None = None, files: dict | None = None) -> BotReply:
        if not re.fullmatch(r"[A-Za-z0-9_:-]+", self._token):
            return BotReply(status=401)
        request = httpx.Request(
            "POST", f"https://api.telegram.org/bot{self._token}/{method}",
            data=data, files=files,
            extensions={"timeout": httpx.Timeout(5.0, connect=3.0).as_dict()},
        )
        try:
            # AsyncClient logs request URLs at INFO, which would expose the bot token.
            async with asyncio.timeout(8):
                response = await self._transport.handle_async_request(request)
                try:
                    await response.aread()
                    payload = response.json()
                    if isinstance(payload, dict):
                        ok = payload.get("ok")
                        return BotReply(response.status_code, ok if type(ok) is bool else None, payload.get("result"))
                except ValueError:
                    pass
                finally:
                    await response.aclose()
                return BotReply(status=response.status_code)
        except (httpx.RequestError, ValueError, TimeoutError):
            return BotReply()


class TelegramSender:
    def __init__(
        self, settings: TelegramSettings, *, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self._settings = settings
        self._api = TelegramAPI(settings.token, transport=transport)

    @property
    def enabled(self) -> bool:
        return self._settings.valid_bot_token and self._settings.private_destination

    async def aclose(self) -> None:
        await self._api.aclose()

    async def send_photo(self, event: ViolationEvent, jpeg: bytes) -> NotificationStatus:
        caption = (
            "SecureCam AI — Güvenlik bölgesi ihlali\n"
            f"Tespit: İnsan\nKişi sayısı: {event.person_count}\nGüven oranı: %{event.confidence * 100:.0f}\n"
            f"Çalışma modu: AI_ACTIVE\nOlay zamanı (UTC): {event.timestamp.isoformat()}"
        )
        return await self.send_jpeg(caption, jpeg, filename=f"{event.event_id}.jpg")

    async def send_jpeg(self, caption: str, jpeg: bytes, *, filename: str = "test.jpg") -> NotificationStatus:
        return await self._send("sendPhoto", {"caption": caption}, {"photo": (filename, jpeg, "image/jpeg")})

    async def send_message(self, text: str) -> NotificationStatus:
        return await self._send("sendMessage", {"text": text})

    async def _send(self, method: str, data: dict, files: dict | None = None) -> NotificationStatus:
        if not self.enabled:
            return NotificationStatus.SKIPPED
        reply = await self._api.request(method, {"chat_id": self._settings.chat_id, **data}, files)
        return reply.delivery


class FakeTelegram:
    enabled = True

    def __init__(self) -> None:
        self.count = 0

    async def send_photo(self, event: ViolationEvent, jpeg: bytes) -> NotificationStatus:
        self.count += 1
        return NotificationStatus.SENT
