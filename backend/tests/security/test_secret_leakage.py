import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_current_user
from app.core.crypto import KeyringCryptoService
from app.core.security import AuthenticatedUser
from app.main import create_app
from app.services.ai_key_service import AIKeyService
from app.services.audit_service import AuditService


class _RaisingGeminiProvider:
    pass


def test_failed_verification_never_leaks_key_in_response_or_audit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = create_app()
    user_id = uuid.uuid4()
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id=user_id)

    recorded_audits: list[dict[str, Any]] = []

    class _AuditRepo:
        def append(
            self,
            *,
            user_id: uuid.UUID | None,
            event_type: str,
            description: str,
            metadata: dict[str, Any] | None = None,
        ) -> None:
            recorded_audits.append(
                {"event_type": event_type, "description": description, "metadata": metadata}
            )

    class _KeysRepo:
        pass

    crypto = KeyringCryptoService({"k1": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="}, "k1")
    service = AIKeyService(
        repo=_KeysRepo(),  # type: ignore[arg-type]
        crypto=crypto,
        audit=AuditService(_AuditRepo()),  # type: ignore[arg-type]
    )

    secret = "AIzaSyVerySensitiveLeakCandidate12345678"

    def _boom(key: str) -> None:
        raise RuntimeError(f"Upstream rejected credential {key}")

    monkeypatch.setattr(service, "_call_gemini_minimal_check", _boom)
    monkeypatch.setattr("app.api.v1.ai_config._build_ai_key_service", lambda: service)

    async def _noop_rl(**_kwargs: Any) -> None:
        return None

    monkeypatch.setattr("app.api.v1.ai_config.enforce_shared_rate_limit", _noop_rl)

    with TestClient(app) as client:
        res = client.post("/api/v1/ai/verify-key", json={"api_key": secret})

    assert res.status_code == 502
    assert secret not in res.text
    assert secret not in str(recorded_audits)
