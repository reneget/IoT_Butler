"""Logging entry point for the AdminPanel service."""

from __future__ import annotations

from shared.logging_setup import configure_logging, logger

configure_logging("adminpanel")

__all__ = ["logger"]
