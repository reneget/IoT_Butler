"""Tests for the repository layer - the place where the old code lied.

Every test here fails against the previous implementation: it swallowed
exceptions, returned ``None`` for both "not found" and "database broke", and let
a caller write any column through ``**kwargs``.
"""

from __future__ import annotations

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from DataBase.models import Devices, Users
from DataBase.repositories import DevicesRepo, UserRepo


def test_create_user_persists_row(db_session: Session) -> None:
    user = UserRepo(db_session).create_user(user_id=101, tag="alice")

    assert user.id is not None
    assert user.user_id == 101
    assert user.tag == "alice"
    assert user.devices == []
    assert user.device_counter == 0
    assert user.active is True
    assert user.create_time is not None


def test_create_duplicate_user_raises_integrity_error(db_session: Session) -> None:
    repo = UserRepo(db_session)
    repo.create_user(user_id=101, tag="alice")

    with pytest.raises(IntegrityError):
        repo.create_user(user_id=101, tag="impostor")

    # The session must be usable after the rollback.
    assert repo.get_user_by_id(101).tag == "alice"


def test_session_is_usable_after_failed_write(db_session: Session) -> None:
    repo = UserRepo(db_session)
    repo.create_user(user_id=5, tag="first")
    with pytest.raises(IntegrityError):
        repo.create_user(user_id=5, tag="second")

    assert repo.get_all_users(limit=10) != []


def test_get_user_by_id_returns_none_for_unknown(db_session: Session) -> None:
    assert UserRepo(db_session).get_user_by_id(424242) is None


def test_get_all_users_respects_pagination(db_session: Session) -> None:
    repo = UserRepo(db_session)
    for user_id in range(1, 6):
        repo.create_user(user_id=user_id, tag=f"u{user_id}")

    page = repo.get_all_users(limit=2, offset=2)

    assert [user.user_id for user in page] == [3, 4]


def test_update_user_only_writes_mutable_fields(db_session: Session) -> None:
    repo = UserRepo(db_session)
    created = repo.create_user(user_id=7, tag="bob")
    original_time = created.create_time
    original_id = created.id

    updated = repo.update_user(
        7,
        {
            "tag": "bobby",
            "active": False,
            "user_id": 999,  # not mutable: Telegram identity
            "id": 12345,  # not mutable: primary key
            "create_time": "2000-01-01T00:00:00",  # not mutable: audit field
            "devices": [1, 2],
        },
    )

    assert updated is not None
    assert updated.tag == "bobby"
    assert updated.active is False
    assert updated.devices == [1, 2]
    assert updated.user_id == 7
    assert updated.id == original_id
    assert updated.create_time == original_time


def test_update_unknown_user_returns_none(db_session: Session) -> None:
    assert UserRepo(db_session).update_user(999, {"active": False}) is None


def test_delete_user_removes_row_and_reports_missing(db_session: Session) -> None:
    repo = UserRepo(db_session)
    repo.create_user(user_id=11, tag="gone")

    assert repo.delete_user(11) is not None
    assert repo.get_user_by_id(11) is None
    assert repo.delete_user(11) is None


def test_get_devices_filters_by_ownership(db_session: Session) -> None:
    devices = DevicesRepo(db_session)
    mine = devices.create_device(title="Lamp", address="kitchen")
    devices.create_device(title="Someone else", address="garage")

    users = UserRepo(db_session)
    users.create_user(user_id=21, tag="owner")
    users.update_user(21, {"devices": [mine.device_id]})

    owned = users.get_devices(21)

    assert [device.device_id for device in owned] == [mine.device_id]


def test_get_devices_of_unknown_user_is_empty(db_session: Session) -> None:
    DevicesRepo(db_session).create_device(title="Lamp", address="kitchen")

    assert UserRepo(db_session).get_devices(999) == []


def test_device_update_only_writes_mutable_fields(db_session: Session) -> None:
    repo = DevicesRepo(db_session)
    device = repo.create_device(title="Lamp", address="kitchen")

    updated = repo.update_device(
        device.device_id,
        {"title": "Lamp 2", "active": True, "device_id": 999, "create_time": "x"},
    )

    assert updated is not None
    assert updated.title == "Lamp 2"
    assert updated.active is True
    assert updated.device_id == device.device_id


def test_device_delete_returns_none_when_missing(db_session: Session) -> None:
    repo = DevicesRepo(db_session)
    created = repo.create_device(title="Lamp", address="kitchen")

    assert isinstance(repo.delete_device(created.device_id), Devices)
    assert repo.delete_device(created.device_id) is None


def test_user_repr_does_not_dump_personal_data(db_session: Session) -> None:
    user = UserRepo(db_session).create_user(user_id=31, tag="private-tag")

    assert "private-tag" not in repr(user)
    assert isinstance(user, Users)


def test_device_repr_keeps_title(db_session: Session) -> None:
    device = DevicesRepo(db_session).create_device(title="Hall light", address="hall")

    assert "Hall light" in repr(device)
