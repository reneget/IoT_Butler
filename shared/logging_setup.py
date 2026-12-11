"""Loguru configuration shared by all services.

The previous per-service copy hardcoded ``/app/logs``, ignored ``LOG_LEVEL`` in
two services and enabled ``diagnose=True``, which stores the value of every local
variable - including submitted credentials - in each exception backtrace.
``diagnose`` is now opt-in through ``LOG_DIAGNOSE=1`` and never enabled by default.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from loguru import logger

_CONSOLE_FORMAT = (
    "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
)
_FILE_FORMAT = "{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}"


def _log_file(service: str) -> Path | None:
    """Resolve the log file path, falling back to console-only when unwritable."""
    configured = os.getenv("LOG_FILE", f"/app/logs/{service}.log")
    path = Path(configured)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError:
        return None
    return path


def configure_logging(service: str) -> None:
    """Reset loguru handlers and install console + rotating file sinks.

    Args:
        service: Short service name, used for the default log file name.
    """
    logger.remove()

    level = os.getenv("LOG_LEVEL", "INFO").upper()
    diagnose = os.getenv("LOG_DIAGNOSE", "0") == "1"

    logger.add(
        sys.stdout,
        format=_CONSOLE_FORMAT,
        level=level,
        colorize=sys.stdout.isatty(),
        backtrace=diagnose,
        diagnose=diagnose,
    )

    log_file = _log_file(service)
    if log_file is None:
        logger.warning("Log directory is not writable; file logging disabled")
        return

    logger.add(
        log_file,
        format=_FILE_FORMAT,
        level=os.getenv("LOG_FILE_LEVEL", "DEBUG").upper(),
        rotation="10 MB",
        retention="7 days",
        compression="zip",
        backtrace=diagnose,
        diagnose=diagnose,
        enqueue=True,
    )
    logger.add(
        log_file.with_name(f"{log_file.stem}_errors{log_file.suffix}"),
        format=_FILE_FORMAT,
        level="ERROR",
        rotation="10 MB",
        retention="30 days",
        compression="zip",
        backtrace=diagnose,
        diagnose=diagnose,
        enqueue=True,
    )

    # Third-party clients are chatty at DEBUG and may log request URLs.
    for noisy in ("httpx", "httpcore", "urllib3", "aiogram.event"):
        logger.disable(noisy)


__all__ = ["configure_logging", "logger"]
