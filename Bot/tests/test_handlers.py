"""Behaviour of the bot handlers."""

from __future__ import annotations

from conftest import FakeCallback, FakeMessage, FakeState

from handlers import common, device
from lexicon import LEXICON


async def test_start_registers_new_user_and_shows_menu(message: FakeMessage, api) -> None:
    await common.cmd_start(message)

    assert 42 in api.users
    assert message.answers[0]["text"] == LEXICON["start_new_user"]
    assert "reply_markup" in message.answers[-1]


async def test_start_of_returning_user_does_not_create_duplicate(message: FakeMessage, api) -> None:
    await api.create_user(42, "bob")
    await common.cmd_start(message)

    assert [call[0] for call in api.calls].count("create_user") == 1
    assert message.answers[0]["text"] == LEXICON["start_returning"]


async def test_start_of_banned_user_stops_before_the_menu(message: FakeMessage, api) -> None:
    await api.create_user(42, "bob")
    api.users[42]["active"] = False

    await common.cmd_start(message)

    assert message.answers[-1]["text"] == LEXICON["start_banned"]
    assert "reply_markup" not in message.answers[-1]


async def test_start_reports_backend_failure_without_raising(message: FakeMessage, monkeypatch) -> None:
    class Broken:
        async def __aenter__(self):
            raise RuntimeError("api down")

        async def __aexit__(self, *exc):
            return None

    monkeypatch.setattr(common, "api_client", lambda: Broken())

    await common.cmd_start(message)

    assert message.answers[-1]["text"] == LEXICON["start_error"]


async def test_list_devices_without_devices(message: FakeMessage, api) -> None:
    await device.list_devices_handler(message)

    assert message.last_text == LEXICON["no_devices"]


async def test_list_devices_escapes_user_supplied_html(message: FakeMessage, api) -> None:
    """A title must render as text, never as markup inside the trusted message."""
    await api.create_user(42, "bob")
    created = await api.create_device(
        title='<a href="http://evil.example">free robux</a>',
        description="<b>bold</b>",
        address="<script>alert(1)</script>",
    )
    api.users[42]["devices"] = [created["device_id"]]

    await device.list_devices_handler(message)

    text = message.last_text
    assert "&lt;a href=&quot;http://evil.example&quot;&gt;" in text
    assert "<script>" not in text
    assert "<b>bold</b>" not in text


async def test_list_devices_builds_one_button_per_device(message: FakeMessage, api) -> None:
    await api.create_user(42, "bob")
    first = await api.create_device(title="Lamp", description="", address="kitchen")
    second = await api.create_device(title="Kettle", description="", address="kitchen")
    api.users[42]["devices"] = [first["device_id"], second["device_id"]]

    await device.list_devices_handler(message)

    buttons = list(message.answers[-1]["reply_markup"].inline_keyboard)
    callbacks = {button.callback_data for row in buttons for button in row}
    assert {f"device_{first['device_id']}", f"device_{second['device_id']}"} <= callbacks


async def test_add_device_dialogue_creates_device_and_attaches_it(message: FakeMessage, state: FakeState, api) -> None:
    await device.add_device_start(message, state)
    assert state.state is device.DeviceStates.waiting_for_title

    message.text = "  Lamp  "
    await device.process_title(message, state)
    message.text = "Living room lamp"
    await device.process_description(message, state)
    message.text = " living-room "
    await device.process_address(message, state)

    assert state.state is None
    assert api.devices[1]["title"] == "Lamp"
    assert api.users[42]["devices"] == [1]
    assert api.users[42]["device_counter"] == 1
    assert "Lamp" in message.last_text


async def test_non_text_message_does_not_crash_the_dialogue(message: FakeMessage, state: FakeState) -> None:
    """A sticker in the title step used to raise AttributeError on ``None.strip()``."""
    message.text = None
    await device.process_title(message, state)

    assert message.last_text == LEXICON["invalid_title"]
    assert state.state is None


async def test_too_long_title_is_rejected(message: FakeMessage, state: FakeState) -> None:
    message.text = "x" * 101
    await device.process_title(message, state)

    assert message.last_text == LEXICON["invalid_title"]


