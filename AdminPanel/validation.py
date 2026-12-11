"""Input validation helpers for the admin panel.

The previous version carried ~110 lines of ``brand``/``model``/``sizes``/
``avito_url`` validators copied from an unrelated marketplace project, plus a
``sanitize_input`` that HTML-escaped values by hand. Neither was used: Jinja2
autoescaping already escapes output, and escaping on input corrupts stored data.
Both are gone; what remains is what the panel actually validates.
"""

from __future__ import annotations

from typing import Any


def validate_user_id(user_id: Any) -> tuple[bool, str | None, int | None]:
    """Validate a Telegram user id coming from a form or path.

    Args:
        user_id: Raw value; may be a string from a form.

    Returns:
        ``(is_valid, error_message, parsed_id)``.
    """
    try:
        parsed = int(user_id)
    except (TypeError, ValueError):
        return False, "ID пользователя должен быть числом", None
    if parsed <= 0:
        return False, "ID пользователя должен быть положительным числом", None
    return True, None, parsed


__all__ = ["validate_user_id"]
