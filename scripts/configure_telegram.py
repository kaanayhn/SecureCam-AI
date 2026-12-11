import argparse
import asyncio
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw

from app.config import TelegramSettings
from app.database.models import NotificationStatus
from app.telegram.sender import BotReply, TelegramAPI, TelegramSender
from scripts.create_web_credentials import write_env

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


@dataclass(frozen=True)
class Candidate:
    label: str
    chat_id: int = field(repr=False)
    user_id: int = field(repr=False)


def require_token(settings: TelegramSettings) -> None:
    if not settings.valid_bot_token:
        raise ValueError("Yerel .env içinde geçerli TELEGRAM_BOT_TOKEN alanını doldurun.")


def safe_label(value: object) -> str:
    return "".join(char for char in value if char.isprintable())[:80] if isinstance(value, str) else ""


def private_candidates(updates: list, bot_username: str) -> list[Candidate]:
    candidates = {}
    for item in updates:
        if not isinstance(item, dict) or not isinstance(message := item.get("message"), dict):
            continue
        chat, user, text = message.get("chat"), message.get("from"), message.get("text")
        if not isinstance(chat, dict) or not isinstance(user, dict) or not isinstance(text, str):
            continue
        words = text.split(maxsplit=1)
        if not words or words[0].lower() not in ("/start", f"/start@{bot_username.lower()}"):
            continue
        chat_id, user_id = chat.get("id"), user.get("id")
        if (
            chat.get("type") != "private" or user.get("is_bot") is not False
            or type(chat_id) is not int or type(user_id) is not int
            or chat_id != user_id or not 0 < chat_id < 2**52
            or message.get("forward_origin") is not None
        ):
            continue
        name = " ".join(filter(None, (safe_label(user.get("first_name")), safe_label(user.get("last_name")))))
        username = safe_label(user.get("username"))
        label = f"{name} (@{username})" if username else (name or "Kullanıcı adı görünmüyor")
        candidates[chat_id] = Candidate(label, chat_id, user_id)
    return list(candidates.values())


def require_result(reply: BotReply, method: str):
    if reply.accepted:
        return reply.result
    if reply.status == 409 and method == "getUpdates":
        raise ValueError("Telegram 409 döndürdü. Webhook veya başka polling işlemi çakışıyor.")
    detail = f"HTTP {reply.status}" if reply.status is not None else "ağ hatası veya zaman aşımı"
    raise ValueError(f"Telegram {method} doğrulanamadı ({detail}).")


async def discover(settings: TelegramSettings) -> tuple[str, list[Candidate]]:
    require_token(settings)
    api = TelegramAPI(settings.token)
    try:
        bot = require_result(await api.request("getMe"), "getMe")
        if not isinstance(bot, dict) or bot.get("is_bot") is not True:
            raise ValueError("Telegram bot kimliği doğrulanamadı.")
        username = safe_label(bot.get("username"))
        if not username:
            raise ValueError("Telegram bot kullanıcı adı doğrulanamadı.")
        updates = require_result(await api.request("getUpdates", {"timeout": 0}), "getUpdates")
        if not isinstance(updates, list):
            raise ValueError("Telegram güncelleme yanıtı geçersiz.")
        return f"{safe_label(bot.get('first_name'))} (@{username})", private_candidates(updates, username)
    finally:
        await api.aclose()


def confirm_candidate(candidates: list[Candidate], *, prompt=input) -> Candidate | None:
    if not candidates:
        return None
    try:
        number = int(prompt("Onaylamak istediğiniz aday numarası (iptal için Enter): "))
    except ValueError:
        return None
    if not 1 <= number <= len(candidates):
        return None
    candidate = candidates[number - 1]
    if sum(other.label == candidate.label for other in candidates) != 1:
        raise ValueError("Adaylar ayırt edilemiyor. Telegram kullanıcı adınızı belirleyip tekrar /start gönderin.")
    if prompt(f"{candidate.label} için kaydetmek üzere EVET yazın: ").strip() != "EVET":
        return None
    return candidate


def save_candidate(path: Path, candidate: Candidate, *, original: bytes) -> None:
    write_env(path, {"TELEGRAM_CHAT_ID": str(candidate.chat_id), "TELEGRAM_USER_ID": str(candidate.user_id)},
              expected_content=original)


async def send_tests(settings: TelegramSettings) -> tuple[NotificationStatus, NotificationStatus]:
    require_token(settings)
    if not settings.private_destination:
        raise ValueError("Önce özel sohbet alıcısını doğrulayın ve .env içine kaydedin.")
    image = Image.new("RGB", (480, 270), (15, 28, 49))
    ImageDraw.Draw(image).text((30, 115), "SecureCam AI  /  SYNTHETIC TEST", fill="white")
    output = BytesIO()
    image.save(output, format="JPEG")
    sender = TelegramSender(settings)
    try:
        message = await sender.send_message("SecureCam AI — Telegram bağlantı testi başarılı.")
        photo = await sender.send_jpeg("SecureCam AI — Fotoğraf gönderim testi.", output.getvalue())
        return message, photo
    finally:
        await sender.aclose()


def main() -> int:
    parser = argparse.ArgumentParser(description="Tek seferlik Telegram alıcı kurulumu veya teslimat testi")
    parser.add_argument("operation", choices=("discover", "configure", "test"))
    args = parser.parse_args()
    try:
        settings = TelegramSettings.from_file(ENV_FILE)
        require_token(settings)
        if args.operation == "test":
            message, photo = asyncio.run(send_tests(settings))
            print(f"Test mesajı {message.value}. Sentetik JPEG {photo.value}.")
            return 0 if message == photo == NotificationStatus.SENT else 1
        original = ENV_FILE.read_bytes()
        settings = TelegramSettings.from_file(ENV_FILE)
        bot, candidates = asyncio.run(discover(settings))
        print(f"Bot doğrulandı. {bot}")
        if not candidates:
            print("Özel /start kaydı bulunamadı. Botunuza /start gönderip tekrar deneyin.")
            return 1
        for index, candidate in enumerate(candidates, start=1):
            print(f"{index}. {candidate.label}")
        if args.operation == "configure":
            selected = confirm_candidate(candidates)
            if selected is None:
                print("Alıcı onaylanmadı.")
                return 1
            save_candidate(ENV_FILE, selected, original=original)
            print("Onaylanan alıcı yerel .env dosyasına kaydedildi.")
    except (OSError, ValueError, EOFError) as exc:
        print(str(exc) if isinstance(exc, ValueError) else "Telegram kurulumu tamamlanamadı.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
