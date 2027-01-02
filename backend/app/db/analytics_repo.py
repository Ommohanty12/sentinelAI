import logging
from typing import Any
from uuid import UUID

from supabase import Client

from app.db.base import extract_rows, is_missing_column_error, raise_for_db_error

logger = logging.getLogger(__name__)


class AnalyticsRepository:
    """User-scoped data fetcher for dashboard KPIs, charts, and recent activity."""

    def __init__(self, db: Client) -> None:
        self._db = db

    def _build_scans_query(
        self,
        user_id: UUID,
        *,
        columns: str,
        scan_type: str | None = None,
        repository_id: UUID | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> Any:
        query = self._db.table("scan_results").select(columns).eq("user_id", str(user_id))
        if scan_type and scan_type != "all":
            query = query.eq("scan_type", scan_type)
        if repository_id:
            query = query.eq("repository_id", str(repository_id))
        if date_from:
            query = query.gte("created_at", date_from)
        if date_to:
            query = query.lte("created_at", date_to)
        return query.order("created_at", desc=True).limit(2000)

    def fetch_user_scans(
        self,
        user_id: UUID,
        *,
        scan_type: str | None = None,
        repository_id: UUID | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list[dict[str, Any]]:
        full_columns = (
            "id, repository_id, scan_type, language, pr_number, pr_title, head_sha, "
            "scan_status, provider, model_used, total_findings, highest_severity, "
            "processing_duration_ms, tokens_saved, tokens_used, review_url, created_at, "
            "repositories(full_name)"
        )
        legacy_columns = (
            "id, repository_id, scan_type, language, pr_number, head_sha, "
            "scan_status, total_findings, highest_severity, "
            "processing_duration_ms, review_url, created_at, repositories(full_name)"
        )
        try:
            res = self._build_scans_query(
                user_id,
                columns=full_columns,
                scan_type=scan_type,
                repository_id=repository_id,
                date_from=date_from,
                date_to=date_to,
            ).execute()
        except Exception as exc:
            if not any(
                is_missing_column_error(exc, col)
                for col in ("tokens_saved", "provider", "model_used", "pr_title", "tokens_used")
            ):
                raise_for_db_error(exc, "analytics.fetch_user_scans")
            logger.warning("scan_results extended column missing; falling back to legacy select")
            try:
                res = self._build_scans_query(
                    user_id,
                    columns=legacy_columns,
                    scan_type=scan_type,
                    repository_id=repository_id,
                    date_from=date_from,
                    date_to=date_to,
                ).execute()
            except Exception as fallback_exc:
                raise_for_db_error(fallback_exc, "analytics.fetch_user_scans")
        rows = extract_rows(res)
        for row in rows:
            repo_rel = row.pop("repositories", None)
            if isinstance(repo_rel, dict):
                row["repository_name"] = repo_rel.get("full_name")
            row.setdefault("tokens_saved", 0)
            row.setdefault("tokens_used", 0)
            row.setdefault("provider", "gemini")
            row.setdefault("model_used", None)
            row.setdefault("pr_title", None)
        return rows

    def fetch_user_findings_for_scans(
        self,
        user_id: UUID,
        scan_ids: list[str],
    ) -> list[dict[str, Any]]:
        if not scan_ids:
            return []
        try:
            res = (
                self._db.table("security_findings")
                .select("id, scan_id, category, severity, fingerprint, dismissed, created_at")
                .eq("user_id", str(user_id))
                .in_("scan_id", scan_ids)
                .execute()
            )
        except Exception as exc:
            if not is_missing_column_error(exc, "dismissed"):
                raise_for_db_error(exc, "analytics.fetch_user_findings_for_scans")
            try:
                res = (
                    self._db.table("security_findings")
                    .select("id, scan_id, category, severity, fingerprint, created_at")
                    .eq("user_id", str(user_id))
                    .in_("scan_id", scan_ids)
                    .execute()
                )
            except Exception as fallback_exc:
                raise_for_db_error(fallback_exc, "analytics.fetch_user_findings_for_scans")
        rows = extract_rows(res)
        for row in rows:
            row.setdefault("dismissed", False)
        return rows

    def fetch_user_config_and_repos(self, user_id: UUID) -> tuple[bool, list[dict[str, Any]]]:
        uid = str(user_id)
        try:
            key_res = (
                self._db.table("user_api_keys")
                .select("id")
                .eq("user_id", uid)
                .eq("key_status", "active")
                .limit(1)
                .execute()
            )
            repo_res = (
                self._db.table("repositories")
                .select("id, full_name, monitoring_enabled")
                .eq("user_id", uid)
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "analytics.fetch_user_config_and_repos")
        return len(extract_rows(key_res)) > 0, extract_rows(repo_res)

    def fetch_active_provider(self, user_id: UUID) -> str | None:
        uid = str(user_id)
        try:
            res = (
                self._db.table("user_api_keys")
                .select("provider, is_active")
                .eq("user_id", uid)
                .eq("key_status", "active")
                .order("updated_at", desc=True)
                .execute()
            )
        except Exception as exc:
            if not is_missing_column_error(exc, "is_active"):
                return None
            try:
                res = (
                    self._db.table("user_api_keys")
                    .select("provider")
                    .eq("user_id", uid)
                    .eq("key_status", "active")
                    .order("updated_at", desc=True)
                    .execute()
                )
            except Exception:
                return None
        rows = extract_rows(res)
        if not rows:
            return None
        for row in rows:
            if row.get("is_active", True):
                return str(row["provider"])
        return str(rows[0]["provider"])
