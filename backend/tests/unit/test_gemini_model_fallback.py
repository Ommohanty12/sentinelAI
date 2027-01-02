import uuid
from types import SimpleNamespace
from typing import Any

import pytest
from google.genai import errors as genai_errors

from app.core.config import Settings
from app.core.crypto import KeyringCryptoService
from app.core.exceptions import AIProviderError
from app.schemas.scan import SecurityScanResponse
from app.services.ai_analyzer import SecurityAnalysisService
from app.services.ai_key_service import AIKeyService
from app.services.ai_models import (
    _working_model_cache,
    build_gemini_model_candidates,
    discover_supported_gemini_models,
)
from app.services.audit_service import AuditService


@pytest.fixture(autouse=True)
def _clear_gemini_model_cache() -> None:
    _working_model_cache.clear()


def _settings(model: str = "gemini-1.5-flash") -> Settings:
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_SERVICE_ROLE_KEY="service-key",
        GEMINI_ENCRYPTION_KEYS={"k1": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="},
        GEMINI_ACTIVE_KEY_ID="k1",
        GEMINI_MODEL=model,
    )


def test_build_gemini_model_candidates_deduplicates_preserving_primary() -> None:
    assert build_gemini_model_candidates("gemini-2.5-flash") == [
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
        "gemini-2.0-flash",
    ]
    assert build_gemini_model_candidates("gemini-1.5-flash") == [
        "gemini-1.5-flash",
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
        "gemini-2.0-flash",
    ]


