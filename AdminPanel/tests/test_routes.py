"""User management routes: CSRF, rendering and upstream failure handling."""

from __future__ import annotations

import re

import pytest
from conftest import FakeAPI

from shared.api_client import APIError


def _form_token(client) -> str:
    match = re.search(r'name="csrf" value="([^"]+)"', client.get("/users").text)
    assert match, "users page has no CSRF field"
    return match.group(1)


def test_users_page_lists_users(authenticated) -> None:
    response = authenticated.get("/users")

    assert response.status_code == 200
    assert "alice" in response.text
    assert "111" in response.text
    assert "222" in response.text


def test_users_page_marks_banned_users(authenticated) -> None:
    response = authenticated.get("/users")

    # The second fixture user is inactive, so its checkbox is checked.
    assert response.text.count("checked") >= 1


def test_users_page_reports_an_unreachable_api(authenticated, api: FakeAPI) -> None:
    api.fail_with = APIError("connection refused")

    response = authenticated.get("/users")

    assert response.status_code == 502
    assert "Сервис данных недоступен" in response.text


def test_users_page_reports_an_upstream_status(authenticated, api: FakeAPI) -> None:
    api.fail_with = APIError("boom", status_code=500)

    response = authenticated.get("/users")

    assert response.status_code == 502
    assert "500" in response.text


def test_update_without_csrf_is_rejected(authenticated, api: FakeAPI) -> None:
    response = authenticated.post("/users/update/111", data={"ban": "on"}, follow_redirects=False)

    assert response.status_code == 403
    assert api.updates == []


def test_update_with_a_wrong_csrf_token_is_rejected(authenticated, api: FakeAPI) -> None:
    response = authenticated.post(
        "/users/update/111",
        data={"ban": "on", "csrf": "not-the-token"},
        follow_redirects=False,
    )

    assert response.status_code == 403
    assert api.updates == []


def test_update_with_a_valid_token_bans_the_user(authenticated, api: FakeAPI) -> None:
    response = authenticated.post(
        "/users/update/111",
        data={"ban": "on", "csrf": _form_token(authenticated)},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/users"
    assert api.updates == [(111, {"active": False})]


def test_unchecking_the_box_unbans(authenticated, api: FakeAPI) -> None:
    response = authenticated.post(
        "/users/update/222",
        data={"csrf": _form_token(authenticated)},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert api.updates == [(222, {"active": True})]


def test_update_of_a_negative_user_id_is_rejected(authenticated, api: FakeAPI) -> None:
    response = authenticated.post(
        "/users/update/-5",
        data={"ban": "on", "csrf": _form_token(authenticated)},
        follow_redirects=False,
    )

    assert response.status_code == 400
    assert api.updates == []


def test_update_failure_keeps_the_page_and_reports(authenticated, api: FakeAPI) -> None:
    token = _form_token(authenticated)
    api.fail_with = APIError("gone", status_code=404)

    response = authenticated.post(
        "/users/update/111",
        data={"ban": "on", "csrf": token},
        follow_redirects=False,
    )

    assert response.status_code == 502
    assert "Не удалось обновить пользователя" in response.text


def test_static_script_is_served(authenticated) -> None:
    response = authenticated.get("/static/app.js")

    assert response.status_code == 200
    assert "data-autosubmit" in response.text


@pytest.mark.parametrize("path", ["/health"])
def test_health_is_public(client, path: str) -> None:
    assert client.get(path).json() == {"status": "ok"}


def test_ready_reports_the_api(authenticated) -> None:
    assert authenticated.get("/ready").json()["api"] == "up"


def test_ready_reports_a_dead_api(client, api: FakeAPI) -> None:
    api.fail_with = APIError("connection refused")

    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json()["api"] == "down"


def test_security_headers_are_set(client) -> None:
    response = client.get("/login")
    headers = response.headers

    assert "default-src 'self'" in headers["content-security-policy"]
    assert "unsafe-inline" not in headers["content-security-policy"].split("script-src")[1].split(";")[0]
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["referrer-policy"] == "no-referrer"


def test_static_assets_are_cacheable(client) -> None:
    response = client.get("/static/app.js")

    assert "cache-control" not in response.headers or response.headers["cache-control"] != "no-store"
