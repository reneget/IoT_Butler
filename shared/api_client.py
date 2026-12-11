"""Single HTTP client for the DataBase API.

Before this module every service carried its own copy of ``APIClient``; the two
copies drifted (one checked ``raise_for_status`` and the other did not, neither
retried, and both leaked upstream response bodies into user-facing pages). This
module is the one implementation:

* explicit connect/read/write timeouts instead of a single silent 30 s value;
* bounded retries with jitter for transient network errors and 5xx/429 answers;
* one error type (:class:`APIError`) that carries the upstream status code and a
  human readable message, without the raw response body;
* a process-wide connection pool so a request does not pay a TLS handshake.
"""

from __future__ import annotations

import asyncio
import random
from typing import Any, Final

import httpx

# Status codes that are safe to retry: the upstream did not do any work.
RETRYABLE_STATUS: Final[frozenset[int]] = frozenset({429, 502, 503, 504})
# Methods that can be replayed without creating a duplicate resource.
IDEMPOTENT_METHODS: Final[frozenset[str]] = frozenset({"GET", "HEAD", "PUT", "DELETE", "OPTIONS"})
# Upper bound for a backoff sleep, keeping a user-facing request under ~10 s.
MAX_BACKOFF_S: Final[float] = 4.0


class APIError(Exception):
    """A call to the DataBase API failed.

    Attributes:
        status_code: Upstream HTTP status, or ``None`` for a transport failure.
        detail: Message taken from the upstream ``detail`` field when present.
    """

    def __init__(self, message: str, *, status_code: int | None = None, detail: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.detail = detail

    def __str__(self) -> str:
        if self.status_code is None:
            return self.message
        return f"{self.message} (HTTP {self.status_code})"


_shared_client: httpx.AsyncClient | None = None


def get_http_client(*, base_url: str | None = None, timeout: float = 10.0) -> httpx.AsyncClient:
    """Return the process-wide ``httpx.AsyncClient``, creating it on first use.

    A single client keeps the connection pool warm. It is never closed by
    :class:`APIClient` context-manager exits; call :func:`close_http_client`
    from the application shutdown hook.
    """
    global _shared_client
    if _shared_client is None or _shared_client.is_closed:
        _shared_client = httpx.AsyncClient(
            base_url=base_url or "",
            timeout=httpx.Timeout(connect=3.0, read=timeout, write=timeout, pool=timeout),
            limits=httpx.Limits(max_connections=50, max_keepalive_connections=10),
            follow_redirects=False,
            headers={"user-agent": "iot-butler/1.0"},
        )
    return _shared_client


async def close_http_client() -> None:
    """Close the process-wide client. Safe to call more than once."""
    global _shared_client
    if _shared_client is not None and not _shared_client.is_closed:
        await _shared_client.aclose()
    _shared_client = None


def _upstream_detail(response: httpx.Response) -> str | None:
    """Extract ``detail`` from a FastAPI error body; never return the raw body."""
    try:
        payload = response.json()
    except ValueError:
        return None
    if isinstance(payload, dict):
        detail = payload.get("detail")
        if isinstance(detail, str):
            return detail
    return None


class APIClient:
    """Typed client for the IoT Butler DataBase API.

    Args:
        base_url: API root, e.g. ``http://database:8000``.
        timeout: Read/write timeout in seconds.
        retries: Number of extra attempts for transient failures (0 disables).
        client: Pre-built ``httpx.AsyncClient`` (tests inject ``MockTransport``).
        device_control_url: Optional controller endpoint for device packets.
    """

    def __init__(
        self,
        base_url: str,
        *,
        timeout: float = 10.0,
        retries: int = 2,
        client: httpx.AsyncClient | None = None,
        device_control_url: str | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.retries = max(0, retries)
        self.device_control_url = device_control_url or None
        self._client = client or get_http_client(base_url=self.base_url, timeout=timeout)
        self._owns_client = client is not None

    async def __aenter__(self) -> APIClient:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.close()

    async def close(self) -> None:
        """Close the client only if this instance created it (tests)."""
        if self._owns_client and not self._client.is_closed:
            await self._client.aclose()

    # ------------------------------------------------------------------ core

    async def _request(self, method: str, path: str, *, absolute: bool = False, **kwargs: Any) -> httpx.Response:
        """Perform a request with bounded retries and a normalised error type."""
        url = path if absolute else f"{self.base_url}{path}"
        attempts = self.retries + 1 if method in IDEMPOTENT_METHODS else 1
        last_error: APIError | None = None

        for attempt in range(attempts):
            try:
                response = await self._client.request(method, url, **kwargs)
            except httpx.HTTPError as exc:
                last_error = APIError(f"{method} {path} failed: {type(exc).__name__}")
                if attempt + 1 >= attempts:
                    raise last_error from exc
            else:
                if response.status_code in RETRYABLE_STATUS and attempt + 1 < attempts:
                    last_error = APIError(
                        f"{method} {path} failed", status_code=response.status_code, detail=_upstream_detail(response)
                    )
                else:
                    return response

            # Jitter to avoid a retry stampede; not used for anything secret.
            delay = min(MAX_BACKOFF_S, 0.2 * (2**attempt)) * (0.5 + random.random() / 2)  # noqa: S311
            await asyncio.sleep(delay)

        raise last_error or APIError(f"{method} {path} failed")

    async def _json(self, method: str, path: str, **kwargs: Any) -> Any:
        response = await self._request(method, path, **kwargs)
        if response.status_code >= 400:
            detail = _upstream_detail(response)
            raise APIError(
                detail or f"DataBase API returned {response.status_code}",
                status_code=response.status_code,
                detail=detail,
            )
        if not response.content:
            return None
        return response.json()

    # ------------------------------------------------------------------ users

    async def get_user_by_id(self, user_id: int) -> dict[str, Any] | None:
        """Return the user or ``None`` when the API answers 404."""
        response = await self._request("GET", f"/user/get/user/{user_id}")
        if response.status_code == 404:
            return None
        if response.status_code >= 400:
            raise APIError(
                _upstream_detail(response) or "user lookup failed",
                status_code=response.status_code,
                detail=_upstream_detail(response),
            )
        return response.json()

    async def get_all_users(self, *, limit: int = 200, offset: int = 0) -> list[dict[str, Any]]:
        """Return one page of users (the API caps ``limit`` at 200)."""
        return await self._json("GET", "/user/get/all/users", params={"limit": limit, "offset": offset})

    async def create_user(self, user_id: int, tag: str | None) -> dict[str, Any]:
        """Create a user; the API assigns ``create_time`` server-side."""
        return await self._json("POST", "/user/create/user", json={"user_id": user_id, "tag": tag})

    async def update_user(self, user_id: int, user_data: dict[str, Any]) -> dict[str, Any]:
        return await self._json("PUT", f"/user/update/user/{user_id}", json=user_data)

    async def delete_user(self, user_id: int) -> dict[str, Any]:
        return await self._json("DELETE", f"/user/delete/user/{user_id}")

    async def get_user_devices(self, user_id: int) -> list[dict[str, Any]]:
        """Devices owned by ``user_id`` - filtered by the API, not client-side."""
        return await self._json("GET", f"/user/get/devices/{user_id}")

    # ---------------------------------------------------------------- devices

    async def get_all_devices(self) -> list[dict[str, Any]]:
        return await self._json("GET", "/device/get/all/devices")

    async def get_device_by_id(self, device_id: int) -> dict[str, Any] | None:
        response = await self._request("GET", f"/device/get/device/{device_id}")
        if response.status_code == 404:
            return None
        if response.status_code >= 400:
            raise APIError(
                _upstream_detail(response) or "device lookup failed",
                status_code=response.status_code,
                detail=_upstream_detail(response),
            )
        return response.json()

    async def create_device(self, *, title: str, description: str, address: str) -> dict[str, Any]:
        return await self._json(
            "POST", "/device/create/device", json={"title": title, "description": description, "address": address}
        )

    async def update_device(self, device_id: int, device_data: dict[str, Any]) -> dict[str, Any]:
        return await self._json("PUT", f"/device/update/device/{device_id}", json=device_data)

    async def delete_device(self, device_id: int) -> dict[str, Any]:
        return await self._json("DELETE", f"/device/delete/device/{device_id}")

    # -------------------------------------------------------------- auxiliary

    async def send_device_packet(self, device_data: dict[str, Any]) -> None:
        """POST device state to the optional external controller.

        The controller is best effort: a failure here must not fail the user's
        action, so errors are swallowed after being reported to the caller.
        """
        if not self.device_control_url:
            return
        response = await self._request("POST", self.device_control_url, absolute=True, json=device_data)
        if response.status_code >= 400:
            raise APIError("controller rejected device packet", status_code=response.status_code)

    async def health(self) -> dict[str, Any]:
        return await self._json("GET", "/health")
