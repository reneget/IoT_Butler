"""Logging entry point for the Bot service."""

from __future__ import annotations

from shared.logging_setup import configure_logging, logger

configure_logging("bot")

__all__ = ["logger"]
