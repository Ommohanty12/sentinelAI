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

_EXTENDED_SCAN_COLUMNS = ("provider", "model_used", "pr_title", "tokens_used")
_EXTENDED_FINDING_COLUMNS = ("suggested_fix_code", "github_comment_id", "dismissed", "dismissed_at")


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
        provider: str = "gemini",
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "user_id": str(user_id),
            "repository_id": None,
            "scan_type": "sandbox",
            "language": language,
            "pr_number": None,
            "head_sha": None,
            "scan_status": "processing",
            "provider": provider,
        }
        try:
            res = self._db.table("scan_results").insert(payload).execute()
        except Exception as exc:
            if not is_missing_column_error(exc, "provider"):
                raise_for_db_error(exc, "scans.create_sandbox_scan")
            legacy = {k: v for k, v in payload.items() if k != "provider"}
            try:
                res = self._db.table("scan_results").insert(legacy).execute()
            except Exception as fallback_exc:
                raise_for_db_error(fallback_exc, "scans.create_sandbox_scan")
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
        tokens_used: int = 0,
        provider: str = "gemini",
        model_used: str | None = None,
        pr_title: str | None = None,
        review_posted: bool = False,
        review_url: str | None = None,
        comment_ids_by_loc: dict[tuple[str, int], int] | None = None,
    ) -> dict[str, Any]:
        findings: list[SecurityFinding] = [item["finding"] for item in findings_with_fp]
        cid_map = comment_ids_by_loc or {}
        if findings_with_fp:
            finding_rows = []
            for item in findings_with_fp:
                f: SecurityFinding = item["finding"]
                gh_cid = (
                    cid_map.get((f.file_path, f.line_start)) if f.line_start is not None else None
                )
                row_data: dict[str, Any] = {
                    "scan_id": str(scan_id),
                    "user_id": str(user_id),
                    "category": f.category,
                    "severity": f.severity.value,
                    "title": f.title,
                    "file_path": f.file_path,
                    "line_start": f.line_start,
                    "line_end": f.line_end,
                    "description": f.description,
                    "evidence": f.evidence,
                    "recommendation": f.recommendation,
                    "suggested_fix_code": f.suggested_fix_code,
                    "github_comment_id": gh_cid,
                    "confidence": f.confidence,
                    "fingerprint": item["fingerprint"],
                }
                finding_rows.append(row_data)

            try:
                self._db.table("security_findings").insert(finding_rows).execute()
            except Exception as exc:
                if not any(is_missing_column_error(exc, c) for c in _EXTENDED_FINDING_COLUMNS):
                    raise_for_db_error(exc, "scans.insert_findings")
                legacy_rows = [
                    {k: v for k, v in r.items() if k not in _EXTENDED_FINDING_COLUMNS}
                    for r in finding_rows
                ]
                try:
                    self._db.table("security_findings").insert(legacy_rows).execute()
                except Exception as fallback_exc:
                    raise_for_db_error(fallback_exc, "scans.insert_findings")

        updates: dict[str, Any] = {
            "scan_status": scan_status,
            "summary": summary,
            "total_findings": len(findings),
            "highest_severity": highest_severity(findings),
            "processing_duration_ms": max(0, processing_duration_ms),
            "tokens_saved": max(0, tokens_saved),
            "tokens_used": max(0, tokens_used),
            "provider": provider,
            "model_used": model_used,
            "pr_title": pr_title,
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
            missing_ext = any(
                is_missing_column_error(exc, col)
                for col in (*_EXTENDED_SCAN_COLUMNS, "tokens_saved")
            )
            if not missing_ext:
                raise_for_db_error(exc, "scans.complete_scan")
            logger.warning("scan_results extended column missing; falling back to legacy update")
            drop_cols = {"tokens_saved", *_EXTENDED_SCAN_COLUMNS}
            legacy_updates = {k: v for k, v in updates.items() if k not in drop_cols}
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

    def dismiss_finding(
        self,
        *,
        scan_id: UUID,
        finding_id: UUID,
        user_id: UUID,
        dismissed: bool = True,
    ) -> dict[str, Any]:
        updates: dict[str, Any] = {
            "dismissed": dismissed,
            "dismissed_at": datetime.now(UTC).isoformat() if dismissed else None,
        }
        try:
            res = (
                self._db.table("security_findings")
                .update(updates)
                .eq("id", str(finding_id))
                .eq("scan_id", str(scan_id))
                .eq("user_id", str(user_id))
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "scans.dismiss_finding")
        rows = extract_rows(res)
        if not rows:
            raise ResourceNotFoundError("Finding not found")
        return rows[0]

    def mark_finding_dismissed_by_comment_id(self, github_comment_id: int) -> bool:
        try:
            res = (
                self._db.table("security_findings")
                .update(
                    {
                        "dismissed": True,
                        "dismissed_at": datetime.now(UTC).isoformat(),
                    }
                )
                .eq("github_comment_id", github_comment_id)
                .execute()
            )
        except Exception as exc:
            if is_missing_column_error(exc, "github_comment_id"):
                return False
            raise_for_db_error(exc, "scans.mark_finding_dismissed_by_comment_id")
        return len(extract_rows(res)) > 0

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
