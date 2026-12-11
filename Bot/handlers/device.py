"""Device listing, creation, toggling and deletion.

Security note: every device field is user-controlled text and the bot renders
messages with ``parse_mode=HTML``. The values are escaped before interpolation -
otherwise a title like ``<a href="http://evil">click</a>`` renders as a live link
inside the trusted bot message.
"""

from __future__ import annotations

from html import escape

from aiogram import Dispatcher, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from aiogram.types import User as TelegramUser
from clients import api_client
from log.config import logger

from handlers.common import show_main_menu
from lexicon import BUTTONS, LEXICON, STATUS_LABELS

TITLE_MAX = 100
DESCRIPTION_MAX = 500
ADDRESS_MAX = 200


class DeviceStates(StatesGroup):
    """FSM states of the "add device" dialogue."""

    waiting_for_title = State()
    waiting_for_description = State()
    waiting_for_address = State()


async def ensure_user(client, telegram_user: TelegramUser) -> dict:
    """Return the backend user, creating it when it does not exist yet."""
    user = await client.get_user_by_id(telegram_user.id)
    if user is None:
        user = await client.create_user(telegram_user.id, telegram_user.username or f"user_{telegram_user.id}")
    return user


def _owned_device_ids(user: dict) -> list[int]:
    """Owned device ids, tolerating a legacy ``null`` in the column."""
    return list(user.get("devices") or [])


async def list_devices_handler(message: Message, telegram_user: TelegramUser | None = None) -> None:
    """Render every device of the user with a per-device button."""
    try:
        telegram_user = telegram_user or message.from_user
        async with api_client() as client:
            user = await ensure_user(client, telegram_user)
            if not user.get("active", True):
                await message.answer(LEXICON["account_blocked"])
                return

            devices = await client.get_user_devices(telegram_user.id)  # type: ignore[union-attr]
            if not devices:
                await message.answer(LEXICON["no_devices"])
                return

            lines = [LEXICON["devices_list_header"]]
            buttons: list[list[InlineKeyboardButton]] = []
            for device in devices:
                device_id = device.get("device_id")
                title = escape(str(device.get("title") or STATUS_LABELS["title_unknown"]))
                description = escape(str(device.get("description") or ""))
                address = escape(str(device.get("address") or STATUS_LABELS["address_unknown"]))
                active = bool(device.get("active", False))

                lines.append(f"<b>{title}</b>")
                lines.append(f"ID: {device_id}")
                if description:
                    lines.append(f"Описание: {description}")
                lines.append(f"Статус: {STATUS_LABELS['on'] if active else STATUS_LABELS['off']}")
                lines.append(f"Адрес: {address}")
                lines.append("─" * 20)

                icon = STATUS_LABELS["icon_on"] if active else STATUS_LABELS["icon_off"]
                buttons.append([InlineKeyboardButton(text=f"{title} ({icon})", callback_data=f"device_{device_id}")])

            keyboard = InlineKeyboardMarkup(
                inline_keyboard=[
                    *buttons,
                    [InlineKeyboardButton(text=BUTTONS["add_device"], callback_data="add_device")],
                    [InlineKeyboardButton(text=BUTTONS["main_menu"], callback_data="main_menu")],
                ]
            )
            await message.answer("\n".join(lines), reply_markup=keyboard)
    except Exception:
        logger.error("list_devices failed", exc_info=True)
        await message.answer(LEXICON["list_devices_error"])


async def cmd_devices(message: Message) -> None:
    """``/devices`` - list devices."""
    await list_devices_handler(message)


async def list_devices_callback(callback: CallbackQuery) -> None:
    """Callback: list devices."""
    await callback.answer()
    await list_devices_handler(callback.message, callback.from_user)  # type: ignore[arg-type]


async def add_device_start(message: Message, state: FSMContext, telegram_user: TelegramUser | None = None) -> None:
    """Start the "add device" dialogue."""
    try:
        telegram_user = telegram_user or message.from_user
        async with api_client() as client:
            user = await ensure_user(client, telegram_user)  # type: ignore[arg-type]
            if not user.get("active", True):
                await message.answer(LEXICON["account_blocked"])
                await state.clear()
                return

        await state.set_state(DeviceStates.waiting_for_title)
        await message.answer(LEXICON["add_device_intro"])
    except Exception:
        logger.error("add_device_start failed", exc_info=True)
        await message.answer(LEXICON["add_device_error"])


async def add_device_callback(callback: CallbackQuery, state: FSMContext) -> None:
    """Callback: start adding a device."""
    await callback.answer()
    await add_device_start(callback.message, state, callback.from_user)  # type: ignore[arg-type]


