"""Logging entry point for the DataBase service.

The handler configuration lives in ``shared.logging_setup`` so all three services
produce the same log format and the same privacy guarantees.
"""

from __future__ import annotations

from shared.logging_setup import configure_logging, logger

configure_logging("database")

__all__ = ["logger"]
