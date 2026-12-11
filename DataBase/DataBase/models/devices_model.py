"""ORM model for an IoT device."""

from __future__ import annotations

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text
from sqlalchemy.sql import func

from DataBase.core.db_connection import Base
from DataBase.models.users_model import utcnow


class Devices(Base):
    """A device registered by a user."""

    __tablename__ = "Devices"

    device_id = Column(Integer, autoincrement=True, primary_key=True)
    title = Column(String(120), nullable=False)
    description = Column(Text, nullable=False, default="", server_default="")
    address = Column(String(255), nullable=False, index=True)
    active = Column(Boolean, nullable=False, default=False, server_default="false")
    create_time = Column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())

    def __repr__(self) -> str:
        return f"Devices(device_id={self.device_id}, title={self.title!r}, active={self.active})"


__all__ = ["Devices"]
