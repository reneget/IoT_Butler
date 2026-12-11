"""ORM model for a bot user."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import BigInteger, Boolean, Column, DateTime, Integer, String
from sqlalchemy.sql import func

from DataBase.core.db_connection import Base
from DataBase.models.types import IntList


def utcnow() -> datetime:
    """Timezone-aware UTC timestamp used as a Python-side default."""
    return datetime.now(UTC)


class Users(Base):
    """A Telegram user of the smart home bot."""

    __tablename__ = "Users"

    id = Column(Integer, primary_key=True, autoincrement=True, nullable=False)
    # Telegram ids exceed 32 bits, so BIGINT is required.
    user_id = Column(BigInteger, unique=True, nullable=False, index=True)
    tag = Column(String(64), nullable=True)
    devices = Column(IntList, nullable=False, default=list, server_default="{}")
    device_counter = Column(Integer, nullable=False, default=0, server_default="0")
    active = Column(Boolean, nullable=False, default=True, server_default="true")
    create_time = Column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())

    def __repr__(self) -> str:
        # Deliberately short: repr() ends up in logs, keep personal data out.
        return f"Users(id={self.id}, user_id={self.user_id}, active={self.active})"


__all__ = ["Users", "utcnow"]
