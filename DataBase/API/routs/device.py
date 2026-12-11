"""Device endpoints (synchronous handlers, see the note in ``user.py``)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from log.config import logger
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from API.routs import pydantic_models as pd_md
from DataBase.core.db_connection import get_db
from DataBase.repositories import DevicesRepo

device_router = APIRouter(prefix="/device", tags=["device"])


@device_router.post("/create/device", response_model=pd_md.Device, status_code=status.HTTP_201_CREATED)
def create_device_api(device: pd_md.DeviceCreate, db: Session = Depends(get_db)) -> pd_md.Device:
    """Create a device."""
    try:
        created = DevicesRepo(db).create_device(
            title=device.title,
            description=device.description,
            address=device.address,
        )
    except SQLAlchemyError as exc:
        logger.error("create_device failed", exc_info=True)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="database unavailable") from exc
    return pd_md.Device.model_validate(created)


@device_router.get(
    "/get/device/{device_id}",
    response_model=pd_md.Device,
    responses={404: {"model": pd_md.ErrorResponse, "description": "device not found"}},
)
def get_device_by_id_api(device_id: int = Path(gt=0), db: Session = Depends(get_db)) -> pd_md.Device:
    """Return one device."""
    try:
        device = DevicesRepo(db).get_device_by_id(device_id)
    except SQLAlchemyError as exc:
        logger.error("get_device failed device_id={}", device_id, exc_info=True)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="database unavailable") from exc
    if device is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="device not found")
    return pd_md.Device.model_validate(device)


@device_router.get("/get/all/devices", response_model=list[pd_md.Device])
def get_all_devices_api(
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> list[pd_md.Device]:
    """Return one page of devices."""
    try:
        devices = DevicesRepo(db).get_all_devices(limit=limit, offset=offset)
    except SQLAlchemyError as exc:
        logger.error("get_all_devices failed", exc_info=True)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="database unavailable") from exc
    return [pd_md.Device.model_validate(item) for item in devices]


@device_router.put(
    "/update/device/{device_id}",
    response_model=pd_md.Device,
    responses={404: {"model": pd_md.ErrorResponse, "description": "device not found"}},
)
def update_device_api(
    device: pd_md.DeviceUpdate,
    device_id: int = Path(gt=0),
    db: Session = Depends(get_db),
) -> pd_md.Device:
    """Apply a partial update."""
    try:
        updated = DevicesRepo(db).update_device(device_id, device.model_dump(exclude_unset=True))
    except SQLAlchemyError as exc:
        logger.error("update_device failed device_id={}", device_id, exc_info=True)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="database unavailable") from exc
    if updated is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="device not found")
    return pd_md.Device.model_validate(updated)


@device_router.delete(
    "/delete/device/{device_id}",
    response_model=pd_md.Device,
    responses={404: {"model": pd_md.ErrorResponse, "description": "device not found"}},
)
def delete_device_api(device_id: int = Path(gt=0), db: Session = Depends(get_db)) -> pd_md.Device:
    """Delete a device."""
    try:
        deleted = DevicesRepo(db).delete_device(device_id)
    except SQLAlchemyError as exc:
        logger.error("delete_device failed device_id={}", device_id, exc_info=True)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="database unavailable") from exc
    if deleted is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="device not found")
    return pd_md.Device.model_validate(deleted)
