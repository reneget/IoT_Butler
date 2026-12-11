"""AdminPanel service entry point."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from clients import api_client
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from log.config import logger
from security import SecurityHeadersMiddleware
from starlette.middleware.sessions import SessionMiddleware

from configurations import main_config
from routes import auth_routes, index_routes, user_routes
from shared.api_client import APIError, close_http_client

VERSION = "1.0.0"


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    logger.info("AdminPanel {} starting", VERSION)
    yield
    await close_http_client()
    logger.info("AdminPanel stopped")


app = FastAPI(
    title="IoT Butler - Admin Panel",
    description="User administration for the IoT Butler smart home stack.",
    version=VERSION,
    lifespan=lifespan,
)

# Same-origin cookie, HttpOnly by default, Secure when served over TLS.
app.add_middleware(
    SessionMiddleware,
    secret_key=main_config.auth.secret_key,
    max_age=main_config.auth.session_max_age_s,
    same_site="lax",
    https_only=main_config.auth.cookie_secure,
)
app.add_middleware(SecurityHeadersMiddleware)

app.mount("/static", StaticFiles(directory="static"), name="static")

app.include_router(index_routes.router)
app.include_router(auth_routes.router)
app.include_router(user_routes.router)


@app.get("/health", include_in_schema=False)
def health() -> dict[str, str]:
    """Liveness: the process is up."""
    return {"status": "ok"}


@app.get("/ready", include_in_schema=False)
async def ready():
    """Readiness: the DataBase API answers."""
    from fastapi.responses import JSONResponse

    try:
        async with api_client() as client:
            await client.health()
    except APIError:
        logger.error("Readiness probe failed", exc_info=True)
        return JSONResponse(status_code=503, content={"status": "degraded", "api": "down"})
    return {"status": "ok", "api": "up"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)  # noqa: S104 - container entry point
