"""Persistence layer for users.

Repository methods either return a value or raise: the previous version swallowed
every exception (``except Exception: log``) and returned ``None``, which the API
reported as "not unique" or "not found" even when the database was down.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from log.config import logger
from sqlalchemy import select
from sqlalchemy.orm import Session

from DataBase.models import Devices, Users, utcnow

# Columns a client is allowed to change through UserUpdate.
MUTABLE_USER_FIELDS = frozenset({"tag", "devices", "device_counter", "active"})


class UserRepo:
    """CRUD operations for :class:`Users`."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_user(self, user_id: int, tag: str | None = None, create_time: datetime | None = None) -> Users:
        """Insert a user and return the committed instance.

        Raises:
            sqlalchemy.exc.IntegrityError: ``user_id`` already exists.
        """
        user = Users(user_id=user_id, tag=tag, create_time=create_time or utcnow())
        try:
            self.db.add(user)
            self.db.commit()
        except Exception:
            self.db.rollback()
            logger.error("Failed to create user user_id={}", user_id, exc_info=True)
            raise
        self.db.refresh(user)
        logger.info("Created user user_id={}", user.user_id)
        return user

    def get_user_by_id(self, user_id: int) -> Users | None:
        """Return the user with this Telegram id, or ``None``."""
        try:
            return self.db.execute(select(Users).where(Users.user_id == user_id)).scalar_one_or_none()
        except Exception:
            self.db.rollback()
            logger.error("Failed to read user user_id={}", user_id, exc_info=True)
            raise

    def get_all_users(self, limit: int = 50, offset: int = 0) -> list[Users]:
        """Return one page of users ordered by id."""
        try:
            stmt = select(Users).order_by(Users.id).limit(limit).offset(offset)
            return list(self.db.execute(stmt).scalars())
        except Exception:
            self.db.rollback()
            logger.error("Failed to read users", exc_info=True)
            raise

    def update_user(self, user_id: int, values: Mapping[str, Any]) -> Users | None:
        """Apply an allow-listed patch to a user.

        Only fields in :data:`MUTABLE_USER_FIELDS` are written, so a crafted
        payload cannot move ``user_id``, rewrite ``create_time`` or reset ``id``.
        ``None`` values are skipped: partial-update semantics with explicit nulls
        would need a separate "cleared" marker, and nothing in the product clears
        a field today.

        Args:
            user_id: Telegram id of the user to update.
            values: Field/value pairs; unknown and non-null-only keys are ignored.

        Returns:
            The updated user, or ``None`` when it does not exist.
        """
        user = self.get_user_by_id(user_id)
        if user is None:
            return None

        changed = {key: value for key, value in values.items() if key in MUTABLE_USER_FIELDS and value is not None}
        if not changed:
            return user

        try:
            for key, value in changed.items():
                setattr(user, key, value)
            self.db.commit()
        except Exception:
            self.db.rollback()
            logger.error("Failed to update user user_id={}", user_id, exc_info=True)
            raise
        self.db.refresh(user)
        logger.info("Updated user user_id={} fields={}", user_id, sorted(changed))
        return user

    def delete_user(self, user_id: int) -> Users | None:
        """Delete a user; ``None`` when it does not exist."""
        user = self.get_user_by_id(user_id)
        if user is None:
            return None
        try:
            self.db.delete(user)
            self.db.commit()
        except Exception:
            self.db.rollback()
            logger.error("Failed to delete user user_id={}", user_id, exc_info=True)
            raise
        logger.info("Deleted user user_id={}", user_id)
        return user

    def get_devices(self, user_id: int) -> list[Devices]:
        """Return the devices owned by ``user_id``.

        Ownership lives in ``Users.devices``; filtering server-side avoids
        shipping every device of every user to the bot.
        """
        user = self.get_user_by_id(user_id)
        if user is None or not user.devices:
            return []
        try:
            stmt = select(Devices).where(Devices.device_id.in_(user.devices)).order_by(Devices.device_id)
            return list(self.db.execute(stmt).scalars())
        except Exception:
            self.db.rollback()
            logger.error("Failed to read devices of user_id={}", user_id, exc_info=True)
            raise


__all__ = ["UserRepo"]
