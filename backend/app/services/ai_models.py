import asyncio
import hashlib
import threading
import time
from typing import Any, Literal

from google.genai import errors as genai_errors

from app.core.exceptions import AIProviderError

FALLBACK_GEMINI_MODELS: tuple[str, ...] = (
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
)

_NON_TEXT_MODEL_KEYWORDS: tuple[str, ...] = (
    "embedding",
    "imagen",
    "veo",
    "tts",
    "aqa",
    "image",
    "audio",
    "live",
    "dialog",
    "computer-use",
    "robotics",
    "deep-research",
    "lyria",
    "transcribe",
    "bisheng",
    "gemma",
)

_PREFERRED_MODEL_ORDER: dict[str, int] = {
    "gemini-2.5-flash": 0,
    "gemini-2.5-flash-lite": 1,
    "gemini-2.0-flash": 2,
    "gemini-2.0-flash-lite": 3,
    "gemini-3-flash-preview": 4,
    "gemini-2.5-pro": 5,
    "gemini-1.5-flash": 6,
    "gemini-1.5-pro": 7,
    "gemini-3-pro-preview": 8,
}

_KEY_LEVEL_ERROR_MARKERS: tuple[str, ...] = (
    "api_key_invalid",
    "api key not valid",
    "api key expired",
    "api_key_expired",
    "api_key_service_blocked",
    "api_key_http_referrer_blocked",
    "api_key_ip_address_blocked",
    "api_key_android_app_blocked",
    "api_key_ios_app_blocked",
    "invalid api key",
    "invalid_api_key",
    "unregistered callers",
    "user location is not supported",
)

_CACHE_TTL_SECONDS = 3600.0
_CACHE_MAX_ENTRIES = 512
_cache_lock = threading.Lock()
_working_model_cache: dict[str, tuple[str, float]] = {}


def sanitize_api_key(raw_key: str) -> str:
    """Trim whitespace and accidental surrounding quotes from a pasted API key."""
    return raw_key.strip().strip('"').strip("'").strip()


def is_auto_model_setting(configured_model: str | None) -> bool:
    """Return True when no single Gemini model is pinned."""
    return not configured_model or configured_model.strip().lower() in ("", "auto")


def resolve_default_gemini_model(configured_model: str | None = None) -> str:
    """Resolve an explicit default Gemini model name when 'auto' is configured."""
    if not is_auto_model_setting(configured_model):
        assert configured_model is not None
        return configured_model.strip()
    return FALLBACK_GEMINI_MODELS[0]


def build_gemini_model_candidates(primary_model: str | None = None) -> list[str]:
    """Return deduplicated ordered Gemini model names starting with primary_model."""
    seen: set[str] = set()
    candidates: list[str] = []
    ordered_raw: tuple[str, ...] = (
        FALLBACK_GEMINI_MODELS
        if is_auto_model_setting(primary_model)
        else (str(primary_model), *FALLBACK_GEMINI_MODELS)
    )
    for raw in ordered_raw:
        name = raw.strip()
        if name and name not in seen:
            seen.add(name)
            candidates.append(name)
    return candidates


def _key_fingerprint(plaintext_key: str) -> str:
    return hashlib.sha256(plaintext_key.encode("utf-8")).hexdigest()


def get_cached_gemini_model(plaintext_key: str) -> str | None:
    """Return recently verified working model for this API key hash, if cached."""
    fp = _key_fingerprint(plaintext_key)
    now = time.monotonic()
    with _cache_lock:
        entry = _working_model_cache.get(fp)
        if entry is None:
            return None
        model_name, expires_at = entry
        if expires_at <= now:
            _working_model_cache.pop(fp, None)
            return None
        return model_name


def cache_gemini_model(plaintext_key: str, model_name: str) -> None:
    """Remember the latest working model for an API key hash without storing the key."""
    cleaned = model_name.strip()
    if not cleaned:
        return
    fp = _key_fingerprint(plaintext_key)
    now = time.monotonic()
    with _cache_lock:
        if len(_working_model_cache) >= _CACHE_MAX_ENTRIES and fp not in _working_model_cache:
            expired = [k for k, (_, exp) in _working_model_cache.items() if exp <= now]
            for k in expired:
                _working_model_cache.pop(k, None)
            if len(_working_model_cache) >= _CACHE_MAX_ENTRIES:
                oldest_key = min(_working_model_cache, key=lambda k: _working_model_cache[k][1])
                _working_model_cache.pop(oldest_key, None)
        _working_model_cache[fp] = (cleaned, now + _CACHE_TTL_SECONDS)


def _model_sort_key(name: str) -> tuple[int, int, str]:
    lower = name.lower()
    if name in _PREFERRED_MODEL_ORDER:
        return (0, _PREFERRED_MODEL_ORDER[name], name)
    is_unstable = 1 if ("preview" in lower or "exp" in lower) else 0
    if "flash" in lower:
        return (1, is_unstable, name)
    if "pro" in lower:
        return (2, is_unstable, name)
    return (3, is_unstable, name)


