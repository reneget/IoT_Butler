"""Handler registration."""

from __future__ import annotations

from aiogram import Dispatcher

from handlers.common import register_common_handlers
from handlers.device import register_device_handlers


def register_handlers(dp: Dispatcher) -> None:
    """Attach every router to the dispatcher."""
    register_common_handlers(dp)
    register_device_handlers(dp)


__all__ = ["register_handlers"]
