from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from supabase import Client

from app.db.base import raise_for_db_error


class WebhookEventsRepository:
    """Persistence for webhook_events and atomic PR scan enqueue RPC."""

    def __init__(self, db: Client) -> None:
        self._db = db

    def enqueue_pr_webhook_scan(
        self,
        *,
        delivery_id: str,
        github_installation_id: int,
        github_repo_id: int,
        event_type: str,
        action: str,
        pr_number: int,
        head_sha: str,
    ) -> dict[str, Any]:
        try:
            res = self._db.rpc(
                "enqueue_pr_webhook_scan",
                {
                    "p_delivery_id": delivery_id,
                    "p_github_installation_id": github_installation_id,
                    "p_github_repo_id": github_repo_id,
                    "p_event_type": event_type,
                    "p_action": action,
                    "p_pr_number": pr_number,
                    "p_head_sha": head_sha,
                },
            ).execute()
            if isinstance(res.data, dict):
                return res.data
            return {"outcome": "unknown"}
        except Exception as exc:
            raise_for_db_error(exc, "webhook_events.enqueue_pr_webhook_scan")
            return {"outcome": "error"}

    def mark_status(
        self,
        webhook_event_id: UUID,
        *,
        status: str,
        error_message: str | None = None,
    ) -> None:
        try:
            (
                self._db.table("webhook_events")
                .update(
                    {
                        "processing_status": status,
                        "error_message": error_message,
                        "processed_at": datetime.now(UTC).isoformat(),
                    }
                )
                .eq("id", str(webhook_event_id))
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "webhook_events.mark_status")
