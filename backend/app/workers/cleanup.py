import logging
from datetime import UTC, datetime, timedelta

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.client import get_supabase_client

logger = logging.getLogger(__name__)


def run_retention_cleanup(
    *,
    ephemeral_hours: int = 24,
    webhook_days: int = 30,
    scan_days: int = 180,
) -> dict[str, int]:
    """Prune expired ephemeral state, old webhook/job records, and expired scan history."""
    db = get_supabase_client()
    now = datetime.now(UTC)
    ephemeral_cutoff = (now - timedelta(hours=ephemeral_hours)).isoformat()
    webhook_cutoff = (now - timedelta(days=webhook_days)).isoformat()
    scan_cutoff = (now - timedelta(days=scan_days)).isoformat()

    oauth_res = db.table("oauth_states").delete().lt("expires_at", ephemeral_cutoff).execute()
    rl_res = db.table("rate_limits").delete().lt("window_start", ephemeral_cutoff).execute()
    jobs_res = (
        db.table("scan_jobs")
        .delete()
        .in_("status", ["completed", "failed"])
        .lt("updated_at", webhook_cutoff)
        .execute()
    )
    wh_res = (
        db.table("webhook_events")
        .delete()
        .in_("processing_status", ["completed", "failed", "skipped"])
        .lt("received_at", webhook_cutoff)
        .execute()
    )
    scans_res = db.table("scan_results").delete().lt("created_at", scan_cutoff).execute()
    audit_res = db.table("audit_logs").delete().lt("created_at", scan_cutoff).execute()

    return {
        "oauth_states": len(oauth_res.data or []),
        "rate_limits": len(rl_res.data or []),
        "scan_jobs": len(jobs_res.data or []),
        "webhook_events": len(wh_res.data or []),
        "scan_results": len(scans_res.data or []),
        "audit_logs": len(audit_res.data or []),
    }


def main() -> None:
    settings = get_settings()
    configure_logging(settings.LOG_LEVEL)
    summary = run_retention_cleanup()
    logger.info("Retention cleanup completed: %s", summary)


if __name__ == "__main__":
    main()
