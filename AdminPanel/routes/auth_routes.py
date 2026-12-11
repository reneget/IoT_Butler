"""Login, logout and the login form."""

from __future__ import annotations

from fastapi import APIRouter, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from log.config import logger
from security import login_limiter, rate_limited_response

from auth import csrf_token_is_valid, end_session, get_csrf_token, start_session, verify_credentials

router: APIRouter = APIRouter()
templates: Jinja2Templates = Jinja2Templates(directory="templates")

GENERIC_LOGIN_ERROR = "Неверный логин или пароль"


def client_key(request: Request) -> str:
    """Rate-limit key: the client address as seen behind the proxy."""
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.get("/login", response_model=None)
async def login_page(request: Request) -> HTMLResponse | RedirectResponse:
    """Render the login form, or go to the panel when already signed in."""
    if request.session.get("authenticated"):
        return RedirectResponse(url="/", status_code=303)
    return templates.TemplateResponse(request, "login.html", {"csrf": get_csrf_token(request)})


@router.post("/login", response_model=None)
async def login(
    request: Request,
    username: str = Form(""),
    password: str = Form(""),
    csrf: str = Form(""),
) -> HTMLResponse | RedirectResponse:
    """Verify credentials and start a session.

    The password is used verbatim: stripping it would silently break a password
    that starts or ends with a space. Failures are throttled per client and never
    say whether the username or the password was wrong.
    """
    key = client_key(request)
    if login_limiter.is_limited(key):
        logger.warning("Login throttled for {}", key)
        return rate_limited_response(login_limiter.retry_after(key))

    if not csrf_token_is_valid(request, csrf):
        logger.warning("Login rejected: missing or stale CSRF token")
        return templates.TemplateResponse(
            request,
            "login.html",
            {"error": "Сессия истекла, отправьте форму ещё раз", "csrf": get_csrf_token(request)},
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if not username or not password:
        login_limiter.record_failure(key)
        return templates.TemplateResponse(
            request,
            "login.html",
            {"error": "Логин и пароль обязательны", "csrf": get_csrf_token(request)},
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if not verify_credentials(username, password):
        login_limiter.record_failure(key)
        logger.warning("Login failed for user {!r} from {}", username, key)
        return templates.TemplateResponse(
            request,
            "login.html",
            {"error": GENERIC_LOGIN_ERROR, "csrf": get_csrf_token(request)},
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    login_limiter.record_success(key)
    start_session(request)
    logger.info("Admin logged in from {}", key)
    return RedirectResponse(url="/", status_code=303)


@router.get("/logout")
async def logout(request: Request) -> RedirectResponse:
    """Drop the session and return to the login page."""
    end_session(request)
    return RedirectResponse(url="/login", status_code=303)
