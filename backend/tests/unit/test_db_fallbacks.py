import uuid
from types import SimpleNamespace
from typing import Any

import pytest
from postgrest.exceptions import APIError as PostgrestAPIError

from app.core.exceptions import SentinelError
from app.db.analytics_repo import AnalyticsRepository
from app.db.profiles_repo import ProfilesRepository
from app.db.scans_repo import ScansRepository


def _missing_col_exc(column: str) -> PostgrestAPIError:
    return PostgrestAPIError(
        {
            "code": "42703",
            "message": f"column {column} does not exist",
            "details": None,
            "hint": None,
        }
    )


def test_profiles_repo_falls_back_when_review_mode_column_missing() -> None:
    uid = uuid.uuid4()

    class _Query:
        def __init__(self, table_name: str) -> None:
            self._table = table_name
            self._cols = ""
            self._is_update = False

        def select(self, cols: str) -> "_Query":
            self._cols = cols
            return self

        def update(self, _payload: dict[str, Any]) -> "_Query":
            self._is_update = True
            return self

        def eq(self, *_args: Any) -> "_Query":
            return self

        def limit(self, _n: int) -> "_Query":
            return self

        def execute(self) -> Any:
            if self._is_update:
                raise _missing_col_exc("profiles.review_mode")
            if "review_mode" in self._cols:
                raise _missing_col_exc("profiles.review_mode")
            return SimpleNamespace(
                data=[
                    {
                        "id": str(uid),
                        "full_name": "Alice",
                        "avatar_url": None,
                        "role": "user",
                        "onboarding_completed": False,
                        "created_at": "2026-12-29T00:00:00+00:00",
                    }
                ]
            )

    class _FakeDB:
        def table(self, name: str) -> _Query:
            return _Query(name)

    repo = ProfilesRepository(_FakeDB())  # type: ignore[arg-type]
    profile = repo.get_by_id(uid)
    assert profile["review_mode"] == "balanced"

    with pytest.raises(SentinelError) as exc_info:
        repo.update_profile(uid, review_mode="strict_security")
    assert exc_info.value.status_code == 503
    assert exc_info.value.error_code == "MIGRATION_REQUIRED"


def test_analytics_and_scans_repos_fall_back_when_tokens_saved_missing() -> None:
    uid = uuid.uuid4()
    scan_id = uuid.uuid4()

    class _Query:
        def __init__(self) -> None:
            self._cols = ""
            self._updates: dict[str, Any] | None = None

        def select(self, cols: str) -> "_Query":
            self._cols = cols
            return self

        def update(self, payload: dict[str, Any]) -> "_Query":
            self._updates = payload
            return self

        def eq(self, *_args: Any) -> "_Query":
            return self

        def order(self, *_args: Any, **_kwargs: Any) -> "_Query":
            return self

        def limit(self, _n: int) -> "_Query":
            return self

        def execute(self) -> Any:
            if self._updates is not None:
                if "tokens_saved" in self._updates:
                    raise _missing_col_exc("scan_results.tokens_saved")
                return SimpleNamespace(data=[{"id": str(scan_id), **self._updates}])
            if "tokens_saved" in self._cols:
                raise _missing_col_exc("scan_results.tokens_saved")
            return SimpleNamespace(
                data=[
                    {
                        "id": str(scan_id),
                        "repository_id": None,
                        "scan_type": "github_pr",
                        "language": None,
                        "pr_number": 4,
                        "head_sha": "abc",
                        "scan_status": "completed",
                        "total_findings": 0,
                        "highest_severity": None,
                        "processing_duration_ms": 500,
                        "review_url": None,
                        "created_at": "2026-12-29T00:00:00+00:00",
                        "repositories": {"full_name": "alice/demo"},
                    }
                ]
            )

    class _FakeDB:
        def table(self, _name: str) -> _Query:
            return _Query()

    db = _FakeDB()
    analytics_repo = AnalyticsRepository(db)  # type: ignore[arg-type]
    scans = analytics_repo.fetch_user_scans(uid)
    assert len(scans) == 1
    assert scans[0]["tokens_saved"] == 0
    assert scans[0]["repository_name"] == "alice/demo"

    scans_repo = ScansRepository(db)  # type: ignore[arg-type]
    updated = scans_repo.complete_scan(
        scan_id,
        uid,
        scan_status="completed",
        summary="Clean PR.",
        findings_with_fp=[],
        processing_duration_ms=500,
        tokens_saved=120,
    )
    assert updated["scan_status"] == "completed"
