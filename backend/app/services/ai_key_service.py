import asyncio
import logging
from datetime import datetime
from typing import Literal, cast
from uuid import UUID

from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types

from app.core.config import Settings, get_settings
from app.core.crypto import KeyringCryptoService, mask_api_key
from app.core.exceptions import AIProviderError
from app.core.logging import redact_secrets
from app.db.api_keys_repo import ApiKeysRepository
from app.schemas.ai_config import AIStatusResponse, VerifyKeyResponse
from app.schemas.audit import AuditEventType
from app.services.ai_models import (
    build_gemini_model_candidates,
    discover_supported_gemini_models,
)
from app.services.audit_service import AuditService

logger = logging.getLogger(__name__)


def _map_gemini_error(exc: Exception) -> AIProviderError:
    if isinstance(exc, TimeoutError | asyncio.TimeoutError):
        return AIProviderError(
            "Gemini API verification timed out. Please try again.",
            status_code=504,
            error_code="AI_TIMEOUT",
        )
    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", None)
        if code in (400, 401, 403):
            return AIProviderError(
                "Invalid or unauthorized Gemini API key.",
                status_code=422,
                error_code="AI_KEY_INVALID",
            )
        if code == 404:
            return AIProviderError(
                "Configured Gemini model is currently unavailable for this key.",
                status_code=502,
                error_code="AI_MODEL_UNAVAILABLE",
            )
        if code == 429:
            return AIProviderError(
                "Gemini API quota exceeded or rate limit reached.",
                status_code=429,
                error_code="AI_QUOTA_EXCEEDED",
            )
    return AIProviderError(
        "Unable to verify Gemini API key with Google AI provider.",
        status_code=502,
        error_code="AI_PROVIDER_ERROR",
    )


class AIKeyService:
    """Manages BYOK Gemini API key verification, AES-256-GCM storage, and deletion."""

    def __init__(
        self,
        repo: ApiKeysRepository,
        crypto: KeyringCryptoService,
        audit: AuditService,
        settings: Settings | None = None,
    ) -> None:
        self._repo = repo
        self._crypto = crypto
        self._audit = audit
        self._settings = settings or get_settings()

    def _call_gemini_minimal_check(self, plaintext_key: str) -> str | None:
        client = genai.Client(api_key=plaintext_key)
        candidates = build_gemini_model_candidates(self._settings.GEMINI_MODEL)
        last_404: Exception | None = None

        def _try_models(models_to_try: list[str]) -> str | None:
            nonlocal last_404
            for model_name in models_to_try:
                try:
                    client.models.generate_content(
                        model=model_name,
                        contents="Reply with OK",
                        config=genai_types.GenerateContentConfig(
                            max_output_tokens=8,
                            temperature=0.0,
                        ),
                    )
                    return model_name
                except genai_errors.APIError as exc:
                    if getattr(exc, "code", None) == 404:
                        logger.warning(
                            "Gemini model '%s' returned 404 during key verification; trying next",
                            model_name,
                        )
                        last_404 = exc
                        continue
                    raise
            return None

        matched = _try_models(candidates)
        if matched is not None:
            return matched

        discovered = discover_supported_gemini_models(client, exclude=set(candidates))
        if discovered:
            matched = _try_models(discovered)
            if matched is not None:
                return matched

        assert last_404 is not None
        raise last_404

    async def verify_key(self, *, user_id: UUID, plaintext_key: str) -> VerifyKeyResponse:
        cleaned = plaintext_key.strip()
        try:
            verified_model = await asyncio.wait_for(
                asyncio.to_thread(self._call_gemini_minimal_check, cleaned),
                timeout=15.0,
            )
        except Exception as exc:
            mapped = _map_gemini_error(exc)
            logger.info(
                "Gemini key verification failed: error_code=%s status=%s detail=%s",
                mapped.error_code,
                getattr(exc, "code", None),
                redact_secrets(str(exc))[:300],
            )
            self._audit.log(
                user_id=user_id,
                event_type=AuditEventType.GEMINI_KEY_VERIFICATION_FAILED,
                description="Gemini API key verification failed",
                metadata={"error_code": mapped.error_code},
            )
            raise mapped from exc

        return VerifyKeyResponse(
            valid=True,
            model=verified_model or self._settings.GEMINI_MODEL,
        )

    async def configure_key(self, *, user_id: UUID, plaintext_key: str) -> AIStatusResponse:
        cleaned = plaintext_key.strip()
        verified = await self.verify_key(user_id=user_id, plaintext_key=cleaned)

        envelope, key_id = self._crypto.encrypt_api_key(
            cleaned,
            user_id=user_id,
            provider="gemini",
        )
        hint = mask_api_key(cleaned)
        row = self._repo.upsert_key(
            user_id,
            encrypted_api_key=envelope,
            encryption_key_id=key_id,
            key_hint=hint,
            provider="gemini",
        )
        self._audit.log(
            user_id=user_id,
            event_type=AuditEventType.GEMINI_KEY_CONFIGURED,
            description="Gemini API key configured and verified",
            metadata={"provider": "gemini", "key_hint": hint, "model": verified.model},
        )
        return AIStatusResponse(
            configured=True,
            provider="gemini",
            key_status="active",
            key_hint=hint,
            last_verified_at=cast(datetime | None, row.get("last_verified_at")),
            model=verified.model,
        )

    def get_status(self, *, user_id: UUID) -> AIStatusResponse:
        row = self._repo.get_by_user(user_id, provider="gemini")
        if row is None:
            return AIStatusResponse(
                configured=False,
                provider="gemini",
                key_status="not_configured",
                key_hint=None,
                last_verified_at=None,
                model=self._settings.GEMINI_MODEL,
            )
        status_val = cast(
            Literal["active", "invalid", "revoked", "not_configured"],
            str(row.get("key_status", "active")),
        )
        return AIStatusResponse(
            configured=True,
            provider="gemini",
            key_status=status_val,
            key_hint=str(row["key_hint"]) if row.get("key_hint") else None,
            last_verified_at=cast(datetime | None, row.get("last_verified_at")),
            model=self._settings.GEMINI_MODEL,
        )

    def delete_key(self, *, user_id: UUID) -> bool:
        deleted = self._repo.delete_key(user_id, provider="gemini")
        if deleted:
            self._audit.log(
                user_id=user_id,
                event_type=AuditEventType.GEMINI_KEY_DELETED,
                description="Gemini API key deleted",
                metadata={"provider": "gemini"},
            )
        return deleted
