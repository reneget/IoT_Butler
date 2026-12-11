"""Bot settings.

``BOT_TOKEN`` has no default: a bot with an empty token starts, fails on the
first Telegram call and leaves a confusing traceback. The service now refuses to
start and says what is missing.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from .env_conf import EnvConfig


class ConfigError(RuntimeError):
    """A required environment variable is missing."""


@dataclass(frozen=True)
class APIConfig:
    """Database API settings."""

    base_url: str
    timeout_s: float = 10.0
    retries: int = 2


@dataclass(frozen=True)
class BotConfig:
    """Telegram bot settings."""

    token: str
    device_control_url: str | None = None


@dataclass(frozen=True)
class Config:
    """Main configuration object for the whole service."""

    api: APIConfig
    bot: BotConfig


def load_config() -> Config:
    """Build the configuration from the process environment."""
    env = EnvConfig.read()

    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise ConfigError(
            "BOT_TOKEN is not set. Copy .env.example to .env and put the token from @BotFather there "
            "(see README.md, section 'Environment variables')."
        )

    return Config(
        api=APIConfig(
            base_url=env.str("API_BASE_URL", default="http://database:8000").rstrip("/"),
            timeout_s=env.float("API_TIMEOUT_S", 10.0),
            retries=env.int("API_RETRIES", 2),
        ),
        bot=BotConfig(
            token=token,
            device_control_url=env.str("DEVICE_CONTROL_URL", default="").strip() or None,
        ),
    )


main_config = load_config()
