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
