"""``/start``, ``/help``, ``/menu`` and the main menu."""

from __future__ import annotations

from aiogram import Dispatcher
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message
from clients import api_client
from log.config import logger

from lexicon import BUTTONS, LEXICON


def display_name(message: Message) -> str:
    """Telegram username, or a stable fallback derived from the numeric id."""
    user = message.from_user
    if user is None:  # pragma: no cover - Telegram always sends a sender
        return "unknown"
    return user.username or f"user_{user.id}"


async def cmd_start(message: Message) -> None:
    """Register the user if needed and show the main menu."""
    try:
        async with api_client() as client:
            user = await client.get_user_by_id(message.from_user.id)  # type: ignore[union-attr]
            if user is None:
                await client.create_user(message.from_user.id, display_name(message))  # type: ignore[union-attr]
                greeting = LEXICON["start_new_user"]
            elif not user.get("active", True):
                await message.answer(LEXICON["start_banned"])
                return
            else:
                greeting = LEXICON["start_returning"]

        await message.answer(greeting)
        await show_main_menu(message)
    except Exception:
        logger.error("cmd_start failed", exc_info=True)
        await message.answer(LEXICON["start_error"])


async def cmd_help(message: Message) -> None:
    """Show the command list."""
    await message.answer(LEXICON["help_text"])


def main_menu_keyboard() -> InlineKeyboardMarkup:
    """Inline keyboard of the main menu."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=BUTTONS["list_devices"], callback_data="list_devices")],
            [InlineKeyboardButton(text=BUTTONS["add_device"], callback_data="add_device")],
            [InlineKeyboardButton(text=BUTTONS["help"], callback_data="help")],
        ]
    )


async def show_main_menu(message: Message) -> None:
    """Send the main menu."""
    await message.answer(LEXICON["main_menu"], reply_markup=main_menu_keyboard())


async def cmd_menu(message: Message) -> None:
    """``/menu`` - send the main menu."""
    await show_main_menu(message)


def register_common_handlers(dp: Dispatcher) -> None:
    """Register ``/start``, ``/help`` and ``/menu``."""
    dp.message.register(cmd_start, CommandStart())
    dp.message.register(cmd_help, Command("help"))
    dp.message.register(cmd_menu, Command("menu"))
