"""Tests for ``shared.api_client`` - the client every service now shares.

``httpx.MockTransport`` replaces the network, so these are real client tests:
retry policy, error mapping and URL construction are all exercised.
"""

from __future__ import annotations

import asyncio

import httpx
import pytest

from shared import api_client as module
from shared.api_client import APIClient, APIError


@pytest.fixture(autouse=True)
def _instant_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    """Retries must not slow the suite down."""

    async def no_sleep(_seconds: float) -> None:
        return None

    monkeypatch.setattr(asyncio, "sleep", no_sleep)


def build(handler, *, retries: int = 2, **kwargs) -> APIClient:
    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(transport=transport, base_url="http://api.test")
    return APIClient("http://api.test", retries=retries, client=client, **kwargs)


async def test_get_user_returns_payload() -> None:
    client = build(lambda request: httpx.Response(200, json={"user_id": 7, "active": True}))

    assert await client.get_user_by_id(7) == {"user_id": 7, "active": True}
    await client.close()


async def test_get_user_maps_404_to_none() -> None:
    client = build(lambda request: httpx.Response(404, json={"detail": "user not found"}))

    assert await client.get_user_by_id(7) is None
    await client.close()


async def test_get_user_raises_api_error_with_upstream_detail() -> None:
    client = build(lambda request: httpx.Response(409, json={"detail": "user already exists"}))

    with pytest.raises(APIError) as caught:
        await client.create_user(7, "bob")

    assert caught.value.status_code == 409
    assert caught.value.detail == "user already exists"
    await client.close()


async def test_error_message_never_contains_the_raw_body() -> None:
    client = build(lambda request: httpx.Response(500, text="Traceback: password=hunter2"))

    with pytest.raises(APIError) as caught:
        await client.create_user(7, "bob")

    assert "hunter2" not in str(caught.value)
    await client.close()


async def test_idempotent_request_is_retried_on_503() -> None:
    attempts = []

    def handler(request: httpx.Request) -> httpx.Response:
        attempts.append(request.url.path)
        if len(attempts) < 3:
            return httpx.Response(503)
        return httpx.Response(200, json={"device_id": 1})

    client = build(handler)
    assert await client.get_device_by_id(1) == {"device_id": 1}
    assert len(attempts) == 3
    await client.close()


async def test_retries_are_bounded() -> None:
    attempts = []

    def handler(request: httpx.Request) -> httpx.Response:
        attempts.append(1)
        return httpx.Response(503, json={"detail": "unavailable"})

    client = build(handler, retries=1)
    with pytest.raises(APIError) as caught:
        await client.get_device_by_id(1)

    assert len(attempts) == 2
    assert caught.value.status_code == 503
    await client.close()


async def test_post_is_not_retried_to_avoid_duplicates() -> None:
    attempts = []

    def handler(request: httpx.Request) -> httpx.Response:
        attempts.append(1)
        return httpx.Response(503)

    client = build(handler)
    with pytest.raises(APIError):
        await client.create_device(title="Lamp", description="", address="kitchen")

    assert len(attempts) == 1
    await client.close()


async def test_transport_error_becomes_api_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    client = build(handler, retries=0)
    with pytest.raises(APIError) as caught:
        await client.get_all_users()

    assert caught.value.status_code is None
    await client.close()


async def test_pagination_parameters_are_sent() -> None:
    seen: list[httpx.URL] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url)
        return httpx.Response(200, json=[])

    client = build(handler)
    await client.get_all_users(limit=10, offset=5)

    assert seen[0].params["limit"] == "10"
    assert seen[0].params["offset"] == "5"
    await client.close()


async def test_user_devices_use_the_server_side_filter() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        return httpx.Response(200, json=[{"device_id": 3}])

    client = build(handler)
    assert await client.get_user_devices(99) == [{"device_id": 3}]
    assert seen == ["/user/get/devices/99"]
    await client.close()


async def test_device_packet_is_skipped_when_controller_is_not_configured() -> None:
    client = build(lambda request: httpx.Response(200))
    await client.send_device_packet({"device_id": 1})
    await client.close()


async def test_device_packet_failure_is_reported() -> None:
    client = build(lambda request: httpx.Response(500), device_control_url="http://controller/devices")

    with pytest.raises(APIError):
        await client.send_device_packet({"device_id": 1})

    await client.close()


async def test_health_uses_the_readiness_endpoint() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        return httpx.Response(200, json={"status": "ok", "database": "up"})

    client = build(handler)
    assert (await client.health())["status"] == "ok"
    assert seen == ["/health"]
    await client.close()


async def test_shared_client_is_reused_and_closed_once() -> None:
    await module.close_http_client()
    first = module.get_http_client()
    second = module.get_http_client()

    assert first is second
    await module.close_http_client()
    assert first.is_closed
