"""Configuration objects for the DataBase service."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DBConfig:
    """Database connection settings.

    Attributes:
        url: SQLAlchemy DSN, e.g. ``postgresql://user:pass@host:5432/db``.
        echo: Log every SQL statement (development only; leaks row data).
        pool_size: Kept connections per worker process.
        pool_recycle_s: Recycle connections older than this many seconds.
    """

    url: str
    echo: bool = False
    pool_size: int = 5
    pool_recycle_s: int = 300


@dataclass(frozen=True)
class Config:
    """Main configuration object for the whole service."""

    db: DBConfig
    version: str = "1.0.0"
