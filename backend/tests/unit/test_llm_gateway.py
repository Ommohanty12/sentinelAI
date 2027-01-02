import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.api.deps import get_current_user
from app.core.config import Settings
from app.core.crypto import KeyringCryptoService
from app.core.security import AuthenticatedUser
from app.main import create_app
from app.services.ai_key_service import AIKeyService
from app.services.audit_service import AuditService
from app.services.llm_gateway import (
    PROVIDER_SPECS,
    UnifiedLLMGateway,
    detect_provider_from_key,
    normalize_provider,
)


def test_prefix_auto_detection_for_all_companies() -> None:
    assert detect_provider_from_key("AIzaSyFakeKey1234567890") == "gemini"
    assert detect_provider_from_key("sk-ant-api03-abcdef123456") == "anthropic"
    assert detect_provider_from_key("gsk_abcdef1234567890") == "groq"
    assert detect_provider_from_key("sk-or-v1-abcdef123456") == "openrouter"
    assert detect_provider_from_key("sk-proj-abcdef123456") == "openai"
    assert normalize_provider("claude") == "anthropic"
    assert normalize_provider("Google Gemini") == "gemini"


async def test_gateway_verifies_and_falls_back_to_backup_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called_models: list[str] = []

    def _fake_litellm_completion(**kwargs: Any) -> Any:
        model = str(kwargs["model"])
        called_models.append(model)
        assert kwargs["max_tokens"] == 1
        if model == PROVIDER_SPECS["groq"].primary_model:
            raise RuntimeError("RateLimitError: 429 model overloaded")
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="OK"))],
            usage=SimpleNamespace(total_tokens=2),
        )

    monkeypatch.setattr("app.services.llm_gateway.litellm.completion", _fake_litellm_completion)
    gateway = UnifiedLLMGateway()
    res = await gateway.verify_provider_key(
        provider="groq",
        plaintext_key="gsk_test1234567890",
    )
    assert res.valid is True
    assert res.provider == "groq"
    assert res.model == PROVIDER_SPECS["groq"].fallback_models[0]
    assert res.latency_ms >= 1
    assert called_models == [
        PROVIDER_SPECS["groq"].primary_model,
        PROVIDER_SPECS["groq"].fallback_models[0],
    ]


def test_byok_encryption_key_supports_fernet_secret() -> None:
    fernet_key = Fernet.generate_key().decode("ascii")
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_SERVICE_ROLE_KEY="service-key",
        BYOK_ENCRYPTION_KEY=fernet_key,  # type: ignore[arg-type]
    )
    crypto = KeyringCryptoService.from_settings(settings)
    uid = uuid.uuid4()
    env, _ = crypto.encrypt_api_key("sk-ant-secret123456", user_id=uid, provider="anthropic")
    assert crypto.decrypt_api_key(env, user_id=uid, provider="anthropic") == "sk-ant-secret123456"


def test_settings_provider_endpoint_verifies_and_saves(monkeypatch: pytest.MonkeyPatch) -> None:
    app = create_app()
    user_id = uuid.uuid4()
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id=user_id)

    stored: dict[tuple[str, str], dict[str, Any]] = {}

    class _FakeKeysRepo:
        def get_by_user(self, uid: uuid.UUID, *, provider: str = "gemini") -> dict[str, Any] | None:
            return stored.get((str(uid), provider))

        def list_by_user(self, uid: uuid.UUID) -> list[dict[str, Any]]:
            return [v for (k_uid, _), v in stored.items() if k_uid == str(uid)]

        def upsert_key(
            self,
            uid: uuid.UUID,
            *,
            encrypted_api_key: str,
            encryption_key_id: str,
            key_hint: str,
            provider: str = "gemini",
            is_active: bool = True,
        ) -> dict[str, Any]:
            row = {
                "user_id": str(uid),
                "provider": provider,
                "encrypted_api_key": encrypted_api_key,
                "encryption_key_id": encryption_key_id,
                "key_hint": key_hint,
                "key_status": "active",
                "is_active": is_active,
                "last_verified_at": datetime.now(UTC),
            }
            stored[(str(uid), provider)] = row
            return row

        def delete_key(self, uid: uuid.UUID, *, provider: str | None = None) -> bool:
            if provider is None:
                return False
            return stored.pop((str(uid), provider), None) is not None

    class _FakeAuditRepo:
        def append(self, **_kwargs: Any) -> None:
            pass

    class _FakeGateway(UnifiedLLMGateway):
        async def verify_provider_key(
            self,
            *,
            provider: Any,
            plaintext_key: str,
        ) -> Any:
            from app.services.llm_gateway import ProviderVerifyResult

            return ProviderVerifyResult(
                valid=True,
                provider=provider,
                model="anthropic/claude-sonnet-4-5",
                latency_ms=42,
            )

    crypto = KeyringCryptoService({"k1": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="}, "k1")
    service = AIKeyService(
        repo=_FakeKeysRepo(),  # type: ignore[arg-type]
        crypto=crypto,
        audit=AuditService(_FakeAuditRepo()),  # type: ignore[arg-type]
        gateway=_FakeGateway(),
    )

    monkeypatch.setattr("app.api.v1.settings_provider._build_ai_key_service", lambda: service)

    async def _noop_rl(**_kwargs: Any) -> None:
        return None

    monkeypatch.setattr("app.api.v1.settings_provider.enforce_shared_rate_limit", _noop_rl)

    raw_claude = "sk-ant-api03-supersecretkey12345"
    with TestClient(app) as client:
        res = client.post(
            "/api/settings/provider",
            json={"api_key": raw_claude},
        )
        assert res.status_code == 200
        body = res.json()["data"]
        assert body["configured"] is True
        assert body["provider"] == "anthropic"
        assert body["latency_ms"] == 42
        assert raw_claude not in res.text