def _text_of(message: Message) -> str | None:
    """Return the trimmed text of a message, or ``None`` for media/stickers."""
    text = (message.text or "").strip()
    return text or None


async def process_title(message: Message, state: FSMContext) -> None:
    """Collect the device title."""
    title = _text_of(message)
    if title is None or len(title) > TITLE_MAX:
        await message.answer(LEXICON["invalid_title"])
        return
    await state.update_data(title=title)
    await state.set_state(DeviceStates.waiting_for_description)
    await message.answer(LEXICON["ask_description"])


async def process_description(message: Message, state: FSMContext) -> None:
    """Collect the (optional) description; ``/skip`` leaves it empty."""
    text = (message.text or "").strip()
    if text in {"/skip", "-"}:
        text = ""
    if len(text) > DESCRIPTION_MAX:
        await message.answer(LEXICON["invalid_description"])
        return
    await state.update_data(description=text)
    await state.set_state(DeviceStates.waiting_for_address)
    await message.answer(LEXICON["ask_address"])


async def process_address(message: Message, state: FSMContext) -> None:
    """Collect the address, create the device and attach it to the user."""
    address = _text_of(message)
    if address is None or len(address) > ADDRESS_MAX:
        await message.answer(LEXICON["invalid_address"])
        return

    data = await state.get_data()
    telegram_user = message.from_user
    if telegram_user is None:  # pragma: no cover - Telegram always sends a sender
        await state.clear()
        return

    async with api_client() as client:
        device = None
        try:
            user = await ensure_user(client, telegram_user)
            device = await client.create_device(
                title=data["title"],
                description=data.get("description", ""),
                address=address,
            )
            devices = [*_owned_device_ids(user), device["device_id"]]
            await client.update_user(telegram_user.id, {"devices": devices, "device_counter": len(devices)})
        except Exception:
            logger.error("create_device failed", exc_info=True)
            if device is not None:
                # Do not leave a device nobody owns behind.
                try:
                    await client.delete_device(device["device_id"])
                except Exception:
                    logger.error("cleanup of orphan device failed device_id={}", device.get("device_id"))
            await message.answer(LEXICON["create_device_error"])
            await state.clear()
            return

    await state.clear()
    await message.answer(
        LEXICON["device_added"].format(
            title=escape(str(device.get("title") or "")),
            device_id=device.get("device_id"),
            address=escape(str(device.get("address") or "")),
        )
    )


async def device_action_callback(callback: CallbackQuery) -> None:
    """Show one device with toggle/delete buttons."""
    await callback.answer()
    try:
        device_id = _device_id_from(callback)
        if device_id is None:
            await callback.message.answer(LEXICON["generic_error"])  # type: ignore[union-attr]
            return

        telegram_user = callback.from_user
        async with api_client() as client:
            device = await client.get_device_by_id(device_id)
            if device is None:
                await callback.message.answer(LEXICON["device_not_found"])  # type: ignore[union-attr]
                return

            user = await ensure_user(client, telegram_user)
            if device_id not in _owned_device_ids(user):
                await callback.message.answer(LEXICON["no_device_access"])  # type: ignore[union-attr]
                return

            active = bool(device.get("active", False))
            keyboard = InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text=STATUS_LABELS["toggle_off"] if active else STATUS_LABELS["toggle_on"],
                            callback_data=f"toggle_{device_id}",
                        )
                    ],
                    [InlineKeyboardButton(text=BUTTONS["delete_device"], callback_data=f"delete_{device_id}")],
                    [InlineKeyboardButton(text=BUTTONS["back_to_devices"], callback_data="list_devices")],
                ]
            )
            await callback.message.answer(  # type: ignore[union-attr]
                f"<b>{escape(str(device.get('title') or STATUS_LABELS['title_unknown']))}</b>\n\n"
                f"ID: {device_id}\n"
                f"Описание: {escape(str(device.get('description') or STATUS_LABELS['description_unknown']))}\n"
                f"Адрес: {escape(str(device.get('address') or STATUS_LABELS['address_unknown']))}\n"
                f"Статус: {STATUS_LABELS['on'] if active else STATUS_LABELS['off']}\n"
                f"Создано: {escape(str(device.get('create_time') or STATUS_LABELS['created_unknown']))}",
                reply_markup=keyboard,
            )
    except Exception:
        logger.error("device_action failed", exc_info=True)
        await callback.message.answer(LEXICON["generic_error"])  # type: ignore[union-attr]


