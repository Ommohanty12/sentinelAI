import logging
from typing import Any

from postgrest.exceptions import APIError as PostgrestAPIError

from app.core.exceptions import DatabaseError
from app.core.logging import redact_secrets

logger = logging.getLogger(__name__)


def is_missing_column_error(exc: Exception, column_name: str | None = None) -> bool:
    """Return True when PostgREST/Postgres reports a missing column on an unmigrated DB."""
    if not isinstance(exc, PostgrestAPIError):
        return False
    code = str(getattr(exc, "code", "") or "")
    msg = f"{getattr(exc, 'message', '')} {getattr(exc, 'details', '')} {exc}".lower()
    if (
        code not in {"42703", "PGRST204"}
        and "does not exist" not in msg
        and "schema cache" not in msg
    ):
        return False
    return column_name is None or column_name.lower() in msg


def raise_for_db_error(exc: Exception, context: str) -> None:
    """Convert raw PostgREST/Supabase exceptions into sanitized DatabaseError."""
    if isinstance(exc, PostgrestAPIError):
        logger.error("Database APIError during %s: code=%s", context, exc.code)
    else:
        logger.error("Database error during %s: %s", context, redact_secrets(str(exc)))
    raise DatabaseError() from exc


def extract_rows(response: Any) -> list[dict[str, Any]]:
    """Safely extract typed dict rows from a Supabase PostgREST response."""
    data = getattr(response, "data", None)
    if isinstance(data, list):
        return [row for row in data if isinstance(row, dict)]
    return []
