import logging
from typing import Any
from uuid import UUID

from app.core.logging import redact_secrets
from app.db.audit_repo import AuditRepository

logger = logging.getLogger(__name__)

_FORBIDDEN_METADATA_KEYS = {"api_key", "key", "secret", "token", "code", "diff", "patch"}


def _sanitize_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
    if not metadata:
        return {}
    cleaned: dict[str, Any] = {}
    for k, v in metadata.items():
        if k.lower() in _FORBIDDEN_METADATA_KEYS:
            continue
        cleaned[k] = redact_secrets(v) if isinstance(v, str) else v
    return cleaned


class AuditService:
    """Centralized audit logger ensuring zero raw credentials or source code are persisted."""

    def __init__(self, repo: AuditRepository) -> None:
        self._repo = repo

    def log(
        self,
        *,
        user_id: UUID | None,
        event_type: str,
        description: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        safe_description = redact_secrets(description)
        safe_metadata = _sanitize_metadata(metadata)
        try:
            self._repo.append(
                user_id=user_id,
                event_type=event_type,
                description=safe_description,
                metadata=safe_metadata,
            )
        except Exception as exc:
            # Audit persistence failure should not mask primary domain diagnostics,
            # though it is logged as a high-visibility warning.
            logger.warning(
                "Failed to persist audit log (%s): %s", event_type, exc.__class__.__name__
            )
