import uuid
from typing import Any

from fastapi.testclient import TestClient

from app.api.deps import get_current_user
from app.core.security import AuthenticatedUser
from app.main import create_app
from app.services.dashboard_service import DashboardService


class _FakeAnalyticsRepo:
    def __init__(self, scans: list[dict[str, Any]], findings: list[dict[str, Any]]) -> None:
        self._scans = scans
        self._findings = findings

    def fetch_user_scans(self, _user_id: uuid.UUID, **_kwargs: Any) -> list[dict[str, Any]]:
        return self._scans

    def fetch_user_findings_for_scans(
        self,
        _user_id: uuid.UUID,
        scan_ids: list[str],
    ) -> list[dict[str, Any]]:
        allowed = set(scan_ids)
        return [f for f in self._findings if str(f["scan_id"]) in allowed]

    def fetch_user_config_and_repos(self, _user_id: uuid.UUID) -> tuple[bool, list[dict[str, Any]]]:
        return True, [
            {"id": str(uuid.uuid4()), "full_name": "alice/api", "monitoring_enabled": True}
        ]


def test_dashboard_separates_sandbox_from_pr_metrics_and_deduplicates(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    repo_id = str(uuid.uuid4())
    scan_pr_new = str(uuid.uuid4())
    scan_pr_old = str(uuid.uuid4())
    scan_sandbox = str(uuid.uuid4())
    scan_failed = str(uuid.uuid4())

    scans = [
        {
            "id": scan_pr_new,
            "repository_id": repo_id,
            "repository_name": "alice/api",
            "scan_type": "github_pr",
            "pr_number": 12,
            "head_sha": "sha2",
            "scan_status": "completed",
            "processing_duration_ms": 2000,
            "tokens_saved": 150,
            "created_at": "2026-12-22T10:00:00+00:00",
        },
        {
            "id": scan_pr_old,
            "repository_id": repo_id,
            "repository_name": "alice/api",
            "scan_type": "github_pr",
            "pr_number": 12,
            "head_sha": "sha1",
            "scan_status": "completed",
            "processing_duration_ms": 4000,
            "tokens_saved": 250,
            "created_at": "2026-12-21T10:00:00+00:00",
        },
        {
            "id": scan_sandbox,
            "repository_id": None,
            "scan_type": "sandbox",
            "language": "python",
            "pr_number": None,
            "scan_status": "completed",
            "processing_duration_ms": 1000,
            "created_at": "2026-12-22T09:00:00+00:00",
        },
        {
            "id": scan_failed,
            "repository_id": repo_id,
            "scan_type": "github_pr",
            "pr_number": 13,
            "scan_status": "failed",
            "processing_duration_ms": 99999,
            "created_at": "2026-12-22T08:00:00+00:00",
        },
    ]
    findings = [
        {
            "id": str(uuid.uuid4()),
            "scan_id": scan_pr_new,
            "category": "SQL Injection",
            "severity": "Critical",
            "fingerprint": "fp-sqli-1",
            "created_at": "2026-12-22T10:00:00+00:00",
        },
        {
            "id": str(uuid.uuid4()),
            "scan_id": scan_pr_old,
            "category": "SQL Injection",
            "severity": "Critical",
            "fingerprint": "fp-sqli-1",
            "created_at": "2026-12-21T10:00:00+00:00",
        },
        {
            "id": str(uuid.uuid4()),
            "scan_id": scan_sandbox,
            "category": "Hardcoded Credentials",
            "severity": "High",
            "fingerprint": "fp-secret-1",
            "created_at": "2026-12-22T09:00:00+00:00",
        },
    ]

    service = DashboardService(_FakeAnalyticsRepo(scans, findings))  # type: ignore[arg-type]
    monkeypatch.setattr("app.api.v1.dashboard._build_dashboard_service", lambda: service)

    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id=uuid.uuid4())

    with TestClient(app) as client:
        res = client.get("/api/v1/dashboard/overview?scan_type=github_pr")
    assert res.status_code == 200
    data = res.json()["data"]

    # PR #12 rescanned twice -> 1 unique PR, 2 PR scan runs; sandbox not counted in PR metrics
    assert data["total_prs_scanned"] == 1
    assert data["total_pr_scan_runs"] == 2
    assert data["total_sandbox_scans"] == 1
    assert data["total_vulnerabilities"] == 1
    assert data["critical_vulnerabilities"] == 1
    # Failed scan (99999ms) excluded; avg of 2000ms and 4000ms = 3000.0ms
    assert data["avg_scan_latency_ms"] == 3000.0
    assert data["total_tokens_saved"] == 400
