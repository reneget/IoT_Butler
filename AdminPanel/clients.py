"""Factory for the API client used by the panel routes."""

from __future__ import annotations

from configurations import main_config
from shared.api_client import APIClient


def api_client() -> APIClient:
    """Build a client for the DataBase API from the configuration."""
    return APIClient(
        main_config.api.base_url,
        timeout=main_config.api.timeout_s,
        retries=main_config.api.retries,
    )


__all__ = ["api_client"]
