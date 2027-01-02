import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Any, Literal

import litellm
from google import genai
from google.genai import types as genai_types

from app.core.exceptions import AIProviderError
from app.services.ai_models import (
    discover_supported_gemini_models,
    is_key_level_gemini_error,
    is_recoverable_model_error,
    list_key_model_candidates,
    sanitize_api_key,
)

logger = logging.getLogger(__name__)

# Silence verbose litellm debug/telemetry output and avoid leaking sensitive details
litellm.suppress_debug_info = True
litellm.telemetry = False

AIProviderName = Literal["gemini", "anthropic", "groq", "openai", "mistral", "openrouter"]

PROVIDER_ALIASES: dict[str, AIProviderName] = {
    "gemini": "gemini",
    "google": "gemini",
    "google_gemini": "gemini",
    "claude": "anthropic",
    "anthropic": "anthropic",
    "groq": "groq",
    "openai": "openai",
    "mistral": "mistral",
    "mistral_ai": "mistral",
    "openrouter": "openrouter",
}


@dataclass(frozen=True, slots=True)
class ProviderSpec:
    id: AIProviderName
    display_name: str
    primary_model: str
    fallback_models: tuple[str, ...]


PROVIDER_SPECS: dict[AIProviderName, ProviderSpec] = {
    "gemini": ProviderSpec(
        id="gemini",
        display_name="Google Gemini",
        primary_model="gemini/gemini-2.5-flash",
        fallback_models=("gemini/gemini-2.0-flash", "gemini/gemini-2.5-flash-lite"),
    ),
    "anthropic": ProviderSpec(
        id="anthropic",
        display_name="Anthropic Claude",
        primary_model="anthropic/claude-sonnet-4-5",
        fallback_models=("anthropic/claude-3-5-sonnet-latest", "anthropic/claude-3-5-haiku-latest"),
    ),
    "groq": ProviderSpec(
        id="groq",
        display_name="Groq",
        primary_model="groq/llama-3.3-70b-versatile",
        fallback_models=("groq/llama-3.1-8b-instant",),
    ),
    "openai": ProviderSpec(
        id="openai",
        display_name="OpenAI",
        primary_model="openai/gpt-4o",
        fallback_models=("openai/gpt-4o-mini",),
    ),
    "mistral": ProviderSpec(
        id="mistral",
        display_name="Mistral AI",
        primary_model="mistral/codestral-latest",
        fallback_models=("mistral/mistral-large-latest",),
    ),
    "openrouter": ProviderSpec(
        id="openrouter",
        display_name="OpenRouter",
        primary_model="openrouter/anthropic/claude-3.5-sonnet",
        fallback_models=("openrouter/google/gemini-2.5-flash", "openrouter/openai/gpt-4o-mini"),
    ),
}


@dataclass(frozen=True, slots=True)
class ProviderVerifyResult:
    valid: bool
    provider: AIProviderName
    model: str
    latency_ms: int


@dataclass(frozen=True, slots=True)
class LLMCompletionResult:
    raw_text: str
    provider: AIProviderName
    model_used: str
    tokens_used: int
    latency_ms: int


def normalize_provider(raw_provider: str | None) -> AIProviderName:
    if not raw_provider:
        return "gemini"
    cleaned = raw_provider.strip().lower().replace("-", "_").replace(" ", "_")
    resolved = PROVIDER_ALIASES.get(cleaned)
    if resolved is None:
        raise AIProviderError(
            f"Unsupported AI provider '{raw_provider}'.",
            status_code=422,
            error_code="UNSUPPORTED_PROVIDER",
        )
    return resolved


def detect_provider_from_key(raw_key: str) -> AIProviderName | None:
    """Auto-detect the AI provider company from a pasted API key prefix."""
    cleaned = sanitize_api_key(raw_key)
    if cleaned.startswith("AIza"):
        return "gemini"
    if cleaned.startswith("sk-ant-"):
        return "anthropic"
    if cleaned.startswith("sk-or-"):
        return "openrouter"
    if cleaned.startswith("gsk_"):
        return "groq"
    if cleaned.startswith("sk-"):
        return "openai"
    return None


def resolve_provider_models(provider: AIProviderName, plaintext_key: str = "") -> list[str]:
    """Return ordered litellm model identifiers (primary + fallbacks) for a provider."""
    spec = PROVIDER_SPECS[provider]
    candidates = [spec.primary_model, *spec.fallback_models]
    if provider == "gemini" and plaintext_key:
        try:
            client = genai.Client(
                api_key=plaintext_key,
                http_options=genai_types.HttpOptions(timeout=8_000),
            )
            discovered = list_key_model_candidates(client, preferred_model=None, limit=12)
            for short_name in discovered:
                prefixed = f"gemini/{short_name}"
                if prefixed not in candidates:
                    candidates.append(prefixed)
        except Exception as exc:
            if is_key_level_gemini_error(exc):
                raise
            # Fall back to static Gemini candidates when discovery is mocked or unavailable
            pass
    return candidates


