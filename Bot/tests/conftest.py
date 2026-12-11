"""Fixtures for the Bot service tests.

Handlers are exercised against an in-memory fake of the DataBase API, so the tests
check what the user sees (message text, inline keyboards, escaping) instead of
asserting that a mock was called.
"""

from __future__ import annotations

import os
import tempfile
from types import SimpleNamespace
from typing import Any

import pytest

os.environ.setdefault("BOT_TOKEN", "123456:test-token")
os.environ.setdefault("API_BASE_URL", "http://database:8000")
os.environ.setdefault("LOG_FILE", os.path.join(tempfile.gettempdir(), "iot-butler-tests", "bot.log"))
os.environ.setdefault("LOG_LEVEL", "WARNING")


class FakeAPI:
    """Minimal stand-in for ``shared.api_client.APIClient``."""

    def __init__(self) -> None:
        self.users: dict[int, dict[str, Any]] = {}
        self.devices: dict[int, dict[str, Any]] = {}
        self.calls: list[tuple[str, tuple, dict]] = []
        self.packets: list[dict] = []
        self._next_device_id = 1

    async def __aenter__(self) -> FakeAPI:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        return None

    def _record(self, name: str, *args: Any, **kwargs: Any) -> None:
        self.calls.append((name, args, kwargs))

    # users -------------------------------------------------------------
    async def get_user_by_id(self, user_id: int) -> dict | None:
        self._record("get_user_by_id", user_id)
        return self.users.get(user_id)

    async def create_user(self, user_id: int, tag: str | None) -> dict:
        self._record("create_user", user_id, tag)
        user = {
            "id": len(self.users) + 1,
            "user_id": user_id,
            "tag": tag,
            "devices": [],
            "device_counter": 0,
            "active": True,
            "create_time": "2026-01-01T00:00:00Z",
        }
        self.users[user_id] = user
        return user

    async def update_user(self, user_id: int, user_data: dict) -> dict:
        self._record("update_user", user_id, user_data)
        self.users[user_id].update(user_data)
        return self.users[user_id]

    async def delete_user(self, user_id: int) -> dict:
        self._record("delete_user", user_id)
        return self.users.pop(user_id)

    # devices -----------------------------------------------------------
    async def get_user_devices(self, user_id: int) -> list[dict]:
        self._record("get_user_devices", user_id)
        owned = self.users.get(user_id, {}).get("devices") or []
        return [self.devices[item] for item in owned if item in self.devices]

    async def get_device_by_id(self, device_id: int) -> dict | None:
        self._record("get_device_by_id", device_id)
        return self.devices.get(device_id)

    async def create_device(self, *, title: str, description: str, address: str) -> dict:
        self._record("create_device", title=title, description=description, address=address)
        device = {
            "device_id": self._next_device_id,
            "title": title,
            "description": description,
            "address": address,
            "active": False,
            "create_time": "2026-01-01T00:00:00Z",
        }
        self.devices[self._next_device_id] = device
        self._next_device_id += 1
        return device

    async def update_device(self, device_id: int, device_data: dict) -> dict:
        self._record("update_device", device_id, device_data)
        self.devices[device_id].update(device_data)
        return self.devices[device_id]

    async def delete_device(self, device_id: int) -> dict:
        self._record("delete_device", device_id)
        return self.devices.pop(device_id)

    async def send_device_packet(self, device_data: dict) -> None:
        self._record("send_device_packet", device_data)
        self.packets.append(device_data)


class FakeState:
    """Stand-in for ``aiogram.fsm.context.FSMContext``."""

    def __init__(self) -> None:
        self.data: dict[str, Any] = {}
        self.state: Any = None

    async def update_data(self, **kwargs: Any) -> None:
        self.data.update(kwargs)

    async def get_data(self) -> dict[str, Any]:
        return dict(self.data)

    async def set_state(self, state: Any) -> None:
        self.state = state

    async def clear(self) -> None:
        self.data.clear()
        self.state = None


class FakeMessage:
    """Records ``answer`` calls."""

    def __init__(self, text: str | None = "", user_id: int = 42, username: str | None = "bob") -> None:
        self.text = text
        self.from_user = SimpleNamespace(id=user_id, username=username)
        self.answers: list[dict[str, Any]] = []

    async def answer(self, text: str, **kwargs: Any) -> SimpleNamespace:
        self.answers.append({"text": text, **kwargs})
        return SimpleNamespace(message_id=len(self.answers))

    @property
    def last_text(self) -> str:
        return self.answers[-1]["text"] if self.answers else ""


class FakeCallback:
    """Records ``answer`` calls and carries a message."""

    def __init__(self, data: str, user_id: int = 42, username: str | None = "bob") -> None:
        self.data = data
        self.from_user = SimpleNamespace(id=user_id, username=username)
        self.message = FakeMessage(user_id=user_id, username=username)
        self.answered = 0

    async def answer(self, *args: Any, **kwargs: Any) -> None:
        self.answered += 1


@pytest.fixture
def api() -> FakeAPI:
    return FakeAPI()


@pytest.fixture
def state() -> FakeState:
    return FakeState()


@pytest.fixture
def message() -> FakeMessage:
    return FakeMessage()


@pytest.fixture(autouse=True)
def _patch_client(monkeypatch: pytest.MonkeyPatch, api: FakeAPI) -> FakeAPI:
    """Point every handler module at the fake client."""
    import handlers.common
    import handlers.device

    monkeypatch.setattr(handlers.common, "api_client", lambda: api)
    monkeypatch.setattr(handlers.device, "api_client", lambda: api)
    return api