def _device_id_from(callback: CallbackQuery) -> int | None:
    """Parse ``device_<id>`` / ``toggle_<id>`` / ``delete_<id>`` callback data."""
    data = callback.data or ""
    _, _, raw = data.partition("_")
    try:
        return int(raw)
    except ValueError:
        logger.warning("Malformed callback data ignored: {!r}", data)
        return None


async def toggle_device_callback(callback: CallbackQuery) -> None:
    """Flip the device state, notify the controller and re-render the list."""
    await callback.answer()
    try:
        device_id = _device_id_from(callback)
        if device_id is None:
            await callback.message.answer(LEXICON["generic_error"])  # type: ignore[union-attr]
            return

        telegram_user = callback.from_user
        async with api_client() as client:
            device = await client.get_device_by_id(device_id)
            if device is None:
                await callback.message.answer(LEXICON["device_not_found"])  # type: ignore[union-attr]
                return

            user = await ensure_user(client, telegram_user)
            if device_id not in _owned_device_ids(user):
                await callback.message.answer(LEXICON["no_device_access"])  # type: ignore[union-attr]
                return

            new_active = not bool(device.get("active", False))
            updated = await client.update_device(device_id, {"active": new_active})

            try:
                await client.send_device_packet(updated)
            except Exception:
                # Controller is optional infrastructure; the state is already saved.
                logger.error("controller rejected the new state device_id={}", device_id)

        status_text = STATUS_LABELS["text_on"] if new_active else STATUS_LABELS["text_off"]
        await callback.message.answer(LEXICON["device_toggle_success"].format(status=status_text))  # type: ignore[union-attr]
        await list_devices_handler(callback.message, callback.from_user)  # type: ignore[arg-type]
    except Exception:
        logger.error("toggle_device failed", exc_info=True)
        await callback.message.answer(LEXICON["toggle_error"])  # type: ignore[union-attr]


async def delete_device_callback(callback: CallbackQuery) -> None:
    """Delete a device and detach it from its owner."""
    await callback.answer()
    try:
        device_id = _device_id_from(callback)
        if device_id is None:
            await callback.message.answer(LEXICON["generic_error"])  # type: ignore[union-attr]
            return

        telegram_user = callback.from_user
        async with api_client() as client:
            device = await client.get_device_by_id(device_id)
            if device is None:
                await callback.message.answer(LEXICON["device_not_found"])  # type: ignore[union-attr]
                return

            user = await ensure_user(client, telegram_user)
            owned = _owned_device_ids(user)
            if device_id not in owned:
                await callback.message.answer(LEXICON["no_device_access"])  # type: ignore[union-attr]
                return

            await client.delete_device(device_id)
            remaining = [item for item in owned if item != device_id]
            await client.update_user(telegram_user.id, {"devices": remaining, "device_counter": len(remaining)})

        title = escape(str(device.get("title") or ""))
        await callback.message.answer(LEXICON["device_deleted"].format(title=title))  # type: ignore[union-attr]
        await list_devices_handler(callback.message, callback.from_user)  # type: ignore[arg-type]
    except Exception:
        logger.error("delete_device failed", exc_info=True)
        await callback.message.answer(LEXICON["delete_error"])  # type: ignore[union-attr]


async def help_callback(callback: CallbackQuery) -> None:
    """Callback: help text."""
    await callback.answer()
    await callback.message.answer(LEXICON["help_text"])  # type: ignore[union-attr]


async def main_menu_callback(callback: CallbackQuery) -> None:
    """Callback: main menu."""
    await callback.answer()
    await show_main_menu(callback.message)  # type: ignore[arg-type]


def register_device_handlers(dp: Dispatcher) -> None:
    """Register commands, callbacks and FSM steps."""
    dp.message.register(cmd_devices, Command("devices"))
    dp.message.register(add_device_start, Command("add_device"), StateFilter(None))

    dp.callback_query.register(list_devices_callback, F.data == "list_devices")
    dp.callback_query.register(add_device_callback, F.data == "add_device")
    dp.callback_query.register(device_action_callback, F.data.startswith("device_"))
    dp.callback_query.register(toggle_device_callback, F.data.startswith("toggle_"))
    dp.callback_query.register(delete_device_callback, F.data.startswith("delete_"))
    dp.callback_query.register(help_callback, F.data == "help")
    dp.callback_query.register(main_menu_callback, F.data == "main_menu")

    dp.message.register(process_title, DeviceStates.waiting_for_title)
    dp.message.register(process_description, DeviceStates.waiting_for_description)
    dp.message.register(process_address, DeviceStates.waiting_for_address)


__all__ = ["DeviceStates", "register_device_handlers"]
