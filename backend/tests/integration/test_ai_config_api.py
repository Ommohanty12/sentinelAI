import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_current_user
from app.core.crypto import KeyringCryptoService
from app.core.security import AuthenticatedUser
from app.main import create_app
from app.services.ai_key_service import AIKeyService
from app.services.audit_service import AuditService


class InMemoryApiKeysRepo:
    def __init__(self) -> None:
        self.rows: dict[tuple[str, str], dict[str, Any]] = {}

    def get_by_user(self, user_id: uuid.UUID, *, provider: str = "gemini") -> dict[str, Any] | None:
        return self.rows.get((str(user_id), provider))

    def upsert_key(
        self,
        user_id: uuid.UUID,
        *,
        encrypted_api_key: str,
        encryption_key_id: str,
        key_hint: str,
        provider: str = "gemini",
    ) -> dict[str, Any]:
        row = {
            "id": str(uuid.uuid4()),
            "user_id": str(user_id),
            "provider": provider,
            "encrypted_api_key": encrypted_api_key,
            "encryption_key_id": encryption_key_id,
            "key_hint": key_hint,
            "key_status": "active",
            "last_verified_at": datetime.now(UTC).isoformat(),
        }
        self.rows[(str(user_id), provider)] = row
        return row

    def delete_key(self, user_id: uuid.UUID, *, provider: str = "gemini") -> bool:
        return self.rows.pop((str(user_id), provider), None) is not None


class InMemoryAuditRepo:
    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    def append(
        self,
        *,
        user_id: uuid.UUID | None,
        event_type: str,
        description: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self.events.append(
            {
                "user_id": str(user_id) if user_id else None,
                "event_type": event_type,
                "description": description,
                "metadata": metadata or {},
            }
        )


def test_ai_key_configure_status_and_delete_flow(monkeypatch: pytest.MonkeyPatch) -> None:
    app = create_app()
    user_id = uuid.uuid4()
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id=user_id)

    keys_repo = InMemoryApiKeysRepo()
    audit_repo = InMemoryAuditRepo()
    crypto = KeyringCryptoService({"k1": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="}, "k1")
    service = AIKeyService(
        repo=keys_repo,  # type: ignore[arg-type]
        crypto=crypto,
        audit=AuditService(audit_repo),  # type: ignore[arg-type]
    )

    monkeypatch.setattr(service, "_call_gemini_minimal_check", lambda _key: None)
    monkeypatch.setattr("app.api.v1.ai_config._build_ai_key_service", lambda: service)

    async def _noop_rate_limit(**_kwargs: Any) -> None:
        return None

    monkeypatch.setattr("app.api.v1.ai_config.enforce_shared_rate_limit", _noop_rate_limit)

    raw_secret = "AIzaSyDTestSecretKey999999999999999999"

    with TestClient(app) as client:
        status_before = client.get("/api/v1/ai/status")
        assert status_before.status_code == 200
        assert status_before.json()["data"]["configured"] is False

        verify_res = client.post("/api/v1/ai/verify-key", json={"api_key": raw_secret})
        assert verify_res.status_code == 200
        assert verify_res.json()["data"]["valid"] is True

        cfg_res = client.post("/api/v1/ai/configure", json={"api_key": raw_secret})
        assert cfg_res.status_code == 200
        assert raw_secret not in cfg_res.text
        assert cfg_res.json()["data"]["key_hint"] == "AIza••••9999"

        status_after = client.get("/api/v1/ai/status")
        assert status_after.status_code == 200
        assert status_after.json()["data"]["configured"] is True
        assert raw_secret not in status_after.text

        del_res = client.delete("/api/v1/ai/configure")
        assert del_res.status_code == 200
        assert del_res.json()["data"]["configured"] is False

    stored_audit_dump = str(audit_repo.events)
    assert raw_secret not in stored_audit_dump
    assert any(e["event_type"] == "gemini_key_configured" for e in audit_repo.events)
    assert any(e["event_type"] == "gemini_key_deleted" for e in audit_repo.events)
