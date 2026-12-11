"""Configuration loading for the AdminPanel service.

Before this change ``SECRET_KEY`` defaulted to ``"secret_key2112"`` and the admin
password to ``"admin"``: anyone who cloned the repository could forge a session
cookie and log in. Nothing has a default now, and a weak placeholder is refused.
"""

from __future__ import annotations

import os

from . import config as cf
from .env_conf import EnvConfig

MIN_SECRET_LENGTH = 32
MIN_PASSWORD_LENGTH = 8
REFUSED_PASSWORDS = frozenset({"admin", "password", "changeme", "secret", "12345678"})


class ConfigError(RuntimeError):
    """A required environment variable is missing or too weak."""


def _required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ConfigError(
            f"{name} is not set. Copy .env.example to .env and fill the value "
            f"(see README.md, section 'Environment variables')."
        )
    return value


def _int(name: str, default: int) -> int:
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

    username = _required("ADMIN_USERNAME")
    password = _required("ADMIN_PASSWORD")
    secret_key = _required("SECRET_KEY")

    if len(password) < MIN_PASSWORD_LENGTH or password.lower() in REFUSED_PASSWORDS:
        raise ConfigError(
            f"ADMIN_PASSWORD is too weak: use at least {MIN_PASSWORD_LENGTH} characters and not a common placeholder"
        )
    if len(secret_key) < MIN_SECRET_LENGTH:
        raise ConfigError(
            f"SECRET_KEY must be at least {MIN_SECRET_LENGTH} characters; "
            f'generate one with: python -c "import secrets; print(secrets.token_urlsafe(48))"'
        )

    return cf.Config(
        api=cf.APIConfig(
            base_url=env.str("API_BASE_URL", default="http://database:8000").rstrip("/"),
            timeout_s=env.float("API_TIMEOUT_S", 10.0),
            retries=env.int("API_RETRIES", 2),
        ),
        auth=cf.AuthConfig(
            username=username,
            password=password,
            secret_key=secret_key,
            session_max_age_s=_int("SESSION_MAX_AGE_S", 3600),
            cookie_secure=env.bool("SESSION_COOKIE_SECURE", False),
            max_login_attempts=_int("MAX_LOGIN_ATTEMPTS", 10),
            login_window_s=_int("LOGIN_WINDOW_S", 300),
        ),
    )


main_config = load_config()
