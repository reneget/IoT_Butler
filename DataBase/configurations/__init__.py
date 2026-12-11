"""Configuration loading.

Every value comes from the environment. There are **no** defaults for the
database DSN: a missing ``DATABASE_URL`` fails at import time with a message that
names the variable and the example file, instead of producing a broken service
that answers 500 on the first request.
"""

from __future__ import annotations

import os

from . import config as cf
from .env_conf import EnvConfig


class ConfigError(RuntimeError):
    """A required environment variable is missing or malformed."""


def _required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ConfigError(
            f"{name} is not set. Copy .env.example to .env and fill the value "
            f"(see README.md, section 'Environment variables')."
        )
    return value


def _positive_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer, got {raw!r}") from exc
    if value <= 0:
        raise ConfigError(f"{name} must be positive, got {value}")
    return value


def load_config() -> cf.Config:
    """Build the configuration from the process environment."""
    env = EnvConfig.read()
    return cf.Config(
        db=cf.DBConfig(
            url=_required("DATABASE_URL"),
            echo=env.bool("SQL_ECHO", False),
            pool_size=_positive_int("DB_POOL_SIZE", 5),
            pool_recycle_s=_positive_int("DB_POOL_RECYCLE_S", 300),
        )
    )


main_config = load_config()
