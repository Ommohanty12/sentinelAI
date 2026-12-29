import logging
from typing import Any
from uuid import UUID

from supabase import Client

from app.core.exceptions import ResourceNotFoundError
from app.db.base import extract_rows, raise_for_db_error

logger = logging.getLogger(__name__)


class ProfilesRepository:
    """User-scoped persistence for public.profiles and account lifecycle."""

    def __init__(self, db: Client) -> None:
        self._db = db

    def get_by_id(self, user_id: UUID) -> dict[str, Any]:
        try:
            res = (
                self._db.table("profiles")
                .select(
                    "id, full_name, avatar_url, role, onboarding_completed, review_mode, created_at"
                )
                .eq("id", str(user_id))
                .limit(1)
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "profiles.get_by_id")
        rows = extract_rows(res)
        if not rows:
            raise ResourceNotFoundError("User profile not found")
        return rows[0]

    def update_profile(
        self,
        user_id: UUID,
        *,
        full_name: str | None = None,
        avatar_url: str | None = None,
        onboarding_completed: bool | None = None,
        review_mode: str | None = None,
    ) -> dict[str, Any]:
        updates: dict[str, Any] = {}
        if full_name is not None:
            updates["full_name"] = full_name
        if avatar_url is not None:
            updates["avatar_url"] = avatar_url
        if onboarding_completed is not None:
            updates["onboarding_completed"] = onboarding_completed
        if review_mode is not None:
            updates["review_mode"] = review_mode

        if not updates:
            return self.get_by_id(user_id)

        try:
            res = self._db.table("profiles").update(updates).eq("id", str(user_id)).execute()
        except Exception as exc:
            raise_for_db_error(exc, "profiles.update_profile")
        rows = extract_rows(res)
        if not rows:
            raise ResourceNotFoundError("User profile not found")
        return rows[0]

    def export_user_data(self, user_id: UUID) -> dict[str, Any]:
        """Export user-owned data excluding encrypted credentials."""
        uid = str(user_id)
        try:
            profile = self.get_by_id(user_id)
            key_res = (
                self._db.table("user_api_keys")
                .select("provider, key_hint, key_status, last_verified_at, created_at")
                .eq("user_id", uid)
                .execute()
            )
            installs_res = (
                self._db.table("github_installations")
                .select(
                    "id, github_installation_id, account_login, "
                    "account_type, installation_status, created_at"
                )
                .eq("user_id", uid)
                .execute()
            )
            repos_res = (
                self._db.table("repositories")
                .select(
                    "id, github_repo_id, full_name, default_branch, "
                    "visibility, monitoring_enabled, created_at"
                )
                .eq("user_id", uid)
                .execute()
            )
            scans_res = (
                self._db.table("scan_results")
                .select(
                    "id, repository_id, scan_type, language, pr_number, head_sha, "
                    "scan_status, summary, total_findings, highest_severity, "
                    "processing_duration_ms, review_posted, review_url, created_at, completed_at"
                )
                .eq("user_id", uid)
                .order("created_at", desc=True)
                .limit(500)
                .execute()
            )
            audit_res = (
                self._db.table("audit_logs")
                .select("id, event_type, description, metadata, created_at")
                .eq("user_id", uid)
                .order("created_at", desc=True)
                .limit(500)
                .execute()
            )
        except ResourceNotFoundError:
            raise
        except Exception as exc:
            raise_for_db_error(exc, "profiles.export_user_data")
            raise  # unreachable, satisfies mypy

        return {
            "profile": profile,
            "ai_keys": extract_rows(key_res),
            "github_installations": extract_rows(installs_res),
            "repositories": extract_rows(repos_res),
            "scans": extract_rows(scans_res),
            "audit_logs": extract_rows(audit_res),
        }

    def delete_user_account(self, user_id: UUID) -> None:
        """Delete user credentials, account auth record, and cascade owned resources."""
        uid = str(user_id)
        try:
            self._db.table("user_api_keys").delete().eq("user_id", uid).execute()
            self._db.auth.admin.delete_user(uid)
        except Exception as exc:
            raise_for_db_error(exc, "profiles.delete_user_account")
