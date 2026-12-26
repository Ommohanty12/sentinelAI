from typing import Any
from uuid import UUID

from postgrest.types import CountMethod
from supabase import Client

from app.db.base import extract_rows, raise_for_db_error


class AuditRepository:
    """Append-only operational audit log persistence scoped by user_id."""

    def __init__(self, db: Client) -> None:
        self._db = db

    def append(
        self,
        *,
        user_id: UUID | None,
        event_type: str,
        description: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        try:
            (
                self._db.table("audit_logs")
                .insert(
                    {
                        "user_id": str(user_id) if user_id else None,
                        "event_type": event_type,
                        "description": description,
                        "metadata": metadata or {},
                    }
                )
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "audit.append")

    def list_by_user(
        self,
        user_id: UUID,
        *,
        event_type: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        offset = (page - 1) * page_size
        try:
            query = (
                self._db.table("audit_logs")
                .select(
                    "id, event_type, description, metadata, created_at",
                    count=CountMethod.exact,
                )
                .eq("user_id", str(user_id))
            )
            if event_type:
                query = query.eq("event_type", event_type)
            res = (
                query.order("created_at", desc=True).range(offset, offset + page_size - 1).execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "audit.list_by_user")
        rows = extract_rows(res)
        total = int(getattr(res, "count", None) or len(rows))
        return rows, total
