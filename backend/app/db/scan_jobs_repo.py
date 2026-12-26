from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from supabase import Client

from app.db.base import extract_rows, raise_for_db_error


class ScanJobsRepository:
    """Durable PostgreSQL job queue repository backed by FOR UPDATE SKIP LOCKED RPCs."""

    def __init__(self, db: Client) -> None:
        self._db = db

    def claim_next_job(
        self,
        *,
        worker_id: str,
        lease_seconds: int = 180,
        max_user_concurrency: int = 2,
    ) -> dict[str, Any] | None:
        try:
            res = self._db.rpc(
                "claim_next_scan_job",
                {
                    "p_worker_id": worker_id,
                    "p_lease_seconds": lease_seconds,
                    "p_max_user_concurrency": max_user_concurrency,
                },
            ).execute()
            rows = extract_rows(res)
            return rows[0] if rows else None
        except Exception as exc:
            raise_for_db_error(exc, "scan_jobs.claim_next_job")
            return None

    def complete_job(self, job_id: UUID) -> None:
        try:
            (
                self._db.table("scan_jobs")
                .update({"status": "completed", "lease_expires_at": None})
                .eq("id", str(job_id))
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "scan_jobs.complete_job")

    def reschedule_job(
        self,
        job_id: UUID,
        *,
        next_run_at: datetime,
        error_code: str,
        error_message: str,
    ) -> None:
        try:
            (
                self._db.table("scan_jobs")
                .update(
                    {
                        "status": "pending",
                        "locked_by": None,
                        "locked_at": None,
                        "lease_expires_at": None,
                        "next_run_at": next_run_at.astimezone(UTC).isoformat(),
                        "last_error_code": error_code,
                        "last_error_message": error_message,
                    }
                )
                .eq("id", str(job_id))
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "scan_jobs.reschedule_job")

    def fail_job(
        self,
        job_id: UUID,
        *,
        error_code: str,
        error_message: str,
    ) -> None:
        try:
            (
                self._db.table("scan_jobs")
                .update(
                    {
                        "status": "failed",
                        "lease_expires_at": None,
                        "last_error_code": error_code,
                        "last_error_message": error_message,
                    }
                )
                .eq("id", str(job_id))
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "scan_jobs.fail_job")

    def fail_exhausted_abandoned_jobs(self) -> int:
        """Transition expired processing jobs with exhausted attempts to terminal failed state."""
        now_iso = datetime.now(UTC).isoformat()
        try:
            res = (
                self._db.table("scan_jobs")
                .select("id, scan_id, user_id, webhook_event_id, attempts, max_attempts")
                .eq("status", "processing")
                .lt("lease_expires_at", now_iso)
                .execute()
            )
            rows = extract_rows(res)
            exhausted = [r for r in rows if int(r["attempts"]) >= int(r["max_attempts"])]
            for job in exhausted:
                self.fail_job(
                    UUID(str(job["id"])),
                    error_code="SCAN_INTERRUPTED",
                    error_message="Scan job lease expired after maximum retry attempts.",
                )
                (
                    self._db.table("scan_results")
                    .update(
                        {
                            "scan_status": "failed",
                            "error_code": "SCAN_INTERRUPTED",
                            "error_message": "Scan interrupted after maximum worker retries.",
                            "completed_at": now_iso,
                        }
                    )
                    .eq("id", str(job["scan_id"]))
                    .eq("user_id", str(job["user_id"]))
                    .execute()
                )
                if job.get("webhook_event_id"):
                    (
                        self._db.table("webhook_events")
                        .update(
                            {
                                "processing_status": "failed",
                                "error_message": "SCAN_INTERRUPTED",
                                "processed_at": now_iso,
                            }
                        )
                        .eq("id", str(job["webhook_event_id"]))
                        .execute()
                    )
            return len(exhausted)
        except Exception as exc:
            raise_for_db_error(exc, "scan_jobs.fail_exhausted_abandoned_jobs")
            return 0
