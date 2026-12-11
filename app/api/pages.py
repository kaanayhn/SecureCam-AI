import asyncio
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.api.auth import current_session, delete_session_cookie, set_session_cookie
from app.security.auth import ATTEMPT_SECONDS, COOKIE
from app.security.csrf import require_token

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = Jinja2Templates(directory=ROOT / "templates")
router = APIRouter()


def page(request, name, *, session=None, title=None, status=200, **context):
    return TEMPLATES.TemplateResponse(
        request, f"{name}.html",
        {"page": name, "title": title, "session": session, "demo": request.app.state.demo,
         "webcam_demo": request.app.state.webcam_demo,
         "webcam_real_telegram": request.app.state.webcam_real_telegram, **context},
        status_code=status,
    )


def login_response(request: Request, *, session=None, error=None, status=200):
    return page(request, "login", session=session, title="Giriş", status=status, error=error)


@router.get("/login")
async def login_page(request: Request):
    auth = request.app.state.web_auth
    if not auth or not auth.configured:
        return login_response(request, error="Panel erişimi için web kimlik bilgilerini yapılandırın.", status=503)
    session = current_session(request)
    if session and session.authenticated:
        return RedirectResponse("/", 303)
    if session:
        return login_response(request, session=session)
    try:
        cookie, session = auth.issue(authenticated=False)
    except OverflowError:
        return login_response(request, error="Oturum sınırına ulaşıldı. Daha sonra tekrar deneyin.", status=429)
    response = login_response(request, session=session)
    set_session_cookie(request, response, cookie, session)
    return response


@router.post("/login")
async def login(request: Request):
    auth = request.app.state.web_auth
    if not auth or not auth.configured:
        return login_response(request, error="Panel erişimi için web kimlik bilgilerini yapılandırın.", status=503)
    session = current_session(request)
    async with request.form(max_files=0, max_fields=3, max_part_size=4096) as form:
        token = form.get("csrf")
        require_token(session, token if isinstance(token, str) else None)
        username, password = form.get("username"), form.get("password")
        peer = request.client.host if request.client else "unknown"
        if not auth.allow_attempt(peer):
            response = login_response(request, session=session, error="Çok fazla deneme. Birkaç dakika sonra tekrar deneyin.", status=429)
            response.headers["Retry-After"] = str(ATTEMPT_SECONDS)
            return response
        async with request.app.state.password_slots:
            valid = isinstance(username, str) and isinstance(password, str) and await asyncio.to_thread(
                auth.verify, username, password,
            )
    if not valid:
        return login_response(request, session=session, error="Kullanıcı adı veya parola hatalı.", status=401)
    old_cookie = request.cookies.get(COOKIE)
    if auth.session(old_cookie) is not session:
        raise HTTPException(403, "Giriş oturumu sona erdi. Sayfayı yenileyin.")
    auth.clear_attempts(peer)
    cookie, authenticated = auth.issue(authenticated=True, previous=old_cookie)
    response = RedirectResponse("/", 303)
    set_session_cookie(request, response, cookie, authenticated)
    return response


@router.post("/logout")
async def logout(request: Request):
    session = current_session(request)
    if not session or not session.authenticated:
        raise HTTPException(401, "Bu işlem için giriş yapın.")
    async with request.form(max_files=0, max_fields=1, max_part_size=4096) as form:
        token = form.get("csrf")
        require_token(session, token if isinstance(token, str) else None)
    request.app.state.web_auth.revoke(request.cookies.get(COOKIE))
    response = RedirectResponse("/login", 303)
    delete_session_cookie(request, response)
    return response


def protected_page(request, name, title):
    session = current_session(request)
    if not session or not session.authenticated:
        return RedirectResponse("/login", 303)
    return page(request, name, title=title, session=session)


@router.get("/")
async def overview(request: Request):
    return protected_page(request, "dashboard", "Genel bakış")


@router.get("/events")
async def events(request: Request):
    return protected_page(request, "events", "Olay geçmişi")


@router.get("/zone")
async def zone(request: Request):
    return protected_page(request, "zone", "Güvenlik bölgesi")


@router.get("/settings")
async def settings(request: Request):
    return protected_page(request, "settings", "Sistem ayarları")
