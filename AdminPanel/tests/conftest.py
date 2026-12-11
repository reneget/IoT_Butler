"""Fixtures for the AdminPanel tests.

The panel is exercised through ``TestClient`` against a fake DataBase API, so the
tests describe what an administrator sees: the login form, redirects, the CSRF
rejection and the rendered user table.
"""

from __future__ import annotations

import base64
import json
import os
import re
import tempfile
from typing import Any

import pytest

os.environ.setdefault("ADMIN_USERNAME", "admin")
os.environ.setdefault("ADMIN_PASSWORD", "test-panel-password")
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough-1234567890")
os.environ.setdefault("API_BASE_URL", "http://database:8000")
os.environ.setdefault("LOG_FILE", os.path.join(tempfile.gettempdir(), "iot-butler-tests", "adminpanel.log"))
os.environ.setdefault("LOG_LEVEL", "WARNING")
os.environ.setdefault("MAX_LOGIN_ATTEMPTS", "3")
os.environ.setdefault("LOGIN_WINDOW_S", "300")

import main
from fastapi.testclient import TestClient

from routes import user_routes
from shared.api_client import APIError

USERNAME = os.environ["ADMIN_USERNAME"]
PASSWORD = os.environ["ADMIN_PASSWORD"]


class FakeAPI:
    """Stand-in for ``shared.api_client.APIClient``."""

    def __init__(self) -> None:
        self.users: list[dict[str, Any]] = [
            {
                "id": 1,
                "user_id": 111,
                "tag": "alice",
                "devices": [],
                "device_counter": 0,
                "active": True,
                "create_time": "2026-01-02T03:04:05",
            },
            {
                "id": 2,
                "user_id": 222,
                "tag": None,
                "devices": [],
                "device_counter": 0,
                "active": False,
                "create_time": "2026-02-03T04:05:06",
            },
        ]
        self.updates: list[tuple[int, dict]] = []
        self.fail_with: APIError | None = None

    async def __aenter__(self) -> FakeAPI:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        return None

    async def get_all_users(self, limit: int = 50, offset: int = 0) -> list[dict]:
        if self.fail_with is not None:
            raise self.fail_with
        return self.users[offset : offset + limit]

    async def update_user(self, user_id: int, user_data: dict) -> dict:
        if self.fail_with is not None:
            raise self.fail_with
        self.updates.append((user_id, user_data))
        for user in self.users:
            if user["user_id"] == user_id:
                user.update(user_data)
                return user
        raise APIError("user not found", status_code=404)

    async def health(self) -> dict:
        if self.fail_with is not None:
            raise self.fail_with
        return {"status": "ok", "database": "up"}


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> FakeAPI:
    """Replace the API client in every module that builds one."""
    fake = FakeAPI()
    monkeypatch.setattr(user_routes, "api_client", lambda: fake)
    monkeypatch.setattr(main, "api_client", lambda: fake)
    return fake


@pytest.fixture
def client(api: FakeAPI) -> TestClient:
    """Unauthenticated client with the fake API wired in."""
    from security import login_limiter

    login_limiter.reset()
    with TestClient(main.app) as test_client:
        yield test_client


def csrf_token(client: TestClient) -> str:
    """Read the CSRF token from the login form."""
    response = client.get("/login")
    match = re.search(r'name="csrf" value="([^"]+)"', response.text)
    assert match, "login form has no CSRF field"
    return match.group(1)


def login(client: TestClient, username: str = USERNAME, password: str = PASSWORD) -> Any:
    """Sign in through the real form endpoint."""
    return client.post(
        "/login",
        data={"username": username, "password": password, "csrf": csrf_token(client)},
        follow_redirects=False,
    )


@pytest.fixture
def authenticated(client: TestClient) -> TestClient:
    """A client with a live admin session."""
    response = login(client)
    assert response.status_code == 303, response.text
    return client


def forge_session(client: TestClient, data: dict[str, Any]) -> None:
    """Write ``data`` into the signed session cookie of ``client``.

    Starlette's ``SessionMiddleware`` stores base64(JSON) signed with
    ``itsdangerous.TimestampSigner`` (salt ``cookie-session``); forging it lets a
    test age a session without adding a test-only endpoint to the application.
    """
    from itsdangerous import TimestampSigner

    from configurations import main_config

    payload = base64.b64encode(json.dumps(data, separators=(",", ":")).encode("utf-8"))
    value = TimestampSigner(str(main_config.auth.secret_key), salt="cookie-session").sign(payload)
    client.cookies.set("session", value.decode("ascii"))
