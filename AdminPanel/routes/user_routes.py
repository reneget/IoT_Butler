"""User management routes."""

from __future__ import annotations

from typing import Any

from clients import api_client
from fastapi import APIRouter, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from log.config import logger

from auth import csrf_token_is_valid, get_csrf_token, require_auth
from shared.api_client import APIError
from validation import validate_user_id

router: APIRouter = APIRouter()
templates: Jinja2Templates = Jinja2Templates(directory="templates")

USERS_PAGE_ERROR = "Произошла ошибка при загрузке страницы пользователей."


async def _load_users() -> list[dict[str, Any]]:
    """Fetch the user list, returning an empty list when the API is unreachable."""
    try:
        async with api_client() as client:
            return await client.get_all_users(limit=200)
    except APIError:
        logger.error("Could not load users for rendering", exc_info=True)
        return []


def _render(
    request: Request,
    *,
    users: list[dict[str, Any]] | None = None,
    error: str | None = None,
    status_code: int = status.HTTP_200_OK,
) -> HTMLResponse:
    context: dict[str, Any] = {
        "users": users if users is not None else [],
        "active_tab": "users",
        "csrf": get_csrf_token(request),
    }
    if error:
        context["error"] = error
    return templates.TemplateResponse(request, "users.html", context, status_code=status_code)


@router.get("/users", response_class=HTMLResponse)
@require_auth
async def users_page(request: Request) -> HTMLResponse:
    """List every user."""
    try:
        async with api_client() as client:
            users = await client.get_all_users(limit=200)
    except APIError as exc:
        logger.error("Users page failed with an upstream error", exc_info=True)
        message = (
            "Сервис данных недоступен" if exc.status_code is None else f"Ошибка сервиса данных ({exc.status_code})"
        )
        return _render(request, error=message, status_code=status.HTTP_502_BAD_GATEWAY)

    return _render(request, users=users)


@router.post("/users/update/{user_id}", response_model=None)
@require_auth
async def update_user(request: Request, user_id: int, ban: str | None = Form(None), csrf: str = Form("")) -> Any:
    """Ban or unban a user (the only field the panel edits).

    The form is protected by a CSRF token: without it any third-party page could
    toggle a ban while the administrator is signed in.
    """
    if not csrf_token_is_valid(request, csrf):
        logger.warning("Rejected update without a valid CSRF token: user_id={}", user_id)
        return _render(
            request,
            users=await _load_users(),
            error="Форма устарела. Обновите страницу и попробуйте снова.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    is_valid, error_message, validated_id = validate_user_id(user_id)
    if not is_valid or validated_id is None:
        return _render(
            request,
            users=await _load_users(),
            error=error_message,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    # The checkbox posts "on" when checked, nothing when unchecked.
    active = ban != "on"
    try:
        async with api_client() as client:
            await client.update_user(validated_id, {"active": active})
    except APIError as exc:
        logger.error("User update failed user_id={}", validated_id, exc_info=True)
        message = (
            "Сервис данных недоступен"
            if exc.status_code is None
            else f"Не удалось обновить пользователя ({exc.status_code})"
        )
        return _render(
            request,
            users=await _load_users(),
            error=message,
            status_code=status.HTTP_502_BAD_GATEWAY,
        )

    logger.info("User {} set active={}", validated_id, active)
    return RedirectResponse(url="/users", status_code=303)
