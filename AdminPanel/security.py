"""HTTP hardening for the admin panel: headers and login throttling."""

from __future__ import annotations

import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from configurations import main_config


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add the response headers a browser needs to contain an XSS.

    ``script-src 'self'`` works because the templates no longer use inline event
    handlers; styles stay inline, hence ``style-src 'self' 'unsafe-inline'``.
    """

    CONTENT_SECURITY_POLICY = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "connect-src 'self'; "
        "form-action 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "object-src 'none'"
    )

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        headers = response.headers
        headers.setdefault("Content-Security-Policy", self.CONTENT_SECURITY_POLICY)
        headers.setdefault("X-Content-Type-Options", "nosniff")
        headers.setdefault("X-Frame-Options", "DENY")
        headers.setdefault("Referrer-Policy", "no-referrer")
        headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        if not request.url.path.startswith("/static"):
            headers.setdefault("Cache-Control", "no-store")
        if main_config.auth.cookie_secure:
            headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response


class LoginRateLimiter:
    """Sliding-window limiter for the login endpoint.

    State lives in this process. That is enough for the single-container
    deployment this compose file describes; a multi-replica setup needs a shared
    store (Redis) and the same interface.
    """

    def __init__(self, max_attempts: int, window_s: int) -> None:
        self.max_attempts = max_attempts
        self.window_s = window_s
        self._attempts: dict[str, deque[float]] = defaultdict(deque)

    def reset(self) -> None:
        """Drop every recorded attempt (tests and password rotation)."""
        self._attempts.clear()

    def _recent(self, key: str, now: float) -> deque[float]:
        attempts = self._attempts[key]
        while attempts and now - attempts[0] > self.window_s:
            attempts.popleft()
        return attempts

    def is_limited(self, key: str) -> bool:
        """Return ``True`` when ``key`` exhausted its attempts."""
        now = time.monotonic()
        return len(self._recent(key, now)) >= self.max_attempts

    def retry_after(self, key: str) -> int:
        """Seconds until the oldest attempt leaves the window."""
        now = time.monotonic()
        attempts = self._recent(key, now)
        if not attempts:
            return 0
        return max(0, int(self.window_s - (now - attempts[0])) + 1)

    def record_failure(self, key: str) -> None:
        """Count one failed attempt."""
        self._recent(key, time.monotonic()).append(time.monotonic())

    def record_success(self, key: str) -> None:
        """Clear the counter after a successful login."""
        self._attempts.pop(key, None)


login_limiter = LoginRateLimiter(
    max_attempts=main_config.auth.max_login_attempts,
    window_s=main_config.auth.login_window_s,
)


def rate_limited_response(retry_after: int) -> JSONResponse:
    """429 answer with a ``Retry-After`` header."""
    return JSONResponse(
        status_code=429,
        content={"detail": "too many login attempts, try again later"},
        headers={"Retry-After": str(max(1, retry_after))},
    )


__all__ = ["LoginRateLimiter", "SecurityHeadersMiddleware", "login_limiter", "rate_limited_response"]
