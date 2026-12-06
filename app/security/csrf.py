from hmac import compare_digest

from fastapi import HTTPException

from app.security.auth import Session


def require_token(session: Session | None, supplied: str | None) -> None:
    if session is None or not supplied or not compare_digest(session.csrf.encode(), supplied.encode()):
        raise HTTPException(403, "Güvenlik doğrulaması geçersiz. Sayfayı yenileyin.")
