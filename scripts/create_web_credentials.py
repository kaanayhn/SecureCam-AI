import argparse
import getpass
import os
import secrets
import warnings
from pathlib import Path
from tempfile import NamedTemporaryFile

from dotenv import dotenv_values

from app.security.auth import USERNAME, hash_password

ROOT = Path(__file__).resolve().parents[1]


def write_env(path: Path, values: dict[str, str], *, expected_content: bytes | None = None) -> None:
    if path.is_symlink():
        raise ValueError(".env sembolik bağlantı üzerinden değiştirilemez.")
    original = path.read_bytes() if path.exists() else None
    if expected_content is not None and original != expected_content:
        raise ValueError(".env işlem sırasında değişti. Yazma işlemi yapılmadı.")
    existing = dotenv_values(path, interpolate=False, encoding="utf-8-sig") if original is not None else {}
    present = [key for key in values if existing.get(key)]
    if present:
        raise ValueError("Mevcut kimlik bilgileri korundu. Yazma işlemi yapılmadı.")

    content = original or b""
    newline = b"\r\n" if b"\r\n" in content else b"\n"
    entries = newline.join(f"{key}={value}".encode("utf-8") for key, value in values.items())
    prefix = content + newline if content and not content.endswith(b"\n") else content
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix=".env.", suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(prefix + entries + newline)
            stream.flush()
            os.fsync(stream.fileno())
        if path.is_symlink() or (path.read_bytes() if path.exists() else None) != original:
            raise ValueError(".env işlem sırasında değişti. Yazma işlemi yapılmadı.")
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Yerel SecureCam AI web kimlik bilgileri oluşturur.")
    parser.add_argument("--username", required=True)
    parser.add_argument("--write-env", action="store_true")
    args = parser.parse_args()
    if not USERNAME.fullmatch(args.username):
        parser.error("Kullanıcı adı 1–64 karakter olmalıdır. Harf, sayı ve _.@- kullanılabilir.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            password = getpass.getpass("Parola: ")
            confirmation = getpass.getpass("Parola tekrar: ")
        if password != confirmation:
            raise ValueError("Parolalar eşleşmiyor.")
        values = {
            "WEB_USERNAME": args.username,
            "WEB_PASSWORD_HASH": hash_password(password),
            "SESSION_SECRET": secrets.token_urlsafe(48),
        }
        if args.write_env:
            write_env(ROOT / ".env", values)
            print("Web kimlik bilgileri .env dosyasına yazıldı.")
        else:
            for name, value in values.items():
                print(f"{name}={value}")
    except (ValueError, OSError, EOFError, getpass.GetPassWarning) as exc:
        parser.exit(1, f"Kimlik bilgileri oluşturulamadı: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