def _is_key_auth_failure(exc: Exception) -> bool:
    if is_key_level_gemini_error(exc):
        return True
    cls_name = exc.__class__.__name__.lower()
    if "authenticationerror" in cls_name or "permissiondenied" in cls_name:
        return True
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    if status == 401:
        return True
    text = str(exc).lower()
    auth_markers = (
        "invalid api key",
        "invalid_api_key",
        "incorrect api key",
        "authentication",
        "unauthorized",
        "api_key_invalid",
        "api key not valid",
        "invalid x-api-key",
    )
    return status in (400, 403) and any(m in text for m in auth_markers)


def _is_recoverable_gateway_error(exc: Exception) -> bool:
    if is_recoverable_model_error(exc):
        return True
    if _is_key_auth_failure(exc):
        return False
    cls_name = exc.__class__.__name__.lower()
    if any(
        k in cls_name
        for k in ("notfound", "ratelimit", "serviceunavailable", "timeout", "badrequest")
    ):
        return True
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    if status in (400, 403, 404, 429, 500, 502, 503, 504):
        return True
    text = str(exc).lower()
    return any(
        marker in text
        for marker in ("429", "rate limit", "ratelimit", "overloaded", "not found", "404", "503")
    )


def map_gateway_error(
    exc: Exception,
    *,
    provider: AIProviderName,
    context: Literal["verify", "analysis"],
) -> AIProviderError:
    if isinstance(exc, AIProviderError):
        return exc
    is_timeout = (
        isinstance(exc, TimeoutError | asyncio.TimeoutError)
        or "timeout" in exc.__class__.__name__.lower()
    )
    if is_timeout:
        msg = (
            f"{PROVIDER_SPECS[provider].display_name} API verification timed out."
            if context == "verify"
            else f"{PROVIDER_SPECS[provider].display_name} analysis timed out."
        )
        return AIProviderError(msg, status_code=504, error_code="AI_TIMEOUT")
    if _is_key_auth_failure(exc):
        return AIProviderError(
            f"Invalid or unauthorized {PROVIDER_SPECS[provider].display_name} API key.",
            status_code=422,
            error_code="AI_KEY_INVALID",
        )
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    if status == 429 or "ratelimit" in exc.__class__.__name__.lower():
        return AIProviderError(
            f"{PROVIDER_SPECS[provider].display_name} quota exceeded or rate limit reached.",
            status_code=429,
            error_code="AI_QUOTA_EXCEEDED",
        )
    if status in (400, 403, 404) or "notfound" in exc.__class__.__name__.lower():
        display = PROVIDER_SPECS[provider].display_name
        return AIProviderError(
            f"No compatible {display} model is available for this key.",
            status_code=502,
            error_code="AI_MODEL_UNAVAILABLE",
        )
    return AIProviderError(
        f"Unable to reach {PROVIDER_SPECS[provider].display_name} provider.",
        status_code=502,
        error_code="AI_PROVIDER_ERROR",
    )


def _extract_litellm_text_and_tokens(response: Any) -> tuple[str, int]:
    choices = getattr(response, "choices", None) or []
    content = ""
    if choices:
        msg = getattr(choices[0], "message", None)
        content = str(getattr(msg, "content", "") or "")
    usage = getattr(response, "usage", None)
    tokens = 0
    if usage is not None:
        total = getattr(usage, "total_tokens", None)
        if isinstance(total, int) and total >= 0:
            tokens = total
        else:
            pt = getattr(usage, "prompt_tokens", 0) or 0
            ct = getattr(usage, "completion_tokens", 0) or 0
            tokens = max(0, int(pt) + int(ct))
    return content, tokens


