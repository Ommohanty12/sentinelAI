import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from postgrest.types import CountMethod
from supabase import Client

from app.core.exceptions import ResourceNotFoundError
from app.db.base import extract_rows, is_missing_column_error, raise_for_db_error
from app.schemas.scan import SecurityFinding, SeverityLevel

logger = logging.getLogger(__name__)

_SEVERITY_RANK: dict[str, int] = {
    SeverityLevel.CRITICAL.value: 5,
    SeverityLevel.HIGH.value: 4,
    SeverityLevel.MEDIUM.value: 3,
    SeverityLevel.LOW.value: 2,
    SeverityLevel.INFO.value: 1,
}


def highest_severity(findings: list[SecurityFinding]) -> str | None:
    if not findings:
        return None
    return max(findings, key=lambda f: _SEVERITY_RANK.get(f.severity.value, 0)).severity.value


class ScansRepository:
    """User-scoped persistence for scan_results and security_findings."""

    def __init__(self, db: Client) -> None:
        self._db = db

    def create_sandbox_scan(
        self,
        user_id: UUID,
        *,
        language: str,
    ) -> dict[str, Any]:
        payload = {
            "user_id": str(user_id),
            "repository_id": None,
            "scan_type": "sandbox",
            "language": language,
            "pr_number": None,
            "head_sha": None,
            "scan_status": "processing",
        }
        try:
            res = self._db.table("scan_results").insert(payload).execute()
        except Exception as exc:
            raise_for_db_error(exc, "scans.create_sandbox_scan")
        rows = extract_rows(res)
        return rows[0]

    def complete_scan(
        self,
        scan_id: UUID,
        user_id: UUID,
        *,
        scan_status: str,
        summary: str,
        findings_with_fp: list[dict[str, Any]],
        processing_duration_ms: int,
        tokens_saved: int = 0,
        review_posted: bool = False,
        review_url: str | None = None,
    ) -> dict[str, Any]:
        findings: list[SecurityFinding] = [item["finding"] for item in findings_with_fp]
        if findings_with_fp:
            finding_rows = [
                {
                    "scan_id": str(scan_id),
                    "user_id": str(user_id),
                    "category": item["finding"].category,
                    "severity": item["finding"].severity.value,
                    "title": item["finding"].title,
                    "file_path": item["finding"].file_path,
                    "line_start": item["finding"].line_start,
                    "line_end": item["finding"].line_end,
                    "description": item["finding"].description,
                    "evidence": item["finding"].evidence,
                    "recommendation": item["finding"].recommendation,
                    "confidence": item["finding"].confidence,
                    "fingerprint": item["fingerprint"],
                }
                for item in findings_with_fp
            ]
            try:
                self._db.table("security_findings").insert(finding_rows).execute()
            except Exception as exc:
                raise_for_db_error(exc, "scans.insert_findings")

        updates = {
            "scan_status": scan_status,
            "summary": summary,
            "total_findings": len(findings),
            "highest_severity": highest_severity(findings),
            "processing_duration_ms": max(0, processing_duration_ms),
            "tokens_saved": max(0, tokens_saved),
            "review_posted": review_posted,
            "review_url": review_url,
            "completed_at": datetime.now(UTC).isoformat(),
        }
        try:
            res = (
                self._db.table("scan_results")
                .update(updates)
                .eq("id", str(scan_id))
                .eq("user_id", str(user_id))
                .execute()
            )
        except Exception as exc:
            if not is_missing_column_error(exc, "tokens_saved"):
                raise_for_db_error(exc, "scans.complete_scan")
            logger.warning(
                "scan_results.tokens_saved column missing; "
                "apply 0007_review_profiles_and_metrics.sql"
            )
            legacy_updates = {k: v for k, v in updates.items() if k != "tokens_saved"}
            try:
                res = (
                    self._db.table("scan_results")
                    .update(legacy_updates)
                    .eq("id", str(scan_id))
                    .eq("user_id", str(user_id))
                    .execute()
                )
            except Exception as fallback_exc:
                raise_for_db_error(fallback_exc, "scans.complete_scan")
        rows = extract_rows(res)
        return rows[0] if rows else updates

    def fail_scan(
        self,
        scan_id: UUID,
        user_id: UUID,
        *,
        error_code: str,
        error_message: str,
        processing_duration_ms: int,
    ) -> None:
        try:
            (
                self._db.table("scan_results")
                .update(
                    {
                        "scan_status": "failed",
                        "error_code": error_code,
                        "error_message": error_message,
                        "processing_duration_ms": max(0, processing_duration_ms),
                        "completed_at": datetime.now(UTC).isoformat(),
                    }
                )
                .eq("id", str(scan_id))
                .eq("user_id", str(user_id))
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "scans.fail_scan")

    def get_scan_with_findings(
        self,
        scan_id: UUID,
        user_id: UUID,
        *,
        scan_type: str | None = None,
    ) -> dict[str, Any]:
        uid = str(user_id)
        try:
            query = (
                self._db.table("scan_results")
                .select("*, repositories(full_name)")
                .eq("id", str(scan_id))
                .eq("user_id", uid)
            )
            if scan_type is not None:
                query = query.eq("scan_type", scan_type)
            scan_res = query.limit(1).execute()
        except Exception as exc:
            raise_for_db_error(exc, "scans.get_scan_with_findings")
        rows = extract_rows(scan_res)
        if not rows:
            raise ResourceNotFoundError("Scan not found")

        scan_row = rows[0]
        repo_rel = scan_row.pop("repositories", None)
        if isinstance(repo_rel, dict):
            scan_row["repository_name"] = repo_rel.get("full_name")

        try:
            findings_res = (
                self._db.table("security_findings")
                .select("*")
                .eq("scan_id", str(scan_id))
                .eq("user_id", uid)
                .order("created_at", desc=False)
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "scans.get_findings")

        scan_row["findings"] = extract_rows(findings_res)
        return scan_row

    def list_scans(
        self,
        user_id: UUID,
        *,
        scan_type: str | None = None,
        scan_status: str | None = None,
        severity: str | None = None,
        repository_id: UUID | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        offset = (page - 1) * page_size
        try:
            query = (
                self._db.table("scan_results")
                .select("*, repositories(full_name)", count=CountMethod.exact)
                .eq("user_id", str(user_id))
            )
            if scan_type:
                query = query.eq("scan_type", scan_type)
            if scan_status:
                query = query.eq("scan_status", scan_status)
            if severity:
                query = query.eq("highest_severity", severity)
            if repository_id:
                query = query.eq("repository_id", str(repository_id))
            if date_from:
                query = query.gte("created_at", date_from)
            if date_to:
                query = query.lte("created_at", date_to)

            res = (
                query.order("created_at", desc=True).range(offset, offset + page_size - 1).execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "scans.list_scans")

        rows = extract_rows(res)
        for row in rows:
            repo_rel = row.pop("repositories", None)
            if isinstance(repo_rel, dict):
                row["repository_name"] = repo_rel.get("full_name")

        total = int(getattr(res, "count", None) or len(rows))
        return rows, total
