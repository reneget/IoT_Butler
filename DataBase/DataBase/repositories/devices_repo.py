"""Persistence layer for devices."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from log.config import logger
from sqlalchemy import select
from sqlalchemy.orm import Session

from DataBase.models import Devices, utcnow

# Columns a client is allowed to change through DeviceUpdate.
MUTABLE_DEVICE_FIELDS = frozenset({"title", "description", "address", "active"})


class DevicesRepo:
    """CRUD operations for :class:`Devices`."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_device(
        self,
        title: str,
        address: str,
        description: str = "",
        create_time: datetime | None = None,
    ) -> Devices:
        """Insert a device and return the committed instance."""
        device = Devices(
            title=title,
            description=description,
            address=address,
            create_time=create_time or utcnow(),
        )
        try:
            self.db.add(device)
            self.db.commit()
        except Exception:
            self.db.rollback()
            logger.error("Failed to create device title={!r}", title, exc_info=True)
            raise
        self.db.refresh(device)
        logger.info("Created device device_id={}", device.device_id)
        return device

    def get_device_by_id(self, device_id: int) -> Devices | None:
        """Return the device or ``None``."""
        try:
            return self.db.execute(select(Devices).where(Devices.device_id == device_id)).scalar_one_or_none()
        except Exception:
            self.db.rollback()
            logger.error("Failed to read device device_id={}", device_id, exc_info=True)
            raise

    def get_all_devices(self, limit: int = 100, offset: int = 0) -> list[Devices]:
        """Return one page of devices ordered by id."""
        try:
            stmt = select(Devices).order_by(Devices.device_id).limit(limit).offset(offset)
            return list(self.db.execute(stmt).scalars())
        except Exception:
            self.db.rollback()
            logger.error("Failed to read devices", exc_info=True)
            raise

    def update_device(self, device_id: int, values: Mapping[str, Any]) -> Devices | None:
        """Apply an allow-listed patch to a device.

        Args:
            device_id: Identifier of the device to update.
            values: Field/value pairs; unknown keys are ignored.

        Returns:
            The updated device, or ``None`` when it does not exist.
        """
        device = self.get_device_by_id(device_id)
        if device is None:
            return None

        changed = {key: value for key, value in values.items() if key in MUTABLE_DEVICE_FIELDS and value is not None}
        if not changed:
            return device

        try:
            for key, value in changed.items():
                setattr(device, key, value)
            self.db.commit()
        except Exception:
            self.db.rollback()
            logger.error("Failed to update device device_id={}", device_id, exc_info=True)
            raise
        self.db.refresh(device)
        logger.info("Updated device device_id={} fields={}", device_id, sorted(changed))
        return device

    def delete_device(self, device_id: int) -> Devices | None:
        """Delete a device; ``None`` when it does not exist."""
        device = self.get_device_by_id(device_id)
        if device is None:
            return None
        try:
            self.db.delete(device)
            self.db.commit()
        except Exception:
            self.db.rollback()
            logger.error("Failed to delete device device_id={}", device_id, exc_info=True)
            raise
        logger.info("Deleted device device_id={}", device_id)
        return device


__all__ = ["DevicesRepo"]