class UnifiedLLMGateway:
    """Multi-provider LLM gateway powered by LiteLLM with primary + backup model routing."""

    def _call_completion_sync(
        self,
        *,
        model: str,
        api_key: str,
        messages: list[dict[str, str]],
        max_tokens: int | None = None,
        temperature: float = 0.1,
        response_format: dict[str, Any] | None = None,
        timeout: float = 35.0,
    ) -> Any:
        kwargs: dict[str, Any] = {
            "model": model,
            "api_key": api_key,
            "messages": messages,
            "temperature": temperature,
            "timeout": timeout,
        }
        if max_tokens is not None:
            kwargs["max_tokens"] = max_tokens
        if response_format is not None:
            kwargs["response_format"] = response_format
        return litellm.completion(**kwargs)

    async def verify_provider_key(
        self,
        *,
        provider: AIProviderName,
        plaintext_key: str,
    ) -> ProviderVerifyResult:
        cleaned = sanitize_api_key(plaintext_key)
        started = time.monotonic()
        models = await asyncio.to_thread(resolve_provider_models, provider, cleaned)
        last_exc: Exception | None = None

        for model_id in models:
            try:
                await asyncio.wait_for(
                    asyncio.to_thread(
                        self._call_completion_sync,
                        model=model_id,
                        api_key=cleaned,
                        messages=[{"role": "user", "content": "OK"}],
                        max_tokens=1,
                        temperature=0.0,
                        timeout=12.0,
                    ),
                    timeout=15.0,
                )
                latency_ms = max(1, int((time.monotonic() - started) * 1000))
                return ProviderVerifyResult(
                    valid=True,
                    provider=provider,
                    model=model_id,
                    latency_ms=latency_ms,
                )
            except Exception as exc:
                if _is_key_auth_failure(exc):
                    raise map_gateway_error(exc, provider=provider, context="verify") from exc
                if _is_recoverable_gateway_error(exc):
                    logger.warning(
                        "Gateway verification fallback from model=%s (%s)",
                        model_id,
                        exc.__class__.__name__,
                    )
                    last_exc = exc
                    continue
                raise map_gateway_error(exc, provider=provider, context="verify") from exc

        if provider == "gemini":
            try:
                client = genai.Client(api_key=cleaned)
                discovered = await asyncio.to_thread(
                    discover_supported_gemini_models,
                    client,
                    exclude={m.removeprefix("gemini/") for m in models},
                    limit=10,
                )
                for short_name in discovered:
                    model_id = f"gemini/{short_name}"
                    try:
                        await asyncio.wait_for(
                            asyncio.to_thread(
                                self._call_completion_sync,
                                model=model_id,
                                api_key=cleaned,
                                messages=[{"role": "user", "content": "OK"}],
                                max_tokens=1,
                                temperature=0.0,
                                timeout=12.0,
                            ),
                            timeout=15.0,
                        )
                        latency_ms = max(1, int((time.monotonic() - started) * 1000))
                        return ProviderVerifyResult(
                            valid=True,
                            provider=provider,
                            model=model_id,
                            latency_ms=latency_ms,
                        )
                    except Exception as exc:
                        last_exc = exc
                        if _is_key_auth_failure(exc):
                            break
            except Exception as exc:
                logger.debug("Gemini fallback model discovery aborted: %s", exc.__class__.__name__)

        assert last_exc is not None
        raise map_gateway_error(last_exc, provider=provider, context="verify") from last_exc

    async def complete_structured_review(
        self,
        *,
        provider: AIProviderName,
        plaintext_key: str,
        system_instruction: str,
        user_prompt: str,
        temperature: float = 0.1,
    ) -> LLMCompletionResult:
        cleaned = sanitize_api_key(plaintext_key)
        started = time.monotonic()
        models = await asyncio.to_thread(resolve_provider_models, provider, cleaned)
        messages = [
            {"role": "system", "content": system_instruction},
            {"role": "user", "content": user_prompt},
        ]
        last_exc: Exception | None = None

        for model_id in models:
            for use_json_mode in (True, False):
                try:
                    response = await asyncio.wait_for(
                        asyncio.to_thread(
                            self._call_completion_sync,
                            model=model_id,
                            api_key=cleaned,
                            messages=messages,
                            temperature=temperature,
                            response_format={"type": "json_object"} if use_json_mode else None,
                            timeout=40.0,
                        ),
                        timeout=45.0,
                    )
                    raw_text, tokens_used = _extract_litellm_text_and_tokens(response)
                    if not raw_text.strip():
                        raise AIProviderError(
                            "AI provider returned an empty response.",
                            status_code=502,
                            error_code="AI_INVALID_RESPONSE",
                        )
                    latency_ms = max(1, int((time.monotonic() - started) * 1000))
                    return LLMCompletionResult(
                        raw_text=raw_text,
                        provider=provider,
                        model_used=model_id,
                        tokens_used=tokens_used,
                        latency_ms=latency_ms,
                    )
                except Exception as exc:
                    if _is_key_auth_failure(exc):
                        raise map_gateway_error(exc, provider=provider, context="analysis") from exc
                    if use_json_mode and (
                        getattr(exc, "status_code", None) == 400
                        or "response_format" in str(exc).lower()
                        or "json" in str(exc).lower()
                    ):
                        last_exc = exc
                        continue
                    if _is_recoverable_gateway_error(exc):
                        logger.warning(
                            "Gateway analysis fallback from model=%s (%s)",
                            model_id,
                            exc.__class__.__name__,
                        )
                        last_exc = exc
                        break
                    raise map_gateway_error(exc, provider=provider, context="analysis") from exc

        assert last_exc is not None
        raise map_gateway_error(last_exc, provider=provider, context="analysis") from last_exc
