from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from supabase import Client

from app.core.exceptions import ResourceNotFoundError
from app.db.base import extract_rows, raise_for_db_error


class GitHubRepositoryStore:
    """User-scoped persistence for oauth_states, github_installations, and repositories."""

    def __init__(self, db: Client) -> None:
        self._db = db

    def create_oauth_state(
        self,
        *,
        user_id: UUID,
        state_hash: str,
        expires_at: datetime,
    ) -> None:
        try:
            (
                self._db.table("oauth_states")
                .insert(
                    {
                        "user_id": str(user_id),
                        "state_hash": state_hash,
                        "expires_at": expires_at.astimezone(UTC).isoformat(),
                    }
                )
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "github.create_oauth_state")

    def consume_oauth_state(self, *, user_id: UUID, state_hash: str) -> bool:
        try:
            res = self._db.rpc(
                "consume_oauth_state",
                {"p_state_hash": state_hash, "p_user_id": str(user_id)},
            ).execute()
            return bool(res.data)
        except Exception as exc:
            raise_for_db_error(exc, "github.consume_oauth_state")
            return False  # unreachable

    def upsert_installation(
        self,
        user_id: UUID,
        *,
        github_installation_id: int,
        github_account_id: int,
        account_login: str,
        account_type: str,
    ) -> dict[str, Any]:
        payload = {
            "user_id": str(user_id),
            "github_installation_id": github_installation_id,
            "github_account_id": github_account_id,
            "account_login": account_login,
            "account_type": account_type,
            "installation_status": "active",
        }
        try:
            res = (
                self._db.table("github_installations")
                .upsert(payload, on_conflict="github_installation_id")
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "github.upsert_installation")
        rows = extract_rows(res)
        return rows[0] if rows else payload

    def upsert_repositories(
        self,
        user_id: UUID,
        *,
        installation_uuid: UUID,
        repos: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        if not repos:
            return []
        records = [
            {
                "user_id": str(user_id),
                "installation_id": str(installation_uuid),
                "github_repo_id": int(repo["id"]),
                "full_name": str(repo["full_name"]),
                "default_branch": repo.get("default_branch"),
                "visibility": str(
                    repo.get("visibility") or ("private" if repo.get("private") else "public")
                ),
                "monitoring_enabled": True,
            }
            for repo in repos
        ]
        try:
            res = (
                self._db.table("repositories")
                .upsert(records, on_conflict="user_id,github_repo_id")
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "github.upsert_repositories")
        return extract_rows(res)

    def list_installations(self, user_id: UUID) -> list[dict[str, Any]]:
        try:
            res = (
                self._db.table("github_installations")
                .select("*")
                .eq("user_id", str(user_id))
                .order("created_at", desc=True)
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "github.list_installations")
        return extract_rows(res)

    def list_repositories(self, user_id: UUID) -> list[dict[str, Any]]:
        uid = str(user_id)
        try:
            repos_res = (
                self._db.table("repositories")
                .select("*")
                .eq("user_id", uid)
                .order("created_at", desc=True)
                .execute()
            )
            scans_res = (
                self._db.table("scan_results")
                .select("repository_id, pr_number, created_at, scan_status")
                .eq("user_id", uid)
                .eq("scan_type", "github_pr")
                .in_("scan_status", ["completed", "partial"])
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "github.list_repositories")

        repos = extract_rows(repos_res)
        scan_rows = extract_rows(scans_res)

        prs_by_repo: dict[str, set[int]] = {}
        latest_by_repo: dict[str, str] = {}
        for scan in scan_rows:
            rid = scan.get("repository_id")
            pr_num = scan.get("pr_number")
            created_at = scan.get("created_at")
            if isinstance(rid, str):
                if isinstance(pr_num, int):
                    prs_by_repo.setdefault(rid, set()).add(pr_num)
                if isinstance(created_at, str) and (
                    rid not in latest_by_repo or created_at > latest_by_repo[rid]
                ):
                    latest_by_repo[rid] = created_at

        for repo in repos:
            rid = str(repo["id"])
            repo["total_prs_scanned"] = len(prs_by_repo.get(rid, set()))
            repo["last_scanned_at"] = latest_by_repo.get(rid)
        return repos

    def get_repository(self, repository_id: UUID, user_id: UUID) -> dict[str, Any]:
        try:
            res = (
                self._db.table("repositories")
                .select("*")
                .eq("id", str(repository_id))
                .eq("user_id", str(user_id))
                .limit(1)
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "github.get_repository")
        rows = extract_rows(res)
        if not rows:
            raise ResourceNotFoundError("Repository not found")
        return rows[0]

    def set_monitoring(
        self,
        repository_id: UUID,
        user_id: UUID,
        *,
        monitoring_enabled: bool,
    ) -> dict[str, Any]:
        try:
            res = (
                self._db.table("repositories")
                .update({"monitoring_enabled": monitoring_enabled})
                .eq("id", str(repository_id))
                .eq("user_id", str(user_id))
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "github.set_monitoring")
        rows = extract_rows(res)
        if not rows:
            raise ResourceNotFoundError("Repository not found")
        return rows[0]

    def delete_repository(self, repository_id: UUID, user_id: UUID) -> dict[str, Any]:
        existing = self.get_repository(repository_id, user_id)
        try:
            (
                self._db.table("repositories")
                .delete()
                .eq("id", str(repository_id))
                .eq("user_id", str(user_id))
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "github.delete_repository")
        return existing

    def get_repository_full_name_for_worker(
        self,
        repository_id: UUID,
        user_id: UUID,
    ) -> str:
        repo = self.get_repository(repository_id, user_id)
        return str(repo["full_name"])

    def update_installation_status_by_github_id(
        self,
        github_installation_id: int,
        *,
        status: str,
    ) -> None:
        try:
            (
                self._db.table("github_installations")
                .update({"installation_status": status})
                .eq("github_installation_id", github_installation_id)
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "github.update_installation_status")

    def remove_repositories_by_github_ids(
        self,
        github_installation_id: int,
        github_repo_ids: list[int],
    ) -> None:
        if not github_repo_ids:
            return
        try:
            inst_res = (
                self._db.table("github_installations")
                .select("id, user_id")
                .eq("github_installation_id", github_installation_id)
                .limit(1)
                .execute()
            )
            inst_rows = extract_rows(inst_res)
            if not inst_rows:
                return
            inst_uuid = str(inst_rows[0]["id"])
            user_uuid = str(inst_rows[0]["user_id"])
            (
                self._db.table("repositories")
                .delete()
                .eq("installation_id", inst_uuid)
                .eq("user_id", user_uuid)
                .in_("github_repo_id", github_repo_ids)
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "github.remove_repositories_by_github_ids")
