import asyncio
import logging
import time
from datetime import datetime
from typing import Any, Literal, cast
from uuid import UUID

from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types

from app.core.config import Settings, get_settings
from app.core.crypto import KeyringCryptoService, mask_api_key
from app.core.logging import redact_secrets
from app.db.api_keys_repo import ApiKeysRepository
from app.schemas.ai_config import AIStatusResponse, ConfiguredProviderOut, VerifyKeyResponse
from app.schemas.audit import AuditEventType
from app.services.ai_models import (
    cache_gemini_model,
    discover_supported_gemini_models,
    get_cached_gemini_model,
    is_auto_model_setting,
    is_key_level_gemini_error,
    is_recoverable_model_error,
    list_key_model_candidates,
    map_gemini_provider_error,
    pick_best_gemini_error,
    sanitize_api_key,
)
from app.services.audit_service import AuditService
from app.services.llm_gateway import (
    PROVIDER_SPECS,
    AIProviderName,
    UnifiedLLMGateway,
    detect_provider_from_key,
    normalize_provider,
)

logger = logging.getLogger(__name__)


class AIKeyService:
    """Manages multi-provider BYOK key verification, encryption at rest, and lifecycle."""

    def __init__(
        self,
        repo: ApiKeysRepository,
        crypto: KeyringCryptoService,
        audit: AuditService,
        settings: Settings | None = None,
        gateway: UnifiedLLMGateway | None = None,
    ) -> None:
        self._repo = repo
        self._crypto = crypto
        self._audit = audit
        self._settings = settings or get_settings()
        self._gateway = gateway or UnifiedLLMGateway()

    def _call_gemini_minimal_check(self, plaintext_key: str) -> str | None:
        client = genai.Client(
            api_key=plaintext_key,
            http_options=genai_types.HttpOptions(timeout=10_000),
        )
        preferred = (
            get_cached_gemini_model(plaintext_key)
            if is_auto_model_setting(self._settings.GEMINI_MODEL)
            else self._settings.GEMINI_MODEL
        )
        candidates = list_key_model_candidates(client, preferred_model=preferred, limit=15)
        last_exc: Exception | None = None

        def _try_models(models_to_try: list[str]) -> str | None:
            nonlocal last_exc
            for model_name in models_to_try:
                try:
                    client.models.generate_content(
                        model=model_name,
                        contents="Reply with OK",
                        config=genai_types.GenerateContentConfig(
                            max_output_tokens=16,
                            temperature=0.0,
                        ),
                    )
                    cache_gemini_model(plaintext_key, model_name)
                    return model_name
                except genai_errors.APIError as exc:
                    if is_key_level_gemini_error(exc):
                        raise
                    if is_recoverable_model_error(exc):
                        logger.warning(
                            "Gemini model '%s' failed during key verification (code=%s); "
                            "trying next",
                            model_name,
                            getattr(exc, "code", None),
                        )
                        last_exc = pick_best_gemini_error(last_exc, exc)
                        continue
                    raise
                except TimeoutError as exc:
                    logger.warning(
                        "Gemini model '%s' timed out during key verification; trying next",
                        model_name,
                    )
                    last_exc = pick_best_gemini_error(last_exc, exc)
                    continue
            return None

        matched = _try_models(candidates)
        if matched is not None:
            return matched

        discovered = discover_supported_gemini_models(client, exclude=set(candidates), limit=15)
        if discovered:
            matched = _try_models(discovered)
            if matched is not None:
                return matched

        if last_exc is not None:
            raise last_exc
        raise RuntimeError("No compatible Gemini models found for this API key")

    def _resolve_provider(self, *, provider: str | None, cleaned_key: str) -> AIProviderName:
        if provider:
            return normalize_provider(provider)
        detected = detect_provider_from_key(cleaned_key)
        return detected or "gemini"

    async def verify_key(
        self,
        *,
        user_id: UUID,
        plaintext_key: str,
        provider: str | None = None,
    ) -> VerifyKeyResponse:
        cleaned = sanitize_api_key(plaintext_key)
        resolved_provider = self._resolve_provider(provider=provider, cleaned_key=cleaned)
        started = time.monotonic()

        if resolved_provider == "gemini":
            try:
                verified_model = await asyncio.wait_for(
                    asyncio.to_thread(self._call_gemini_minimal_check, cleaned),
                    timeout=35.0,
                )
            except Exception as exc:
                mapped = map_gemini_provider_error(exc, context="verify")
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
                    metadata={"error_code": mapped.error_code, "provider": "gemini"},
                )
                raise mapped from exc

            latency_ms = max(1, int((time.monotonic() - started) * 1000))
            return VerifyKeyResponse(
                valid=True,
                provider="gemini",
                model=verified_model or self._settings.GEMINI_MODEL,
                latency_ms=latency_ms,
            )

        try:
            result = await self._gateway.verify_provider_key(
                provider=resolved_provider,
                plaintext_key=cleaned,
            )
        except Exception as exc:
            error_code = str(getattr(exc, "error_code", "") or "")
            if not error_code:
                error_code = map_gemini_provider_error(exc, context="verify").error_code
            logger.info(
                "AI provider '%s' verification failed: error_code=%s detail=%s",
                resolved_provider,
                error_code,
                redact_secrets(str(exc))[:300],
            )
            provider_label = PROVIDER_SPECS[resolved_provider].display_name
            self._audit.log(
                user_id=user_id,
                event_type=AuditEventType.AI_PROVIDER_VERIFICATION_FAILED,
                description=f"{provider_label} API key verification failed",
                metadata={"error_code": error_code, "provider": resolved_provider},
            )
            raise

        return VerifyKeyResponse(
            valid=True,
            provider=resolved_provider,
            model=result.model,
            latency_ms=result.latency_ms,
        )

    async def configure_key(
        self,
        *,
        user_id: UUID,
        plaintext_key: str,
        provider: str | None = None,
    ) -> AIStatusResponse:
        cleaned = sanitize_api_key(plaintext_key)
        resolved_provider = self._resolve_provider(provider=provider, cleaned_key=cleaned)
        verified = await self.verify_key(
            user_id=user_id,
            plaintext_key=cleaned,
            provider=resolved_provider,
        )

        envelope, key_id = self._crypto.encrypt_api_key(
            cleaned,
            user_id=user_id,
            provider=resolved_provider,
        )
        hint = mask_api_key(cleaned)
        row = self._repo.upsert_key(
            user_id,
            encrypted_api_key=envelope,
            encryption_key_id=key_id,
            key_hint=hint,
            provider=resolved_provider,
        )
        event_type = (
            AuditEventType.GEMINI_KEY_CONFIGURED
            if resolved_provider == "gemini"
            else AuditEventType.AI_PROVIDER_CONFIGURED
        )
        provider_label = PROVIDER_SPECS[resolved_provider].display_name
        self._audit.log(
            user_id=user_id,
            event_type=event_type,
            description=f"{provider_label} API key configured and verified",
            metadata={
                "provider": resolved_provider,
                "key_hint": hint,
                "model": verified.model,
                "latency_ms": verified.latency_ms,
            },
        )
        status = self.get_status(user_id=user_id, provider=resolved_provider)
        return status.model_copy(
            update={
                "configured": True,
                "provider": resolved_provider,
                "active_provider": resolved_provider,
                "key_status": "active",
                "key_hint": hint,
                "last_verified_at": cast(datetime | None, row.get("last_verified_at")),
                "model": verified.model,
                "latency_ms": verified.latency_ms,
            }
        )

    def _row_to_provider_out(self, row: dict[str, Any]) -> ConfiguredProviderOut:
        prov = normalize_provider(str(row.get("provider") or "gemini"))
        spec = PROVIDER_SPECS[prov]
        model = self._settings.GEMINI_MODEL if prov == "gemini" else spec.primary_model
        return ConfiguredProviderOut(
            provider=prov,
            display_name=spec.display_name,
            key_status=cast(
                Literal["active", "invalid", "revoked", "not_configured"],
                str(row.get("key_status", "active")),
            ),
            key_hint=str(row["key_hint"]) if row.get("key_hint") else None,
            is_active=bool(row.get("is_active", True)),
            last_verified_at=cast(datetime | None, row.get("last_verified_at")),
            model=model,
        )

    def get_status(
        self,
        *,
        user_id: UUID,
        provider: str | None = None,
    ) -> AIStatusResponse:
        list_fn = getattr(self._repo, "list_by_user", None)
        rows: list[dict[str, Any]]
        if callable(list_fn):
            rows = cast(list[dict[str, Any]], list_fn(user_id))
        else:
            single = self._repo.get_by_user(user_id, provider=provider or "gemini")
            rows = [single] if single is not None else []

        if not rows:
            return AIStatusResponse(
                configured=False,
                provider="gemini",
                active_provider=None,
                configured_providers=[],
                key_status="not_configured",
                key_hint=None,
                last_verified_at=None,
                model=self._settings.GEMINI_MODEL,
            )

        selected: dict[str, Any] | None = None
        if provider:
            target = normalize_provider(provider)
            selected = next((r for r in rows if r.get("provider") == target), None)
        if selected is None:
            selected = next(
                (r for r in rows if r.get("is_active", True) and r.get("key_status") == "active"),
                None,
            )
        if selected is None:
            selected = next((r for r in rows if r.get("key_status") == "active"), rows[0])

        prov = normalize_provider(str(selected.get("provider") or "gemini"))
        spec = PROVIDER_SPECS[prov]
        status_val = cast(
            Literal["active", "invalid", "revoked", "not_configured"],
            str(selected.get("key_status", "active")),
        )
        return AIStatusResponse(
            configured=True,
            provider=prov,
            active_provider=prov if status_val == "active" else None,
            configured_providers=[self._row_to_provider_out(r) for r in rows],
            key_status=status_val,
            key_hint=str(selected["key_hint"]) if selected.get("key_hint") else None,
            last_verified_at=cast(datetime | None, selected.get("last_verified_at")),
            model=self._settings.GEMINI_MODEL if prov == "gemini" else spec.primary_model,
        )

    def delete_key(self, *, user_id: UUID, provider: str | None = None) -> bool:
        target = normalize_provider(provider) if provider else None
        if target is not None:
            deleted = self._repo.delete_key(user_id, provider=target)
        else:
            list_fn = getattr(self._repo, "list_by_user", None)
            if callable(list_fn):
                rows = cast(list[dict[str, Any]], list_fn(user_id))
                deleted = any(
                    self._repo.delete_key(user_id, provider=str(r.get("provider") or "gemini"))
                    for r in rows
                )
            else:
                deleted = self._repo.delete_key(user_id, provider="gemini")
        if deleted:
            event_type = (
                AuditEventType.GEMINI_KEY_DELETED
                if target in (None, "gemini")
                else AuditEventType.AI_PROVIDER_DELETED
            )
            self._audit.log(
                user_id=user_id,
                event_type=event_type,
                description="AI provider API key deleted",
                metadata={"provider": target or "all"},
            )
        return deleted
