import logging
from io import StringIO

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.core.exceptions import AIProviderError
from app.core.logging import JsonLogFormatter, SecretRedactionFilter, redact_secrets


def test_health_endpoint_returns_standard_envelope(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert "X-Request-ID" in response.headers
    body = response.json()
    assert body["success"] is True
    assert body["data"]["status"] == "ok"
    assert body["data"]["environment"] == "development"


def test_settings_fail_fast_on_missing_required_vars(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("GEMINI_ENCRYPTION_KEYS", raising=False)
    monkeypatch.delenv("ENCRYPTION_SECRET", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)  # type: ignore[call-arg]


def test_settings_reject_insecure_jwt_algorithm() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,  # type: ignore[call-arg]
            SUPABASE_URL="https://example.supabase.co",
            SUPABASE_SERVICE_ROLE_KEY="service-key",
            GEMINI_ENCRYPTION_KEYS={"k1": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="},
            GEMINI_ACTIVE_KEY_ID="k1",
            ALLOWED_JWT_ALGORITHMS=["none"],
        )


def test_settings_reject_invalid_encryption_key_length() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,  # type: ignore[call-arg]
            SUPABASE_URL="https://example.supabase.co",
            SUPABASE_SERVICE_ROLE_KEY="service-key",
            GEMINI_ENCRYPTION_KEYS={"k1": "c2hvcnQ="},
            GEMINI_ACTIVE_KEY_ID="k1",
        )


def test_settings_accept_valid_encryption_secret_and_reject_invalid_hex() -> None:
    valid = Settings(
        _env_file=None,  # type: ignore[call-arg]
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_SERVICE_ROLE_KEY="service-key",
        ENCRYPTION_SECRET="0123456789abcdef" * 4,  # type: ignore[arg-type]
    )
    assert "k1" in valid.resolved_encryption_keys

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,  # type: ignore[call-arg]
            SUPABASE_URL="https://example.supabase.co",
            SUPABASE_SERVICE_ROLE_KEY="service-key",
            ENCRYPTION_SECRET="not-valid-hex",  # type: ignore[arg-type]
        )


def test_secret_redaction_scrubs_credentials_in_logs() -> None:
    gemini_key = "AIzaSyD1234567890abcdefghijklmnopqrstuv"
    github_token = "ghp_1234567890abcdef1234567890abcdef1234"
    jwt_header = "Bearer eyJhbGciOiJFUzI1NiJ9.eyJzdWIiOiIxMjMifQ.signaturepart"

    stream = StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonLogFormatter())
    handler.addFilter(SecretRedactionFilter())

    test_logger = logging.getLogger("sentinelai.test.redaction")
    test_logger.handlers = [handler]
    test_logger.propagate = False
    test_logger.setLevel(logging.INFO)

    test_logger.info("Leaky log %s %s %s", gemini_key, github_token, jwt_header)
    output = stream.getvalue()

    assert gemini_key not in output
    assert github_token not in output
    assert "eyJhbGciOiJFUzI1NiJ9" not in output
    assert "AIza****[REDACTED]" in output
    assert "gh*_****[REDACTED]" in output
    assert "Bearer [REDACTED_JWT]" in output


def test_exception_redacts_secrets_from_message() -> None:
    err = AIProviderError("Provider rejected AIzaSyD1234567890abcdefghijklmnopqrstuv")
    assert "AIzaSyD1234567890" not in err.message
    assert "AIza****[REDACTED]" in err.message
    assert redact_secrets("sk_live_1234567890abcdef") == "sk_****[REDACTED]"
