import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_current_user
from app.core.exceptions import RateLimitError
from app.core.security import AuthenticatedUser
from app.main import create_app


def test_oversized_github_connect_payload_returns_413() -> None:
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id=uuid.uuid4())
    oversized_body = '{"code":"' + ("a" * 1_200_000) + '"}'

    with TestClient(app) as client:
        res = client.post(
            "/api/v1/github/connect",
            content=oversized_body,
            headers={
                "Content-Type": "application/json",
                "Content-Length": str(len(oversized_body)),
            },
        )
    assert res.status_code == 413
    assert res.json()["error_code"] == "PAYLOAD_TOO_LARGE"


def test_rate_limit_exceeded_returns_429(monkeypatch: pytest.MonkeyPatch) -> None:
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id=uuid.uuid4())

    async def _reject_rl(**_kwargs: Any) -> None:
        raise RateLimitError()

    monkeypatch.setattr("app.api.v1.github.enforce_shared_rate_limit", _reject_rl)

    with TestClient(app) as client:
        res = client.post(
            "/api/v1/github/connect",
            json={
                "installation_id": 1,
                "setup_action": "install",
                "code": "abc",
                "state": "state-token-12345",
            },
        )
    assert res.status_code == 429
    assert res.json()["error_code"] == "RATE_LIMITED"