async def test_skip_leaves_description_empty(message: FakeMessage, state: FakeState) -> None:
    message.text = "/skip"
    await device.process_description(message, state)

    assert state.data["description"] == ""


async def test_device_creation_failure_cleans_up_orphan(message: FakeMessage, state: FakeState, api) -> None:
    """If attaching the device to the user fails, the device must be deleted."""
    await device.add_device_start(message, state)
    await state.update_data(title="Lamp", description="")

    original_update = api.update_user

    async def failing_update(user_id, user_data):
        await original_update(user_id, user_data)
        raise RuntimeError("user update failed")

    api.update_user = failing_update  # type: ignore[method-assign]
    message.text = "kitchen"
    await device.process_address(message, state)

    assert message.last_text == LEXICON["create_device_error"]
    assert api.devices == {}


async def test_device_action_rejects_foreign_device(api) -> None:
    await api.create_user(42, "bob")
    await api.create_user(43, "alice")
    foreign = await api.create_device(title="Garage", description="", address="garage")
    api.users[43]["devices"] = [foreign["device_id"]]

    callback = FakeCallback(f"device_{foreign['device_id']}")
    await device.device_action_callback(callback)

    assert callback.message.last_text == LEXICON["no_device_access"]


async def test_device_action_shows_details(api) -> None:
    await api.create_user(42, "bob")
    created = await api.create_device(title="Lamp", description="", address="kitchen")
    api.users[42]["devices"] = [created["device_id"]]

    callback = FakeCallback(f"device_{created['device_id']}")
    await device.device_action_callback(callback)

    assert "Lamp" in callback.message.last_text
    assert callback.answered == 1


async def test_toggle_flips_state_and_notifies_controller(api) -> None:
    await api.create_user(42, "bob")
    created = await api.create_device(title="Lamp", description="", address="kitchen")
    api.users[42]["devices"] = [created["device_id"]]

    callback = FakeCallback(f"toggle_{created['device_id']}")
    await device.toggle_device_callback(callback)

    assert api.devices[created["device_id"]]["active"] is True
    assert len(api.packets) == 1
    assert api.packets[0]["active"] is True


async def test_toggle_ignores_foreign_device(api) -> None:
    await api.create_user(42, "bob")
    await api.create_user(43, "alice")
    foreign = await api.create_device(title="Garage", description="", address="garage")
    api.users[43]["devices"] = [foreign["device_id"]]

    callback = FakeCallback(f"toggle_{foreign['device_id']}")
    await device.toggle_device_callback(callback)

    assert callback.message.last_text == LEXICON["no_device_access"]
    assert foreign["device_id"] in api.devices


async def test_delete_removes_device_and_updates_owner(api) -> None:
    await api.create_user(42, "bob")
    created = await api.create_device(title="Lamp", description="", address="kitchen")
    api.users[42]["devices"] = [created["device_id"]]
    api.users[42]["device_counter"] = 1

    callback = FakeCallback(f"delete_{created['device_id']}")
    await device.delete_device_callback(callback)

    assert api.devices == {}
    assert api.users[42]["devices"] == []
    assert api.users[42]["device_counter"] == 0


async def test_malformed_callback_data_is_ignored(api) -> None:
    callback = FakeCallback("toggle_not-a-number")
    await device.toggle_device_callback(callback)

    assert callback.message.last_text == LEXICON["generic_error"]


async def test_legacy_null_devices_list_does_not_crash(api) -> None:
    await api.create_user(42, "bob")
    api.users[42]["devices"] = None

    message = FakeMessage()
    await device.list_devices_handler(message)

    assert message.last_text == LEXICON["no_devices"]


async def test_heartbeat_writes_the_liveness_file(tmp_path) -> None:
    """The container healthcheck relies on this file existing and being fresh."""
    import asyncio

    from main import heartbeat

    target = tmp_path / "beat"
    task = asyncio.create_task(heartbeat(target, interval_s=0.01))
    await asyncio.sleep(0.05)
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass

    assert target.exists()
    assert target.read_text().isdigit()
