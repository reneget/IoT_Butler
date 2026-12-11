"""Contract tests for the device endpoints and the health probes."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from main import app

from DataBase.core.db_connection import get_db


def _create_device(client: TestClient, title: str = "Lamp", address: str = "kitchen") -> dict:
    response = client.post("/device/create/device", json={"title": title, "address": address})
    assert response.status_code == 201, response.text
    return response.json()


def test_create_device_returns_201(client: TestClient) -> None:
    payload = _create_device(client)

    assert payload["title"] == "Lamp"
    assert payload["description"] == ""
    assert payload["active"] is False
    assert payload["create_time"]


def test_create_device_trims_and_validates(client: TestClient) -> None:
    created = _create_device(client, title="  Lamp  ", address=" kitchen ")

    assert created["title"] == "Lamp"
    assert created["address"] == "kitchen"
    assert client.post("/device/create/device", json={"title": "", "address": "x"}).status_code == 422
    assert client.post("/device/create/device", json={"title": "x", "address": ""}).status_code == 422
    assert client.post("/device/create/device", json={"title": "t" * 121, "address": "x"}).status_code == 422


def test_get_device_404(client: TestClient) -> None:
    response = client.get("/device/get/device/424242")

    assert response.status_code == 404
    assert response.json()["detail"] == "device not found"


def test_toggle_only_update_is_accepted(client: TestClient) -> None:
    """Regression: ``DeviceUpdate`` used to require every field (Optional, no default)."""
    device = _create_device(client)

    response = client.put(f"/device/update/device/{device['device_id']}", json={"active": True})

    assert response.status_code == 200
    assert response.json()["active"] is True
    assert response.json()["title"] == "Lamp"


def test_update_device_404(client: TestClient) -> None:
    assert client.put("/device/update/device/424242", json={"active": True}).status_code == 404


def test_list_devices_pagination(client: TestClient) -> None:
    for index in range(3):
        _create_device(client, title=f"Device {index}")

    page = client.get("/device/get/all/devices", params={"limit": 2, "offset": 1}).json()

    assert [item["title"] for item in page] == ["Device 1", "Device 2"]


def test_delete_device(client: TestClient) -> None:
    device = _create_device(client)

    assert client.delete(f"/device/delete/device/{device['device_id']}").status_code == 200
    assert client.get(f"/device/get/device/{device['device_id']}").status_code == 404


def test_health_reports_database_up(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "up"}


def test_legacy_user_health_path_still_works(client: TestClient) -> None:
    assert client.get("/user/health").json()["status"] == "ok"


def test_health_returns_503_when_database_is_down() -> None:
    """The probe must fail when the database does, not answer a static 200."""

    class BrokenSession:
        def execute(self, *args: object, **kwargs: object) -> None:
            raise RuntimeError("database is gone")

    def broken_session() -> Iterator[BrokenSession]:
        yield BrokenSession()

    app.dependency_overrides[get_db] = broken_session
    try:
        with TestClient(app) as client:
            response = client.get("/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "down"}


@pytest.mark.parametrize("path", ["/api-unknown", "/user/get/user/", "/device/get/device/"])
def test_unknown_paths_are_404(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 404
