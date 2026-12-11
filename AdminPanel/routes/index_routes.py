"""Index route: the panel root redirects to the user list."""

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from log.config import logger

from auth import require_auth

router: APIRouter = APIRouter()


@router.get("/")
@require_auth
async def index(request: Request) -> RedirectResponse:
    """Redirect an authenticated administrator to the user list."""
    logger.debug("Index requested, redirecting to users")
    return RedirectResponse(url="/users", status_code=303)
