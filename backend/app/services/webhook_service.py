import hashlib
import hmac
import logging
from typing import Any
from uuid import UUID

from app.core.config import Settings, get_settings
from app.core.exceptions import AuthenticationError
from app.db.github_repo import GitHubRepositoryStore
from app.db.scans_repo import ScansRepository
from app.db.webhook_events_repo import WebhookEventsRepository
from app.schemas.github import WebhookAck

logger = logging.getLogger(__name__)

_SUPPORTED_PR_ACTIONS = {"opened", "synchronize", "reopened"}


def verify_github_signature(
    *,
    raw_body: bytes,
    signature_header: str | None,
    webhook_secret: str,
) -> None:
    """Verify X-Hub-Signature-256 HMAC-SHA256 in constant time."""
    if not signature_header or not signature_header.startswith("sha256="):
        raise AuthenticationError(
            "Missing or malformed GitHub webhook signature",
            error_code="WEBHOOK_SIGNATURE_INVALID",
        )
    digest = hmac.new(webhook_secret.encode(), raw_body, hashlib.sha256).hexdigest()
    expected = f"sha256={digest}"
    if not hmac.compare_digest(signature_header, expected):
        raise AuthenticationError(
            "Invalid GitHub webhook signature",
            error_code="WEBHOOK_SIGNATURE_INVALID",
        )


class WebhookService:
    """Validates GitHub webhook signatures, maintains installation state, and enqueues scans."""

    def __init__(
        self,
        *,
        webhook_repo: WebhookEventsRepository,
        github_repo: GitHubRepositoryStore,
        scans_repo: ScansRepository | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._webhook_repo = webhook_repo
        self._github_repo = github_repo
        self._scans_repo = scans_repo
        self._settings = settings or get_settings()

    def handle_github_webhook(
        self,
        *,
        raw_body: bytes,
        signature_header: str | None,
        delivery_id: str | None,
        event_type: str | None,
        payload: dict[str, Any],
    ) -> tuple[int, WebhookAck]:
        secret = self._settings.GITHUB_WEBHOOK_SECRET
        if secret is None or not secret.get_secret_value().strip():
            raise AuthenticationError(
                "Webhook verification secret not configured",
                error_code="WEBHOOK_CONFIG_ERROR",
            )

        verify_github_signature(
            raw_body=raw_body,
            signature_header=signature_header,
            webhook_secret=secret.get_secret_value(),
        )

        if event_type == "installation":
            self._handle_installation_event(payload)
            return 200, WebhookAck(status="installation_updated", delivery_id=delivery_id)

        if event_type == "installation_repositories":
            self._handle_installation_repos_event(payload)
            return 200, WebhookAck(status="repositories_updated", delivery_id=delivery_id)

        if event_type == "pull_request_review_comment":
            self._handle_review_comment_feedback(payload)
            return 200, WebhookAck(status="feedback_recorded", delivery_id=delivery_id)

        if event_type != "pull_request":
            return 200, WebhookAck(status="ignored", delivery_id=delivery_id)

        action = str(payload.get("action", ""))
        if action not in _SUPPORTED_PR_ACTIONS:
            return 200, WebhookAck(status="ignored", delivery_id=delivery_id)

        if not delivery_id:
            return 400, WebhookAck(status="missing_delivery_id")

        installation_id = int(payload["installation"]["id"])
        github_repo_id = int(payload["repository"]["id"])
        pr = payload["pull_request"]
        pr_number = int(pr["number"])
        head_sha = str(pr["head"]["sha"])

        outcome_data = self._webhook_repo.enqueue_pr_webhook_scan(
            delivery_id=delivery_id,
            github_installation_id=installation_id,
            github_repo_id=github_repo_id,
            event_type=event_type,
            action=action,
            pr_number=pr_number,
            head_sha=head_sha,
        )
        outcome = str(outcome_data.get("outcome", "skipped"))
        if outcome == "duplicate_delivery":
            return 200, WebhookAck(status="duplicate_ignored", delivery_id=delivery_id)
        if outcome == "duplicate_revision":
            return 200, WebhookAck(status="duplicate_revision", delivery_id=delivery_id)
        if outcome != "enqueued":
            return 200, WebhookAck(status="skipped", delivery_id=delivery_id)

        scan_id = str(outcome_data["scan_id"])
        logger.info(
            "Enqueued durable PR scan job",
            extra={"delivery_id": delivery_id, "scan_id": scan_id},
        )
        return 202, WebhookAck(status="accepted", delivery_id=delivery_id, scan_id=scan_id)

    def _handle_installation_event(self, payload: dict[str, Any]) -> None:
        action = str(payload.get("action", ""))
        installation = payload.get("installation", {})
        inst_id = installation.get("id")
        if inst_id is None:
            return
        status_map = {"deleted": "deleted", "suspend": "suspended", "unsuspend": "active"}
        if action in status_map:
            self._github_repo.update_installation_status_by_github_id(
                int(inst_id), status=status_map[action]
            )

    def _handle_installation_repos_event(self, payload: dict[str, Any]) -> None:
        installation = payload.get("installation", {})
        inst_id = installation.get("id")
        if inst_id is None:
            return
        removed = payload.get("repositories_removed", [])
        if isinstance(removed, list) and removed:
            repo_ids = [int(r["id"]) for r in removed if isinstance(r, dict) and "id" in r]
            self._github_repo.remove_repositories_by_github_ids(int(inst_id), repo_ids)

    def _handle_review_comment_feedback(self, payload: dict[str, Any]) -> None:
        if self._scans_repo is None:
            return
        action = str(payload.get("action", ""))
        comment = payload.get("comment") or {}
        if not isinstance(comment, dict):
            return
        comment_id = comment.get("id")
        if not isinstance(comment_id, int):
            return
        body_lower = str(comment.get("body") or "").lower()
        is_dismissal = action == "deleted" or (
            action in ("created", "edited")
            and any(kw in body_lower for kw in ("false positive", "wontfix", "dismiss", "ignore"))
        )
        if is_dismissal:
            try:
                self._scans_repo.mark_finding_dismissed_by_comment_id(comment_id)
            except Exception as exc:
                logger.warning("Failed to record comment dismissal feedback: %s", exc)


def compute_retry_delay_seconds(attempts: int) -> int:
    """Exponential backoff schedule (30s, 120s, 300s) for transient job failures."""
    schedule = (30, 120, 300)
    idx = min(max(0, attempts - 1), len(schedule) - 1)
    return schedule[idx]


def is_retryable_error(error_code: str) -> bool:
    return error_code in {
        "AI_TIMEOUT",
        "AI_RATE_LIMITED",
        "AI_PROVIDER_ERROR",
        "GITHUB_RATE_LIMITED",
        "GITHUB_UPSTREAM_5XX",
        "DATABASE_ERROR",
    }


def _safe_uuid(value: Any) -> UUID | None:
    if value is None:
        return None
    return UUID(str(value))