async def test_verify_key_falls_back_on_404_model_unavailable(monkeypatch: Any) -> None:
    called_models: list[str] = []

    class _FakeModels:
        def generate_content(self, *, model: str, **_kwargs: Any) -> Any:
            called_models.append(model)
            if model == "gemini-1.5-flash":
                raise genai_errors.APIError(404, {"error": {"message": "Not found"}})
            return SimpleNamespace(text="OK")

    class _FakeClient:
        def __init__(self, **_kwargs: Any) -> None:
            self.models = _FakeModels()

    class _FakeAuditRepo:
        def append(self, **_kwargs: Any) -> None:
            pass

    class _FakeKeysRepo:
        pass

    monkeypatch.setattr("app.services.ai_key_service.genai.Client", _FakeClient)
    service = AIKeyService(
        repo=_FakeKeysRepo(),  # type: ignore[arg-type]
        crypto=KeyringCryptoService({"k1": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="}, "k1"),
        audit=AuditService(_FakeAuditRepo()),  # type: ignore[arg-type]
        settings=_settings("gemini-1.5-flash"),
    )

    res = await service.verify_key(user_id=uuid.uuid4(), plaintext_key="AIzaSyFakeTestKey1234567")
    assert res.valid is True
    assert res.model == "gemini-2.5-flash"
    assert called_models == ["gemini-1.5-flash", "gemini-2.5-flash"]


async def test_analyzer_falls_back_on_404_model_unavailable(monkeypatch: Any) -> None:
    called_models: list[str] = []
    analyzer = SecurityAnalysisService(settings=_settings("gemini-1.5-flash"))

    def _fake_invoke(**kwargs: Any) -> str:
        model = str(kwargs.get("model_name") or analyzer._settings.GEMINI_MODEL)
        called_models.append(model)
        if model == "gemini-1.5-flash":
            raise genai_errors.APIError(404, {"error": {"message": "Model unavailable"}})
        return SecurityScanResponse(
            summary="No issues found.",
            findings=[],
            total_findings=0,
        ).model_dump_json()

    monkeypatch.setattr(analyzer, "_invoke_gemini_sync", _fake_invoke)
    res, _ = await analyzer.analyze_github_pr(
        plaintext_api_key="AIzaSyFakeTestKey1234567",
        repo_full_name="alice/demo",
        pr_number=1,
        annotated_diff="[L1] +x = 1",
        raw_diff_text="+x = 1",
        valid_lines_by_file={"app.py": {1}},
        diff_text_by_file={"app.py": "+x = 1"},
        is_partial=False,
    )
    assert res.total_findings == 0
    assert called_models == ["gemini-1.5-flash", "gemini-2.5-flash"]


async def test_verify_key_discovers_models_when_all_static_candidates_404(
    monkeypatch: Any,
) -> None:
    called_models: list[str] = []

    class _FakeModels:
        def list(self) -> list[Any]:
            return [
                SimpleNamespace(
                    name="models/text-embedding-004",
                    supported_actions=["embedContent"],
                ),
                SimpleNamespace(
                    name="models/gemini-2.5-pro",
                    supported_actions=["generateContent"],
                ),
                SimpleNamespace(
                    name="models/gemini-3-flash-preview",
                    supported_actions=["generateContent"],
                ),
            ]

        def generate_content(self, *, model: str, **_kwargs: Any) -> Any:
            called_models.append(model)
            if model != "gemini-3-flash-preview":
                raise genai_errors.APIError(404, {"error": {"message": "Not found"}})
            return SimpleNamespace(text="OK")

    class _FakeClient:
        def __init__(self, **_kwargs: Any) -> None:
            self.models = _FakeModels()

    class _FakeAuditRepo:
        def append(self, **_kwargs: Any) -> None:
            pass

    class _FakeKeysRepo:
        pass

    monkeypatch.setattr("app.services.ai_key_service.genai.Client", _FakeClient)
    service = AIKeyService(
        repo=_FakeKeysRepo(),  # type: ignore[arg-type]
        crypto=KeyringCryptoService({"k1": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="}, "k1"),
        audit=AuditService(_FakeAuditRepo()),  # type: ignore[arg-type]
        settings=_settings("gemini-2.5-flash"),
    )

    res = await service.verify_key(user_id=uuid.uuid4(), plaintext_key="AIzaSyFakeTestKey1234567")
    assert res.valid is True
    assert res.model == "gemini-3-flash-preview"
    assert called_models[-1] == "gemini-3-flash-preview"


def test_discover_models_skips_non_text_models_and_ranks_reliably() -> None:
    class _FakeModels:
        def list(self) -> list[Any]:
            return [
                SimpleNamespace(
                    name="models/gemini-2.0-flash-exp-image-generation",
                    supported_actions=["generateContent"],
                ),
                SimpleNamespace(
                    name="models/gemini-2.5-flash-image",
                    supported_actions=["generateContent"],
                ),
                SimpleNamespace(
                    name="models/gemini-2.5-flash-native-audio-dialog",
                    supported_actions=["generateContent"],
                ),
                SimpleNamespace(
                    name="models/gemini-2.5-flash-preview-tts",
                    supported_actions=["generateContent"],
                ),
                SimpleNamespace(
                    name="models/gemini-robotics-er-1.5-preview",
                    supported_actions=["generateContent"],
                ),
                SimpleNamespace(
                    name="models/gemini-2.5-pro",
                    supported_actions=["generateContent"],
                ),
                SimpleNamespace(
                    name="models/gemini-1.5-flash",
                    supported_actions=["generateContent"],
                ),
                SimpleNamespace(
                    name="models/gemini-3-flash-preview",
                    supported_actions=["generateContent"],
                ),
            ]

    discovered = discover_supported_gemini_models(SimpleNamespace(models=_FakeModels()))
    assert discovered == [
        "gemini-3-flash-preview",
        "gemini-2.5-pro",
        "gemini-1.5-flash",
    ]


async def test_verify_key_falls_back_on_429_and_model_specific_400(
    monkeypatch: Any,
) -> None:
    called_models: list[str] = []

    class _FakeModels:
        def list(self) -> list[Any]:
            return [
                SimpleNamespace(
                    name="models/gemini-2.5-flash",
                    supported_actions=["generateContent"],
                ),
                SimpleNamespace(
                    name="models/gemini-2.0-flash",
                    supported_actions=["generateContent"],
                ),
                SimpleNamespace(
                    name="models/gemini-2.5-flash-lite",
                    supported_actions=["generateContent"],
                ),
            ]

        def generate_content(self, *, model: str, **_kwargs: Any) -> Any:
            called_models.append(model)
            if model == "gemini-2.5-flash":
                raise genai_errors.APIError(
                    429,
                    {
                        "error": {
                            "message": "Quota exceeded for metric",
                            "status": "RESOURCE_EXHAUSTED",
                        }
                    },
                )
            if model == "gemini-2.5-flash-lite":
                raise genai_errors.APIError(
                    400,
                    {"error": {"message": "JSON mode is not enabled for this model"}},
                )
            return SimpleNamespace(text="OK")

    class _FakeClient:
        def __init__(self, **_kwargs: Any) -> None:
            self.models = _FakeModels()

    class _FakeAuditRepo:
        def append(self, **_kwargs: Any) -> None:
            pass

    class _FakeKeysRepo:
        pass

    monkeypatch.setattr("app.services.ai_key_service.genai.Client", _FakeClient)
    service = AIKeyService(
        repo=_FakeKeysRepo(),  # type: ignore[arg-type]
        crypto=KeyringCryptoService({"k1": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="}, "k1"),
        audit=AuditService(_FakeAuditRepo()),  # type: ignore[arg-type]
        settings=_settings("auto"),
    )

    res = await service.verify_key(
        user_id=uuid.uuid4(),
        plaintext_key='  "AIzaSyUserKeyWithSpacesAndQuotes123"  ',
    )
    assert res.valid is True
    assert res.model == "gemini-2.0-flash"
    assert called_models == ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"]


async def test_verify_key_rejects_invalid_api_key_immediately(monkeypatch: Any) -> None:
    generate_called = False

    class _FakeModels:
        def list(self) -> list[Any]:
            raise genai_errors.APIError(
                400,
                {
                    "error": {
                        "message": "API key not valid. Please pass a valid API key.",
                        "status": "INVALID_ARGUMENT",
                    }
                },
            )

        def generate_content(self, **_kwargs: Any) -> Any:
            nonlocal generate_called
            generate_called = True
            return SimpleNamespace(text="OK")

    class _FakeClient:
        def __init__(self, **_kwargs: Any) -> None:
            self.models = _FakeModels()

    class _FakeAuditRepo:
        def append(self, **_kwargs: Any) -> None:
            pass

    class _FakeKeysRepo:
        pass

    monkeypatch.setattr("app.services.ai_key_service.genai.Client", _FakeClient)
    service = AIKeyService(
        repo=_FakeKeysRepo(),  # type: ignore[arg-type]
        crypto=KeyringCryptoService({"k1": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="}, "k1"),
        audit=AuditService(_FakeAuditRepo()),  # type: ignore[arg-type]
        settings=_settings("auto"),
    )

    with pytest.raises(AIProviderError) as exc_info:
        await service.verify_key(user_id=uuid.uuid4(), plaintext_key="AIzaSyBadKey1234567890")
    assert exc_info.value.error_code == "AI_KEY_INVALID"
    assert exc_info.value.status_code == 422
    assert generate_called is False


async def test_analyzer_auto_mode_falls_back_on_429_and_400_to_discovered_model(
    monkeypatch: Any,
) -> None:
    called_models: list[str] = []
    analyzer = SecurityAnalysisService(settings=_settings("auto"))

    class _FakeModels:
        def list(self) -> list[Any]:
            return [
                SimpleNamespace(
                    name="models/gemini-2.5-flash",
                    supported_actions=["generateContent"],
                ),
                SimpleNamespace(
                    name="models/gemini-3-flash-preview",
                    supported_actions=["generateContent"],
                ),
            ]

    class _FakeClient:
        def __init__(self, **_kwargs: Any) -> None:
            self.models = _FakeModels()

    def _fake_invoke(**kwargs: Any) -> str:
        model = str(kwargs.get("model_name") or "gemini-2.5-flash")
        called_models.append(model)
        if model == "gemini-2.5-flash":
            raise genai_errors.APIError(
                429,
                {"error": {"message": "Quota exceeded", "status": "RESOURCE_EXHAUSTED"}},
            )
        return SecurityScanResponse(
            summary="No issues found.",
            findings=[],
            total_findings=0,
        ).model_dump_json()

    monkeypatch.setattr("app.services.ai_analyzer.genai.Client", _FakeClient)
    monkeypatch.setattr(analyzer, "_invoke_gemini_sync", _fake_invoke)
    res, _ = await analyzer.analyze_github_pr(
        plaintext_api_key="AIzaSyUserAutoKey1234567",
        repo_full_name="alice/demo",
        pr_number=1,
        annotated_diff="[L1] +x = 1",
        raw_diff_text="+x = 1",
        valid_lines_by_file={"app.py": {1}},
        diff_text_by_file={"app.py": "+x = 1"},
        is_partial=False,
    )
    assert res.total_findings == 0
    assert called_models == ["gemini-2.5-flash", "gemini-3-flash-preview"]

    # Subsequent calls with the same key go straight to the cached working model
    called_models.clear()
    await analyzer.analyze_github_pr(
        plaintext_api_key="AIzaSyUserAutoKey1234567",
        repo_full_name="alice/demo",
        pr_number=2,
        annotated_diff="[L1] +y = 2",
        raw_diff_text="+y = 2",
        valid_lines_by_file={"app.py": {1}},
        diff_text_by_file={"app.py": "+y = 2"},
        is_partial=False,
    )
    assert called_models == ["gemini-3-flash-preview"]
