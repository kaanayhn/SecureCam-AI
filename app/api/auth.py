from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request

from app.security.auth import COOKIE, LOGIN_SECONDS, SESSION_SECONDS, Session
from app.security.csrf import require_token


def current_session(request: Request) -> Session | None:
    auth = request.app.state.web_auth
    return auth.session(request.cookies.get(COOKIE)) if auth else None


def require_session(request: Request) -> Session:
    session = current_session(request)
    if not session or not session.authenticated:
        raise HTTPException(401, "Bu işlem için giriş yapın.")
    return session


def require_csrf(
    session: Annotated[Session, Depends(require_session)],
    supplied: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
) -> None:
    require_token(session, supplied)


def set_session_cookie(request: Request, response, cookie: str, session: Session) -> None:
    response.set_cookie(
        COOKIE, cookie, httponly=True, samesite="lax", secure=request.url.scheme == "https",
        max_age=SESSION_SECONDS if session.authenticated else LOGIN_SECONDS,
    )


def delete_session_cookie(request: Request, response) -> None:
    response.delete_cookie(COOKIE, httponly=True, samesite="lax", secure=request.url.scheme == "https")
