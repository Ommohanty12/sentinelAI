import logging
from typing import Any

from postgrest.exceptions import APIError as PostgrestAPIError

from app.core.exceptions import DatabaseError
from app.core.logging import redact_secrets

logger = logging.getLogger(__name__)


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
