import uuid
from typing import Any

from fastapi.testclient import TestClient

from app.api.deps import get_current_user
from app.core.security import AuthenticatedUser
from app.main import create_app


def test_admin_endpoints_enforce_db_role_and_reject_regular_users(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    user_id = uuid.uuid4()
    admin_id = uuid.uuid4()

    class _FakeProfilesRepo:
        def __init__(self, _db: Any) -> None:
            pass

        def get_by_id(self, uid: uuid.UUID) -> dict[str, Any]:
            return {"id": str(uid), "role": "admin" if uid == admin_id else "user"}

    class _FakeAdminService:
        def get_metrics(self) -> dict[str, Any]:
            return {
                "total_users": 10,
                "active_users_30d": 5,
                "total_completed_scans": 20,
                "total_pr_scans": 12,
                "total_sandbox_scans": 8,
                "total_findings": 7,
                "failed_scans": 1,
                "avg_latency_ms": 1450.0,
            }

    monkeypatch.setattr("app.api.deps.get_supabase_client", lambda: object())
    monkeypatch.setattr("app.api.deps.ProfilesRepository", _FakeProfilesRepo)
    monkeypatch.setattr("app.api.v1.admin._build_admin_service", lambda: _FakeAdminService())

    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id=user_id)
    with TestClient(app) as client:
        denied = client.get("/api/v1/admin/metrics")
        assert denied.status_code == 403

    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id=admin_id)
    with TestClient(app) as client:
        allowed = client.get("/api/v1/admin/metrics")
        assert allowed.status_code == 200
        assert allowed.json()["data"]["total_users"] == 10
