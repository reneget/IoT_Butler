"""Configuration objects for the AdminPanel service."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class APIConfig:
    """Database API settings."""

    base_url: str
    timeout_s: float = 10.0
    retries: int = 2


@dataclass(frozen=True)
class AuthConfig:
    """Panel credentials and session policy.

    ``password`` and ``secret_key`` are excluded from ``repr`` so an accidental
    ``logger.debug(config)`` cannot print them.
    """

    username: str
    password: str = field(repr=False)
    secret_key: str = field(repr=False)
    session_max_age_s: int = 3600
    cookie_secure: bool = False
    max_login_attempts: int = 10
    login_window_s: int = 300


@dataclass(frozen=True)
class Config:
    """Main configuration object for the whole service."""

    api: APIConfig
    auth: AuthConfig
    version: str = "1.0.0"
