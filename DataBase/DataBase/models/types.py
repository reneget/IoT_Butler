"""Portable column types.

``Users.devices`` is a list of device ids. PostgreSQL has a native ``ARRAY``;
SQLite (used by the test suite) does not, so the type falls back to JSON there.
Keeping the choice in one place lets the same models run against both engines.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import JSON, Integer, TypeDecorator
from sqlalchemy.dialects import postgresql


class IntList(TypeDecorator):
    """A list of integers: ``ARRAY(INTEGER)`` on PostgreSQL, JSON elsewhere."""

    impl = JSON
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(postgresql.ARRAY(Integer))
        return dialect.type_descriptor(JSON())

    def process_bind_param(self, value: Any, dialect) -> list[int] | None:
        if value is None:
            return None
        return [int(item) for item in value]

    def process_result_value(self, value: Any, dialect) -> list[int] | None:
        if value is None:
            return None
        return [int(item) for item in value]
