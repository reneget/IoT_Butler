"""Authentication, session policy and CSRF tokens.

Fixes in this module, compared with the previous version:

* ``verify_credentials`` compared the username with ``and``, so a wrong username
  returned before the password comparison and leaked a timing signal. Both are
  compared now, always, with :func:`secrets.compare_digest`.
* Credentials were lower-cased/ASCII-checked and ``.strip()``-ed by the caller,
  which silently changed valid passwords and rejected non-Latin ones.
* A session was a single ``authenticated: True`` flag with no issue time: it could
  not be expired server-side. It now carries ``issued_at`` and is re-issued on
  login (session fixation).
* There was no CSRF protection at all, so any page could POST
  ``/users/update/<id>`` in the admin's browser.
"""

from __future__ import annotations

import secrets
import time
from collections.abc import Awaitable, Callable
from functools import wraps
from typing import Any

from fastapi import Request
from log.config import logger
from starlette.responses import RedirectResponse

from configurations import main_config

SESSION_AUTH_KEY = "authenticated"
SESSION_ISSUED_KEY = "issued_at"
SESSION_CSRF_KEY = "csrf_token"


def verify_credentials(username: str, password: str) -> bool:
    """Compare the submitted credentials in constant time.

    Args:
        username: Submitted user name.
        password: Submitted password, verbatim.

    Returns:
        ``True`` only when both match the configured values.
    """
    expected_user = main_config.auth.username.encode("utf-8")
    expected_password = main_config.auth.password.encode("utf-8")
    # Both comparisons run unconditionally: no early return on a wrong username.
    user_ok = secrets.compare_digest(username.encode("utf-8"), expected_user)
    password_ok = secrets.compare_digest(password.encode("utf-8"), expected_password)
    return user_ok and password_ok


def start_session(request: Request) -> None:
    """Replace any existing session with a fresh authenticated one.

    Clearing first drops a pre-login (attacker-provided) session id content, which
    is the session-fixation fix for a cookie-backed session.
    """
    request.session.clear()
    request.session[SESSION_AUTH_KEY] = True
    request.session[SESSION_ISSUED_KEY] = int(time.time())
    request.session[SESSION_CSRF_KEY] = secrets.token_urlsafe(32)


def end_session(request: Request) -> None:
    """Forget everything the session held."""
    request.session.clear()


def session_is_fresh(request: Request) -> bool:
    """Return ``True`` when an authenticated session is still within its TTL."""
    if request.session.get(SESSION_AUTH_KEY) is not True:
        return False
    issued_at = request.session.get(SESSION_ISSUED_KEY)
    if not isinstance(issued_at, int):
        return False
    return (time.time() - issued_at) <= main_config.auth.session_max_age_s


def get_csrf_token(request: Request) -> str:
    """Return the session CSRF token, creating it on first use."""
    token = request.session.get(SESSION_CSRF_KEY)
    if not isinstance(token, str) or not token:
        token = secrets.token_urlsafe(32)
        request.session[SESSION_CSRF_KEY] = token
    return token


def csrf_token_is_valid(request: Request, submitted: str | None) -> bool:
    """Compare a submitted token with the one bound to the session."""
    expected = request.session.get(SESSION_CSRF_KEY)
    if not isinstance(expected, str) or not expected or not submitted:
        return False
    return secrets.compare_digest(submitted, expected)


def require_auth(func: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
    """Reject anonymous or expired sessions with a redirect to ``/login``."""

    @wraps(func)
    async def wrapper(request: Request, *args: Any, **kwargs: Any) -> Any:
        if not session_is_fresh(request):
            if request.session.get(SESSION_AUTH_KEY):
                logger.info("Session expired, asking for a new login")
                end_session(request)
            return RedirectResponse(url="/login", status_code=303)
        return await func(request, *args, **kwargs)

    return wrapper


__all__ = [
    "csrf_token_is_valid",
    "end_session",
    "get_csrf_token",
    "require_auth",
    "session_is_fresh",
    "start_session",
    "verify_credentials",
]
