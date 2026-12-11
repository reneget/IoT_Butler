"""User endpoints.

Handlers are synchronous on purpose: the session behind ``get_db`` is a blocking
SQLAlchemy session, and FastAPI runs ``def`` handlers in a worker thread. Declared
``async def`` (as before) they would block the event loop on every query.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from log.config import logger
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from API.routs import pydantic_models as pd_md
from DataBase.core.db_connection import check_database, get_db
from DataBase.repositories import UserRepo

user_router = APIRouter(prefix="/user", tags=["user"])


@user_router.post(
    "/create/user",
    response_model=pd_md.User,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"model": pd_md.ErrorResponse, "description": "user_id already exists"}},
)
def create_user_route(user: pd_md.UserCreate, db: Session = Depends(get_db)) -> pd_md.User:
    """Create a user."""
    try:
        created = UserRepo(db).create_user(user_id=user.user_id, tag=user.tag)
    except IntegrityError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="user already exists") from exc
    except SQLAlchemyError as exc:
        logger.error("create_user failed", exc_info=True)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="database unavailable") from exc
    return pd_md.User.model_validate(created)


@user_router.get(
    "/get/user/{user_id}",
    response_model=pd_md.User,
    responses={404: {"model": pd_md.ErrorResponse, "description": "user not found"}},
)
def get_user_by_id_api(user_id: int = Path(gt=0), db: Session = Depends(get_db)) -> pd_md.User:
    """Return one user by Telegram id."""
    try:
        user = UserRepo(db).get_user_by_id(user_id)
    except SQLAlchemyError as exc:
        logger.error("get_user failed user_id={}", user_id, exc_info=True)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="database unavailable") from exc
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="user not found")
    return pd_md.User.model_validate(user)


@user_router.get("/get/all/users", response_model=list[pd_md.User])
def get_all_user_api(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> list[pd_md.User]:
    """Return one page of users."""
    try:
        users = UserRepo(db).get_all_users(limit=limit, offset=offset)
    except SQLAlchemyError as exc:
        logger.error("get_all_users failed", exc_info=True)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="database unavailable") from exc
    return [pd_md.User.model_validate(item) for item in users]


@user_router.get("/get/devices/{user_id}", response_model=list[pd_md.Device])
def get_user_devices_api(user_id: int = Path(gt=0), db: Session = Depends(get_db)) -> list[pd_md.Device]:
    """Return the devices owned by a user (filtered by the database)."""
    try:
        devices = UserRepo(db).get_devices(user_id)
    except SQLAlchemyError as exc:
        logger.error("get_user_devices failed user_id={}", user_id, exc_info=True)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="database unavailable") from exc
    return [pd_md.Device.model_validate(item) for item in devices]


@user_router.put(
    "/update/user/{user_id}",
    response_model=pd_md.User,
    responses={404: {"model": pd_md.ErrorResponse, "description": "user not found"}},
)
def update_user_api(
    user: pd_md.UserUpdate,
    user_id: int = Path(gt=0),
    db: Session = Depends(get_db),
) -> pd_md.User:
    """Apply a partial update. Only mutable fields are written."""
    try:
        updated = UserRepo(db).update_user(user_id, user.model_dump(exclude_unset=True))
    except SQLAlchemyError as exc:
        logger.error("update_user failed user_id={}", user_id, exc_info=True)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="database unavailable") from exc
    if updated is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="user not found")
    return pd_md.User.model_validate(updated)


@user_router.delete(
    "/delete/user/{user_id}",
    response_model=pd_md.User,
    responses={404: {"model": pd_md.ErrorResponse, "description": "user not found"}},
)
def delete_user_api(user_id: int = Path(gt=0), db: Session = Depends(get_db)) -> pd_md.User:
    """Delete a user."""
    try:
        deleted = UserRepo(db).delete_user(user_id)
    except SQLAlchemyError as exc:
        logger.error("delete_user failed user_id={}", user_id, exc_info=True)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="database unavailable") from exc
    if deleted is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="user not found")
    return pd_md.User.model_validate(deleted)


@user_router.get("/health", response_model=pd_md.Health, include_in_schema=False)
def healthcheck_api(db: Session = Depends(get_db)) -> pd_md.Health:
    """Legacy liveness path kept for existing deployments."""
    if not check_database(db):
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="database unavailable")
    return pd_md.Health(status="ok", database="up")
