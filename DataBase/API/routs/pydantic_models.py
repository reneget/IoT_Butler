"""Request and response schemas for the DataBase API.

Two defects of the previous version are fixed here:

* ``DeviceUpdate`` declared ``Optional[str]`` **without** a default. In Pydantic v2
  that means "required but nullable", so a request that only toggled ``active``
  was rejected with 422. Every update field now defaults to ``None``.
* ``User.tag`` was typed ``str`` while the column is nullable, so any user with a
  NULL tag failed response validation with a 500.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

TAG_PATTERN = r"^[\w.@+-]{1,64}$"


class User(BaseModel):
    """A user as returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    tag: str | None = None
    devices: list[int] = Field(default_factory=list)
    device_counter: int = 0
    active: bool = True
    create_time: datetime

    @field_validator("devices", mode="before")
    @classmethod
    def _null_devices_to_empty(cls, value: object) -> object:
        return [] if value is None else value


class UserCreate(BaseModel):
    """Payload for ``POST /user/create/user``.

    ``create_time`` is assigned by the server; a value sent by a client is
    ignored instead of trusted.
    """

    model_config = ConfigDict(extra="ignore")

    user_id: int = Field(gt=0, description="Telegram user id (positive)")
    tag: str | None = Field(default=None, max_length=64)

    @field_validator("tag")
    @classmethod
    def _clean_tag(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class UserUpdate(BaseModel):
    """Partial update; only the fields present in the body are applied."""

    model_config = ConfigDict(extra="ignore")

    active: bool | None = None
    devices: list[int] | None = None
    device_counter: int | None = Field(default=None, ge=0)
    tag: str | None = Field(default=None, max_length=64)

    @field_validator("devices")
    @classmethod
    def _positive_ids(cls, value: list[int] | None) -> list[int] | None:
        if value is None:
            return None
        if any(item <= 0 for item in value):
            raise ValueError("device ids must be positive")
        return list(dict.fromkeys(value))


class Device(BaseModel):
    """A device as returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    device_id: int
    title: str
    description: str = ""
    address: str
    active: bool = False
    create_time: datetime


class DeviceCreate(BaseModel):
    """Payload for ``POST /device/create/device``."""

    model_config = ConfigDict(extra="ignore")

    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    address: str = Field(min_length=1, max_length=255)

    @field_validator("title", "description", "address")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()


class DeviceUpdate(BaseModel):
    """Partial update; only the fields present in the body are applied."""

    model_config = ConfigDict(extra="ignore")

    title: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    address: str | None = Field(default=None, min_length=1, max_length=255)
    active: bool | None = None


class Health(BaseModel):
    """Health/readiness answer."""

    status: str
    database: str


class ErrorResponse(BaseModel):
    """Error envelope used by every non-2xx answer."""

    detail: str
