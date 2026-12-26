import time
from datetime import UTC, datetime, timedelta
from typing import Any

from postgrest.types import CountMethod
from supabase import Client

from app.db.base import extract_rows, raise_for_db_error


class AdminRepository:
    """Platform-wide aggregate operational queries (strictly guarded by require_admin)."""

    def __init__(self, db: Client) -> None:
        self._db = db

    def get_platform_metrics(self) -> dict[str, Any]:
        thirty_days_ago = (datetime.now(UTC) - timedelta(days=30)).isoformat()
        try:
            users_res = self._db.table("profiles").select("id", count=CountMethod.exact).execute()
            scans_res = (
                self._db.table("scan_results")
                .select("user_id, scan_type, scan_status, processing_duration_ms, created_at")
                .limit(10000)
                .execute()
            )
            findings_res = (
                self._db.table("security_findings").select("id", count=CountMethod.exact).execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "admin.get_platform_metrics")

        total_users = int(getattr(users_res, "count", None) or 0)
        total_findings = int(getattr(findings_res, "count", None) or 0)
        scans = extract_rows(scans_res)

        active_users = {
            str(s["user_id"])
            for s in scans
            if isinstance(s.get("created_at"), str) and s["created_at"] >= thirty_days_ago
        }
        completed = [s for s in scans if s.get("scan_status") in ("completed", "partial")]
        failed = [s for s in scans if s.get("scan_status") == "failed"]
        pr_scans = [s for s in completed if s.get("scan_type") == "github_pr"]
        sandbox_scans = [s for s in completed if s.get("scan_type") == "sandbox"]
        latencies = [
            int(s["processing_duration_ms"])
            for s in completed
            if isinstance(s.get("processing_duration_ms"), int)
        ]
        avg_latency = round(sum(latencies) / len(latencies), 1) if latencies else None

        return {
            "total_users": total_users,
            "active_users_30d": len(active_users),
            "total_completed_scans": len(completed),
            "total_pr_scans": len(pr_scans),
            "total_sandbox_scans": len(sandbox_scans),
            "total_findings": total_findings,
            "failed_scans": len(failed),
            "avg_latency_ms": avg_latency,
        }

    def list_webhook_events(
        self,
        *,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        offset = (page - 1) * page_size
        try:
            query = self._db.table("webhook_events").select("*", count=CountMethod.exact)
            if status:
                query = query.eq("processing_status", status)
            res = (
                query.order("received_at", desc=True)
                .range(offset, offset + page_size - 1)
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "admin.list_webhook_events")
        rows = extract_rows(res)
        total = int(getattr(res, "count", None) or len(rows))
        return rows, total

    def get_system_health(self) -> dict[str, Any]:
        started = time.monotonic()
        now_iso = datetime.now(UTC).isoformat()
        try:
            self._db.table("profiles").select("id").limit(1).execute()
            pending_res = (
                self._db.table("scan_jobs")
                .select("id", count=CountMethod.exact)
                .eq("status", "pending")
                .execute()
            )
            stale_res = (
                self._db.table("scan_jobs")
                .select("id", count=CountMethod.exact)
                .eq("status", "processing")
                .lt("lease_expires_at", now_iso)
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "admin.get_system_health")

        latency_ms = round((time.monotonic() - started) * 1000, 2)
        return {
            "status": "ok",
            "db_latency_ms": latency_ms,
            "pending_jobs": int(getattr(pending_res, "count", None) or 0),
            "stale_jobs": int(getattr(stale_res, "count", None) or 0),
        }
