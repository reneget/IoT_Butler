"""Factory for the API client used by the handlers.

Handlers call :func:`api_client` instead of constructing a client with hardcoded
arguments, which keeps the base URL, timeout and retry policy in one place and
makes the client trivial to replace in tests.
"""

from __future__ import annotations

from configurations import main_config
from shared.api_client import APIClient


def api_client() -> APIClient:
    """Build a client for the DataBase API from the configuration."""
    return APIClient(
        main_config.api.base_url,
        timeout=main_config.api.timeout_s,
        retries=main_config.api.retries,
        device_control_url=main_config.bot.device_control_url,
    )


__all__ = ["api_client"]
