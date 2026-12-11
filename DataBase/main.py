"""DataBase API service entry point.

Tables are **not** created at import time any more: that made ``import main`` a
destructive operation, broke the test suite, and raced when two replicas started
together. Schema changes are applied by ``alembic upgrade head`` (see
``entrypoint.sh``); ``/health`` reports readiness including the database.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import Depends, FastAPI, Request, status
from fastapi.responses import JSONResponse
from log.config import logger
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from API import device_router, user_router
from API.routs import pydantic_models as pd_md
from DataBase.core.db_connection import check_database, get_db

VERSION = "1.0.0"


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    logger.info("DataBase API {} starting", VERSION)
    yield
    logger.info("DataBase API stopped")


app = FastAPI(
    title="IoT Butler - DataBase API",
    description="Users and devices storage for the IoT Butler smart home stack.",
    version=VERSION,
    lifespan=lifespan,
)

app.include_router(user_router)
app.include_router(device_router)


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_error_handler(_request: Request, exc: SQLAlchemyError) -> JSONResponse:
    """Never leak a driver message or a stack trace to the caller."""
    logger.error("Unhandled database error", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": "database unavailable"},
    )


@app.get("/health", response_model=pd_md.Health, tags=["health"])
def health(db: Session = Depends(get_db)) -> pd_md.Health:
    """Readiness probe: the service is ready when the database answers."""
    if not check_database(db):
        return JSONResponse(  # type: ignore[return-value]
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "degraded", "database": "down"},
        )
    return pd_md.Health(status="ok", database="up")


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    return {"service": "iot-butler-database", "version": VERSION, "docs": "/docs"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)  # noqa: S104 - container entry point
