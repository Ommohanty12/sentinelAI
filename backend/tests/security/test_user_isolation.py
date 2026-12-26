import uuid
from typing import Any

from fastapi.testclient import TestClient

from app.api.deps import get_current_user
from app.core.exceptions import ResourceNotFoundError
from app.core.security import AuthenticatedUser
from app.main import create_app


def test_cross_user_scan_and_repo_access_returns_404(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    user_a = uuid.uuid4()
    user_b = uuid.uuid4()
    user_a_scan_id = uuid.uuid4()
    user_a_repo_id = uuid.uuid4()

    class _FakeScansRepo:
        def __init__(self, _db: Any) -> None:
            pass

        def get_scan_with_findings(
            self, scan_id: uuid.UUID, uid: uuid.UUID, **_kw: Any
        ) -> dict[str, Any]:
            if scan_id == user_a_scan_id and uid == user_a:
                return {"id": str(scan_id)}
            raise ResourceNotFoundError("Scan not found")

    class _FakeGitHubRepo:
        def __init__(self, _db: Any) -> None:
            pass

        def set_monitoring(self, repo_id: uuid.UUID, uid: uuid.UUID, **_kw: Any) -> dict[str, Any]:
            if repo_id == user_a_repo_id and uid == user_a:
                return {"id": str(repo_id)}
            raise ResourceNotFoundError("Repository not found")

    monkeypatch.setattr("app.api.v1.scans.get_supabase_client", lambda: object())
    monkeypatch.setattr("app.api.v1.scans.ScansRepository", _FakeScansRepo)
    monkeypatch.setattr("app.api.v1.github.get_supabase_client", lambda: object())
    monkeypatch.setattr("app.api.v1.github.GitHubRepositoryStore", _FakeGitHubRepo)

    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id=user_b)

    with TestClient(app) as client:
        scan_res = client.get(f"/api/v1/scans/{user_a_scan_id}")
        repo_res = client.patch(
            f"/api/v1/github/repositories/{user_a_repo_id}",
            json={"monitoring_enabled": False},
        )

    assert scan_res.status_code == 404
    assert repo_res.status_code == 404
