"""Contract tests for the user endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _create(client: TestClient, user_id: int = 1001, tag: str | None = "alice") -> dict:
    response = client.post("/user/create/user", json={"user_id": user_id, "tag": tag})
    assert response.status_code == 201, response.text
    return response.json()


def test_create_user_returns_201_and_server_timestamp(client: TestClient) -> None:
    payload = _create(client)

    assert payload["user_id"] == 1001
    assert payload["active"] is True
    assert payload["devices"] == []
    assert payload["create_time"]  # assigned by the server, not the caller


def test_create_user_ignores_client_supplied_create_time(client: TestClient) -> None:
    response = client.post(
        "/user/create/user",
        json={"user_id": 1002, "tag": "x", "create_time": "1999-01-01T00:00:00"},
    )

    assert response.status_code == 201
    assert not response.json()["create_time"].startswith("1999")


def test_create_user_accepts_missing_tag_and_empty_string(client: TestClient) -> None:
    assert client.post("/user/create/user", json={"user_id": 1003}).status_code == 201
    created = client.post("/user/create/user", json={"user_id": 1004, "tag": "   "}).json()

    assert created["tag"] is None


def test_create_user_duplicate_returns_409(client: TestClient) -> None:
    _create(client)

    response = client.post("/user/create/user", json={"user_id": 1001, "tag": "dup"})

    assert response.status_code == 409
    assert response.json()["detail"] == "user already exists"


def test_create_user_validation_errors(client: TestClient) -> None:
    assert client.post("/user/create/user", json={"user_id": 0}).status_code == 422
    assert client.post("/user/create/user", json={"user_id": -5}).status_code == 422
    assert client.post("/user/create/user", json={"user_id": "abc"}).status_code == 422
    assert client.post("/user/create/user", json={"user_id": 1, "tag": "t" * 65}).status_code == 422


def test_get_user_returns_404_for_unknown(client: TestClient) -> None:
    response = client.get("/user/get/user/424242")

    assert response.status_code == 404
    assert response.json()["detail"] == "user not found"


def test_get_user_rejects_non_positive_id(client: TestClient) -> None:
    assert client.get("/user/get/user/0").status_code == 422


def test_list_users_is_paginated(client: TestClient) -> None:
    for user_id in range(1, 6):
        _create(client, user_id=user_id, tag=f"u{user_id}")

    page = client.get("/user/get/all/users", params={"limit": 2, "offset": 1}).json()

    assert [item["user_id"] for item in page] == [2, 3]


def test_list_users_rejects_bad_pagination(client: TestClient) -> None:
    assert client.get("/user/get/all/users", params={"limit": 0}).status_code == 422
    assert client.get("/user/get/all/users", params={"limit": 500}).status_code == 422
    assert client.get("/user/get/all/users", params={"offset": -1}).status_code == 422


def test_partial_update_touches_only_given_field(client: TestClient) -> None:
    _create(client)

    response = client.put("/user/update/user/1001", json={"active": False})

    assert response.status_code == 200
    updated = response.json()
    assert updated["active"] is False
    assert updated["tag"] == "alice"


def test_update_cannot_change_identity_fields(client: TestClient) -> None:
    _create(client)

    response = client.put("/user/update/user/1001", json={"user_id": 999, "id": 5, "create_time": "1999-01-01"})

    assert response.status_code == 200
    assert response.json()["user_id"] == 1001
    assert response.json()["id"] != 5


def test_update_unknown_user_returns_404(client: TestClient) -> None:
    assert client.put("/user/update/user/424242", json={"active": False}).status_code == 404


def test_update_validates_devices(client: TestClient) -> None:
    _create(client)

    assert client.put("/user/update/user/1001", json={"devices": [0]}).status_code == 422
    assert client.put("/user/update/user/1001", json={"device_counter": -1}).status_code == 422


def test_delete_user(client: TestClient) -> None:
    _create(client)

    assert client.delete("/user/delete/user/1001").status_code == 200
    assert client.get("/user/get/user/1001").status_code == 404
    assert client.delete("/user/delete/user/1001").status_code == 404


def test_user_devices_endpoint_returns_only_owned_devices(client: TestClient) -> None:
    _create(client)
    mine = client.post("/device/create/device", json={"title": "Lamp", "address": "kitchen"}).json()
    client.post("/device/create/device", json={"title": "Garage", "address": "garage"})
    client.put("/user/update/user/1001", json={"devices": [mine["device_id"]]})

    response = client.get("/user/get/devices/1001")

    assert response.status_code == 200
    assert [item["device_id"] for item in response.json()] == [mine["device_id"]]