def is_key_level_gemini_error(exc: Exception) -> bool:
    """Return True when the error indicates the API key itself is invalid or blocked."""
    if not isinstance(exc, genai_errors.APIError):
        return False
    if bool(getattr(exc, "_sentinel_key_auth_error", False)):
        return True
    code = getattr(exc, "code", None)
    if code == 401:
        return True
    if code not in (400, 403):
        return False

    haystack = " ".join(
        str(part)
        for part in (
            getattr(exc, "status", None),
            getattr(exc, "message", None),
            getattr(exc, "details", None),
            str(exc),
        )
        if part
    ).lower()
    return any(marker in haystack for marker in _KEY_LEVEL_ERROR_MARKERS)


def is_recoverable_model_error(exc: Exception) -> bool:
    """Return True when trying another Gemini model for the same key may succeed."""
    if isinstance(exc, TimeoutError | asyncio.TimeoutError):
        return True
    if isinstance(exc, genai_errors.APIError):
        if is_key_level_gemini_error(exc):
            return False
        code = getattr(exc, "code", None)
        return code in (400, 403, 404, 429, 500, 502, 503, 504)
    return False


def pick_best_gemini_error(current: Exception | None, candidate: Exception) -> Exception:
    """Choose the most informative failure when all candidate models fail."""
    if current is None:
        return candidate

    def _priority(exc: Exception) -> int:
        if is_key_level_gemini_error(exc):
            return 5
        if isinstance(exc, genai_errors.APIError):
            code = getattr(exc, "code", None)
            if code == 429:
                return 4
            if code in (500, 502, 503, 504):
                return 3
            if code == 404:
                return 2
            if code in (400, 403):
                return 1
        if isinstance(exc, TimeoutError | asyncio.TimeoutError):
            return 3
        return 0

    return candidate if _priority(candidate) >= _priority(current) else current


def map_gemini_provider_error(
    exc: Exception,
    *,
    context: Literal["verify", "analysis"],
) -> AIProviderError:
    """Map Gemini SDK/network exceptions into standardized safe AIProviderError envelopes."""
    if isinstance(exc, AIProviderError):
        return exc
    if isinstance(exc, TimeoutError | asyncio.TimeoutError):
        msg = (
            "Gemini API verification timed out. Please try again."
            if context == "verify"
            else "AI security analysis timed out. Please retry."
        )
        return AIProviderError(msg, status_code=504, error_code="AI_TIMEOUT")
    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", None)
        if is_key_level_gemini_error(exc) or code == 401:
            msg = (
                "Invalid or unauthorized Gemini API key."
                if context == "verify"
                else "Your Gemini API key is invalid or unauthorized."
            )
            return AIProviderError(msg, status_code=422, error_code="AI_KEY_INVALID")
        if code == 429:
            return AIProviderError(
                "Gemini API quota exceeded or rate limit reached for available models.",
                status_code=429,
                error_code="AI_QUOTA_EXCEEDED",
            )
        if code in (400, 403, 404):
            msg = (
                "No compatible Gemini model is currently available for this key."
                if context == "verify"
                else "No compatible Gemini model is available for this key."
            )
            return AIProviderError(msg, status_code=502, error_code="AI_MODEL_UNAVAILABLE")
    msg = (
        "Unable to verify Gemini API key with Google AI provider."
        if context == "verify"
        else "Unable to complete AI security analysis."
    )
    return AIProviderError(msg, status_code=502, error_code="AI_PROVIDER_ERROR")


def discover_supported_gemini_models(
    client: Any,
    *,
    exclude: set[str] | None = None,
    limit: int = 25,
    raise_on_auth_error: bool = False,
) -> list[str]:
    """Query Gemini Models.list() to discover generateContent-capable text models."""
    excluded = exclude or set()
    discovered: list[str] = []
    seen: set[str] = set()
    try:
        list_fn = getattr(client.models, "list", None)
        if not callable(list_fn):
            return []
        pager = list_fn()
    except genai_errors.APIError as exc:
        if raise_on_auth_error and (
            getattr(exc, "code", None) in (400, 401, 403) or is_key_level_gemini_error(exc)
        ):
            exc._sentinel_key_auth_error = True  # type: ignore[attr-defined]
            raise
        return []
    except Exception:
        return []

    for idx, model in enumerate(pager):
        if idx >= 200:
            break
        raw_name = str(getattr(model, "name", "") or "")
        short_name = raw_name.removeprefix("models/").strip()
        lower = short_name.lower()
        if not short_name or short_name in excluded or short_name in seen or "gemini" not in lower:
            continue
        if any(skip in lower for skip in _NON_TEXT_MODEL_KEYWORDS):
            continue
        actions = (
            getattr(model, "supported_actions", None)
            or getattr(model, "supported_generation_methods", None)
            or []
        )
        if actions and "generateContent" not in actions:
            continue
        seen.add(short_name)
        discovered.append(short_name)

    discovered.sort(key=_model_sort_key)
    return discovered[:limit]


def list_key_model_candidates(
    client: Any,
    *,
    preferred_model: str | None = None,
    limit: int = 15,
) -> list[str]:
    """Discover available Gemini models for a key, falling back to static candidates."""
    discovered = discover_supported_gemini_models(
        client,
        limit=25,
        raise_on_auth_error=True,
    )
    if discovered:
        ordered: list[str] = []
        if not is_auto_model_setting(preferred_model):
            assert preferred_model is not None
            pref = preferred_model.strip()
            if pref in discovered:
                ordered.append(pref)
        for name in discovered:
            if name not in ordered:
                ordered.append(name)
        return ordered[:limit]
    return build_gemini_model_candidates(preferred_model)
