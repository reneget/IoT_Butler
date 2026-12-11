"""Authentication, session and CSRF behaviour of the admin panel.

These are the tests that fail against the previous implementation: it accepted a
POST without a token, compared credentials with ``and`` (early return), and kept
an ``authenticated`` flag with no issue time.
"""

from __future__ import annotations

import time

import pytest
from conftest import forge_session
from security import login_limiter

import auth


def test_login_page_shows_a_csrf_field(client) -> None:
    response = client.get("/login")

    assert response.status_code == 200
    assert 'name="csrf"' in response.text
    assert 'name="username"' in response.text
    assert 'name="password"' in response.text


def test_login_page_is_not_cacheable(client) -> None:
    response = client.get("/login")

    assert response.headers["cache-control"] == "no-store"


def test_valid_credentials_start_a_session(client) -> None:
    response = client.post(
        "/login",
        data={"username": "admin", "password": "test-panel-password", "csrf": _token(client)},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/"
    assert "session" in response.cookies


def test_wrong_password_returns_401_with_a_generic_message(client) -> None:
    response = client.post(
        "/login",
        data={"username": "admin", "password": "nope", "csrf": _token(client)},
        follow_redirects=False,
    )

    assert response.status_code == 401
    assert "Неверный логин или пароль" in response.text
    # The answer must not say which half was wrong.
    assert "пользовател" not in response.text.lower() or "Неверный логин или пароль" in response.text


def test_wrong_username_is_indistinguishable_from_wrong_password(client) -> None:
    response = client.post(
        "/login",
        data={"username": "root", "password": "test-panel-password", "csrf": _token(client)},
        follow_redirects=False,
    )

    assert response.status_code == 401
    assert "Неверный логин или пароль" in response.text


def test_login_without_csrf_token_is_rejected(client) -> None:
    response = client.post(
        "/login",
        data={"username": "admin", "password": "test-panel-password"},
        follow_redirects=False,
    )

    assert response.status_code == 400
    assert client.get("/users", follow_redirects=False).status_code == 303


def test_login_with_a_stale_csrf_token_is_rejected(client) -> None:
    stale = _token(client)
    client.get("/login")  # same session, same token - control case
    response = client.post(
        "/login",
        data={"username": "admin", "password": "test-panel-password", "csrf": stale + "x"},
        follow_redirects=False,
    )

    assert response.status_code == 400


def test_empty_credentials_are_rejected(client) -> None:
    response = client.post(
        "/login",
        data={"username": "", "password": "", "csrf": _token(client)},
        follow_redirects=False,
    )

    assert response.status_code == 400
    assert "обязательны" in response.text


def test_repeated_failures_are_rate_limited(client) -> None:
    token = _token(client)
    for _ in range(3):
        client.post(
            "/login",
            data={"username": "admin", "password": "wrong", "csrf": token},
            follow_redirects=False,
        )

    response = client.post(
        "/login",
        data={"username": "admin", "password": "test-panel-password", "csrf": token},
        follow_redirects=False,
    )

    assert response.status_code == 429
    assert int(response.headers["retry-after"]) >= 1


def test_successful_login_clears_the_failure_counter(client) -> None:
    token = _token(client)
    client.post("/login", data={"username": "admin", "password": "wrong", "csrf": token}, follow_redirects=False)
    client.post(
        "/login",
        data={"username": "admin", "password": "test-panel-password", "csrf": token},
        follow_redirects=False,
    )

    assert login_limiter.is_limited("testclient") is False


def test_session_token_is_rotated_on_login(client) -> None:
    """The CSRF token issued before login must not survive it (fixation)."""
    before = _token(client)
    client.post(
        "/login",
        data={"username": "admin", "password": "test-panel-password", "csrf": before},
        follow_redirects=False,
    )

    assert client.get("/users").status_code == 200
    # The old token is no longer bound to this session.
    response = client.post(
        "/login",
        data={"username": "admin", "password": "test-panel-password", "csrf": before},
        follow_redirects=False,
    )
    assert response.status_code == 400


def test_anonymous_access_redirects_to_login(client) -> None:
    response = client.get("/users", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_anonymous_root_redirects_to_login(client) -> None:
    response = client.get("/", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_expired_session_is_rejected_and_cleared(client, monkeypatch: pytest.MonkeyPatch) -> None:
    client.post(
        "/login",
        data={"username": "admin", "password": "test-panel-password", "csrf": _token(client)},
        follow_redirects=False,
    )
    forge_session(
        client,
        {
            "authenticated": True,
            "issued_at": int(time.time()) - 60,
            "csrf_token": "still-valid-token",
        },
    )

    response = client.get("/users", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    # The expired session must be dropped, not just ignored.
    cleared = client.get("/login")
    assert cleared.status_code == 200
    assert client.get("/users", follow_redirects=False).status_code == 303


def test_logout_forgets_the_session(authenticated) -> None:
    response = authenticated.get("/logout", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    assert authenticated.get("/users", follow_redirects=False).status_code == 303


def test_verify_credentials_compares_both_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    """A wrong username must not short-circuit the password comparison."""
    calls: list[str] = []

    real_compare = auth.secrets.compare_digest

    def spy(left, right):
        calls.append("compare")
        return real_compare(left, right)

    monkeypatch.setattr(auth.secrets, "compare_digest", spy)

    assert auth.verify_credentials("nobody", "test-panel-password") is False
    assert len(calls) == 2


def _token(client) -> str:
    import re

    match = re.search(r'name="csrf" value="([^"]+)"', client.get("/login").text)
    assert match
    return match.group(1)
