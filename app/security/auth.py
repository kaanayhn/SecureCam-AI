import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass, field
from os import getenv
from time import monotonic

COOKIE = "securecam_session"
SESSION_SECONDS = 8 * 60 * 60
LOGIN_SECONDS = 15 * 60
ATTEMPT_SECONDS = 5 * 60
MAX_FAILURES = 5
MAX_SESSIONS = 512
MAX_CLIENTS = 512
USERNAME = re.compile(r"[A-Za-z0-9_.@-]{1,64}")
PASSWORD_HASH = re.compile(r"scrypt-v1\$([a-f0-9]{32})\$([a-f0-9]{64})")


def _derive(password: bytes, salt: bytes) -> bytes:
    return hashlib.scrypt(password, salt=salt, n=2**17, r=8, p=1, dklen=32, maxmem=160 * 1024**2)


def hash_password(password: str) -> str:
    password_bytes = password.encode("utf-8")
    if len(password) < 12 or len(password_bytes) > 1024:
        raise ValueError("Parola en az 12 karakter ve en fazla 1024 bayt olmalıdır.")
    salt = secrets.token_bytes(16)
    return f"scrypt-v1${salt.hex()}${_derive(password_bytes, salt).hex()}"


@dataclass(frozen=True)
class WebCredentials:
    username: str = ""
    password_hash: str = field(default="", repr=False)
    secret: str = field(default="", repr=False)

    @classmethod
    def from_env(cls) -> "WebCredentials":
        return cls(getenv("WEB_USERNAME", ""), getenv("WEB_PASSWORD_HASH", ""), getenv("SESSION_SECRET", ""))


@dataclass(frozen=True)
class Session:
    csrf: str
    expires: float
    authenticated: bool


class WebAuth:
    def __init__(self, credentials: WebCredentials, *, clock=monotonic):
        self._username = credentials.username.encode()
        self._password = PASSWORD_HASH.fullmatch(credentials.password_hash)
        self._secret = credentials.secret.encode()
        self.configured = bool(
            USERNAME.fullmatch(credentials.username) and self._password and len(self._secret) >= 32
        )
        self.clock = clock
        self._sessions: dict[bytes, Session] = {}
        self._attempts: dict[str, list[float]] = {}

    def _key(self, cookie: str) -> bytes:
        return hmac.digest(self._secret, cookie.encode(), "sha256")

    def session(self, cookie: str | None) -> Session | None:
        if not self.configured or not cookie or len(cookie) != 43:
            return None
        key = self._key(cookie)
        session = self._sessions.get(key)
        if session is not None and session.expires <= self.clock():
            del self._sessions[key]
            return None
        return session

    def issue(self, *, authenticated: bool, previous: str | None = None) -> tuple[str, Session]:
        self.revoke(previous)
        now = self.clock()
        self._sessions = {key: value for key, value in self._sessions.items() if value.expires > now}
        if len(self._sessions) >= MAX_SESSIONS:
            raise OverflowError("Session capacity exceeded")
        cookie = secrets.token_urlsafe(32)
        session = Session(secrets.token_urlsafe(32), now + (SESSION_SECONDS if authenticated else LOGIN_SECONDS), authenticated)
        self._sessions[self._key(cookie)] = session
        return cookie, session

    def revoke(self, cookie: str | None) -> None:
        if cookie and len(cookie) == 43:
            self._sessions.pop(self._key(cookie), None)

    def allow_attempt(self, peer: str) -> bool:
        now = self.clock()
        first = now - ATTEMPT_SECONDS
        self._attempts = {
            key: [t for t in times if t > first]
            for key, times in self._attempts.items() if times[-1] > first
        }
        if peer not in self._attempts and len(self._attempts) >= MAX_CLIENTS:
            return False
        attempts = self._attempts.setdefault(peer, [])
        if len(attempts) >= MAX_FAILURES:
            return False
        attempts.append(now)
        return True

    def clear_attempts(self, peer: str) -> None:
        self._attempts.pop(peer, None)

    def verify(self, username: str, password: str) -> bool:
        if not self.configured or self._password is None:
            return False
        candidate = password.encode("utf-8")
        if len(candidate) > 1024 or len(username) > 64:
            return False
        salt, expected = (bytes.fromhex(value) for value in self._password.groups())
        correct_user = hmac.compare_digest(self._username, username.encode())
        correct_password = hmac.compare_digest(expected, _derive(candidate, salt))
        return correct_user & correct_password
