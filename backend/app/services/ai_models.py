from typing import Any

FALLBACK_GEMINI_MODELS: tuple[str, ...] = (
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
)


def build_gemini_model_candidates(primary_model: str) -> list[str]:
    """Return deduplicated ordered Gemini model names starting with primary_model."""
    seen: set[str] = set()
    candidates: list[str] = []
    for raw in (primary_model, *FALLBACK_GEMINI_MODELS):
        name = raw.strip()
        if name and name not in seen:
            seen.add(name)
            candidates.append(name)
    return candidates


def discover_supported_gemini_models(
    client: Any,
    *,
    exclude: set[str] | None = None,
    limit: int = 3,
) -> list[str]:
    """Query Gemini Models.list() to discover generateContent-capable models on 404."""
    excluded = exclude or set()
    discovered: list[str] = []
    try:
        pager = client.models.list()
    except Exception:
        return []

    for idx, model in enumerate(pager):
        if idx >= 100:
            break
        raw_name = str(getattr(model, "name", "") or "")
        short_name = raw_name.removeprefix("models/").strip()
        if not short_name or short_name in excluded or "gemini" not in short_name.lower():
            continue
        if any(skip in short_name.lower() for skip in ("embedding", "imagen", "veo", "tts", "aqa")):
            continue
        actions = getattr(model, "supported_actions", None) or []
        if actions and "generateContent" not in actions:
            continue
        discovered.append(short_name)

    discovered.sort(key=lambda name: (0 if "flash" in name.lower() else 1, name))
    return discovered[:limit]
