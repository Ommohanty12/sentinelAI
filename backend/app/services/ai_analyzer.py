import asyncio
import hashlib
import json
import logging
import re
from typing import Any

from google import genai
from google.genai import types as genai_types
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.exceptions import AIProviderError
from app.schemas.scan import (
    LLMReviewFinding,
    LLMReviewResponse,
    SecurityFinding,
    SecurityScanResponse,
)
from app.services.ai_models import (
    build_gemini_model_candidates,
    cache_gemini_model,
    discover_supported_gemini_models,
    get_cached_gemini_model,
    is_auto_model_setting,
    is_key_level_gemini_error,
    is_recoverable_model_error,
    map_gemini_provider_error,
    pick_best_gemini_error,
    resolve_default_gemini_model,
)
from app.services.ast_context import build_ast_context_section
from app.services.line_grounding import (
    ground_github_diff_findings,
    ground_sandbox_findings,
)
from app.services.llm_gateway import (
    AIProviderName,
    UnifiedLLMGateway,
    normalize_provider,
)
from app.services.prompts import (
    SECURITY_SYSTEM_INSTRUCTION,
    build_pr_diff_user_prompt,
    build_sandbox_user_prompt,
    build_system_instruction,
)
from app.services.secret_redactor import redact_scan_response
from app.services.static_prefilter import (
    run_static_prefilter_on_pr_diff,
    run_static_prefilter_on_snippet,
)

logger = logging.getLogger(__name__)

MIN_CRITIQUE_CONFIDENCE = 0.80

_STYLISTIC_NITPICK_RE = re.compile(
    r"(?i)\b(?:"
    r"stylistic|formatting|whitespace|indentation|line length|naming convention|"
    r"camel\s?case|snake\s?case|missing docstring|add a docstring|missing comment|"
    r"import order|unused import|pep\s?8|prettier|eslint style|nitpick"
    r")\b"
)

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)


def compute_finding_fingerprint(finding: SecurityFinding) -> str:
    """Compute deterministic SHA-256 fingerprint for PR rescan deduplication."""
    bucket = (finding.line_start // 5) * 5 if finding.line_start is not None else "none"
    raw = (
        f"{finding.category.strip().lower()}|"
        f"{finding.file_path.strip()}|"
        f"{bucket}|"
        f"{finding.title.strip().lower()}"
    )
    return hashlib.sha256(raw.encode()).hexdigest()


def _map_analysis_error(exc: Exception) -> AIProviderError:
    if isinstance(exc, ValidationError | json.JSONDecodeError):
        return AIProviderError(
            "AI returned an invalid structured response.",
            status_code=502,
            error_code="AI_INVALID_RESPONSE",
        )
    return map_gemini_provider_error(exc, context="analysis")


def _extract_json_payload(raw_text: str) -> str:
    stripped = raw_text.strip()
    if stripped.startswith("{"):
        return stripped
    fence = _JSON_FENCE_RE.search(stripped)
    if fence:
        return fence.group(1).strip()
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start != -1 and end > start:
        return stripped[start : end + 1]
    return stripped


def _extract_line_evidence(source_text: str, line_number: int | None) -> str:
    if line_number is not None:
        marker = f"[L{line_number}]"
        for line in source_text.splitlines():
            if line.startswith(marker):
                return line[len(marker) :].strip()[:240] or marker
    return "See referenced source line."


def _convert_llm_finding(
    item: LLMReviewFinding,
    *,
    diff_text_by_file: dict[str, str],
) -> SecurityFinding:
    summary_text = item.issue_summary.strip()
    title = (item.title or summary_text.split(".")[0]).strip()[:155]
    if len(title) < 3:
        title = f"{item.category} issue"
    evidence = (
        item.evidence.strip()
        if item.evidence and item.evidence.strip()
        else _extract_line_evidence(
            diff_text_by_file.get(item.file_path, ""),
            item.line_number,
        )
    )
    recommendation = (
        f"Apply the suggested fix or remediate the {item.category.lower()} issue: {summary_text}"
    )[:2000]
    fix_code = (
        item.suggested_fix_code.rstrip("\n")
        if item.suggested_fix_code and item.suggested_fix_code.strip()
        else None
    )
    return SecurityFinding(
        category=item.category.strip(),
        severity=item.severity,
        title=title,
        file_path=item.file_path.strip(),
        line_start=item.line_number,
        line_end=item.line_number,
        description=summary_text if len(summary_text) >= 10 else f"{summary_text} (verified).",
        evidence=evidence[:1000] or "Referenced code line.",
        recommendation=recommendation if len(recommendation) >= 10 else "Review and remediate.",
        suggested_fix_code=fix_code,
        confidence=item.confidence_score,
    )


def parse_and_critique_review_output(
    raw_json: str,
    *,
    diff_text_by_file: dict[str, str] | None = None,
    min_confidence: float = MIN_CRITIQUE_CONFIDENCE,
) -> SecurityScanResponse:
    """Parse either stage-1 LLMReviewResponse or SecurityScanResponse and apply Stage 2 critique."""
    cleaned_json = _extract_json_payload(raw_json)
    data = json.loads(cleaned_json)
    if not isinstance(data, dict):
        raise ValueError("LLM response must be a JSON object")

    findings_raw = data.get("findings")
    if isinstance(findings_raw, list) and findings_raw and "issue_summary" in findings_raw[0]:
        parsed_llm = LLMReviewResponse.model_validate(data)
        converted = [
            _convert_llm_finding(item, diff_text_by_file=diff_text_by_file or {})
            for item in parsed_llm.findings
        ]
        response = SecurityScanResponse(
            summary=parsed_llm.summary,
            findings=converted,
            total_findings=len(converted),
        )
    elif "total_findings" not in data and isinstance(findings_raw, list):
        # Accept LLMReviewResponse even with empty findings list
        parsed_llm = LLMReviewResponse.model_validate(data)
        converted = [
            _convert_llm_finding(item, diff_text_by_file=diff_text_by_file or {})
            for item in parsed_llm.findings
        ]
        response = SecurityScanResponse(
            summary=parsed_llm.summary,
            findings=converted,
            total_findings=len(converted),
        )
    else:
        response = SecurityScanResponse.model_validate(data)

    filtered: list[SecurityFinding] = []
    for finding in response.findings:
        if finding.confidence < min_confidence:
            logger.info(
                "Critique filter dropped low-confidence finding (%s: %.2f)",
                finding.title,
                finding.confidence,
            )
            continue
        combined_text = f"{finding.category} {finding.title} {finding.description}"
        if _STYLISTIC_NITPICK_RE.search(combined_text):
            logger.info("Critique filter dropped stylistic nitpick: %s", finding.title)
            continue
        filtered.append(finding)

    return response.model_copy(
        update={
            "findings": filtered,
            "total_findings": len(filtered),
        }
    )


def merge_prefilter_and_llm_findings(
    *,
    static_findings: list[SecurityFinding],
    llm_findings: list[SecurityFinding],
) -> list[SecurityFinding]:
    """Merge deterministic pre-filter hits with LLM findings without duplicating same location."""
    merged: list[SecurityFinding] = list(llm_findings)
    seen = {(f.file_path, f.line_start or 0, f.category.lower()) for f in llm_findings}
    for hit in static_findings:
        key = (hit.file_path, hit.line_start or 0, hit.category.lower())
        same_line = any(
            f.file_path == hit.file_path and (f.line_start or 0) == (hit.line_start or 0)
            for f in llm_findings
        )
        if key not in seen and not same_line:
            merged.append(hit)
            seen.add(key)
    return merged


class SecurityAnalysisService:
    """Shared multi-provider AI security & quality engine for Sandbox and GitHub PR scans."""

    def __init__(
        self,
        settings: Settings | None = None,
        gateway: UnifiedLLMGateway | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._gateway = gateway or UnifiedLLMGateway()

    def _invoke_gemini_sync(
        self,
        *,
        plaintext_api_key: str,
        user_prompt: str,
        temperature: float = 0.1,
        system_instruction: str = SECURITY_SYSTEM_INSTRUCTION,
        model_name: str | None = None,
    ) -> str:
        # Ephemeral per-request client guarantees complete user key isolation
        client = genai.Client(
            api_key=plaintext_api_key,
            http_options=genai_types.HttpOptions(timeout=25_000),
        )
        resolved_model = model_name or resolve_default_gemini_model(self._settings.GEMINI_MODEL)
        response = client.models.generate_content(
            model=resolved_model,
            contents=user_prompt,
            config=genai_types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=LLMReviewResponse,
                temperature=temperature,
            ),
        )
        text = getattr(response, "text", None)
        if not isinstance(text, str) or not text.strip():
            raise AIProviderError(
                "AI returned an empty response.",
                status_code=502,
                error_code="AI_INVALID_RESPONSE",
            )
        return text

    async def _call_and_validate_gemini(
        self,
        *,
        plaintext_api_key: str,
        user_prompt: str,
        system_instruction: str = SECURITY_SYSTEM_INSTRUCTION,
        diff_text_by_file: dict[str, str] | None = None,
    ) -> SecurityScanResponse:
        auto_mode = is_auto_model_setting(self._settings.GEMINI_MODEL)
        default_model = resolve_default_gemini_model(self._settings.GEMINI_MODEL)
        candidates = build_gemini_model_candidates(self._settings.GEMINI_MODEL)
        if auto_mode:
            cached_model = get_cached_gemini_model(plaintext_api_key)
            if cached_model:
                candidates = [cached_model, *[m for m in candidates if m != cached_model]]

        tried: set[str] = set()
        discovered_checked = False
        last_exc: Exception | None = None

        queue = list(candidates)
        idx = 0
        while idx < len(queue):
            model_name = queue[idx]
            tried.add(model_name)
            model_unavailable = False
            for attempt, temp in enumerate((0.1, 0.0), start=1):
                try:
                    invoke_kwargs: dict[str, Any] = {
                        "plaintext_api_key": plaintext_api_key,
                        "user_prompt": user_prompt,
                        "temperature": temp,
                        "system_instruction": system_instruction,
                    }
                    if idx > 0 or model_name != default_model:
                        invoke_kwargs["model_name"] = model_name
                    raw_json = await asyncio.wait_for(
                        asyncio.to_thread(self._invoke_gemini_sync, **invoke_kwargs),
                        timeout=35.0,
                    )
                    parsed = parse_and_critique_review_output(
                        raw_json,
                        diff_text_by_file=diff_text_by_file,
                    )
                    if auto_mode:
                        cache_gemini_model(plaintext_api_key, model_name)
                    return parsed.model_copy(
                        update={
                            "provider": "gemini",
                            "model_used": model_name,
                        }
                    )
                except (ValidationError, json.JSONDecodeError, ValueError) as exc:
                    last_exc = exc
                    logger.warning("Gemini structured output invalid on attempt %d", attempt)
                    continue
                except Exception as exc:
                    if is_key_level_gemini_error(exc):
                        raise _map_analysis_error(exc) from exc
                    if is_recoverable_model_error(exc):
                        logger.warning(
                            "Gemini model '%s' failed during analysis (%s); trying fallback",
                            model_name,
                            getattr(exc, "code", exc.__class__.__name__),
                        )
                        last_exc = pick_best_gemini_error(last_exc, exc)
                        model_unavailable = True
                        should_discover = (auto_mode and idx == 0) or idx == len(queue) - 1
                        if should_discover and not discovered_checked:
                            discovered_checked = True
                            discovered = await asyncio.to_thread(
                                discover_supported_gemini_models,
                                genai.Client(
                                    api_key=plaintext_api_key,
                                    http_options=genai_types.HttpOptions(timeout=10_000),
                                ),
                                exclude=tried,
                                limit=25,
                            )
                            if discovered:
                                discovered_set = set(discovered)
                                remaining = [m for m in queue[idx + 1 :] if m in discovered_set]
                                for m in discovered:
                                    if m not in tried and m not in remaining:
                                        remaining.append(m)
                                queue = [*queue[: idx + 1], *remaining]
                        break
                    raise _map_analysis_error(exc) from exc

            if not model_unavailable:
                break
            idx += 1

        assert last_exc is not None
        raise _map_analysis_error(last_exc) from last_exc

    async def _call_and_validate(
        self,
        *,
        provider: AIProviderName,
        plaintext_api_key: str,
        user_prompt: str,
        system_instruction: str = SECURITY_SYSTEM_INSTRUCTION,
        diff_text_by_file: dict[str, str] | None = None,
    ) -> SecurityScanResponse:
        if provider == "gemini":
            return await self._call_and_validate_gemini(
                plaintext_api_key=plaintext_api_key,
                user_prompt=user_prompt,
                system_instruction=system_instruction,
                diff_text_by_file=diff_text_by_file,
            )

        last_exc: Exception | None = None
        for attempt, temp in enumerate((0.1, 0.0), start=1):
            try:
                completion = await self._gateway.complete_structured_review(
                    provider=provider,
                    plaintext_key=plaintext_api_key,
                    system_instruction=system_instruction,
                    user_prompt=user_prompt,
                    temperature=temp,
                )
                parsed = parse_and_critique_review_output(
                    completion.raw_text,
                    diff_text_by_file=diff_text_by_file,
                )
                return parsed.model_copy(
                    update={
                        "provider": provider,
                        "model_used": completion.model_used,
                        "tokens_used": completion.tokens_used,
                    }
                )
            except (ValidationError, json.JSONDecodeError, ValueError) as exc:
                last_exc = exc
                logger.warning(
                    "Provider '%s' structured output invalid on attempt %d",
                    provider,
                    attempt,
                )
                continue
        assert last_exc is not None
        raise _map_analysis_error(last_exc) from last_exc

    async def analyze_sandbox(
        self,
        *,
        plaintext_api_key: str,
        language: str,
        virtual_path: str,
        code: str,
        provider: str = "gemini",
    ) -> tuple[SecurityScanResponse, list[dict[str, Any]]]:
        resolved_provider = normalize_provider(provider)
        static_res = run_static_prefilter_on_snippet(virtual_path=virtual_path, code=code)
        prompt = build_sandbox_user_prompt(
            language=language,
            virtual_path=virtual_path,
            code=code,
            static_hints=static_res.summary_hints,
        )
        validated = await self._call_and_validate(
            provider=resolved_provider,
            plaintext_api_key=plaintext_api_key,
            user_prompt=prompt,
        )
        merged_findings = merge_prefilter_and_llm_findings(
            static_findings=static_res.findings,
            llm_findings=validated.findings,
        )
        grounded_findings = ground_sandbox_findings(
            merged_findings,
            virtual_path=virtual_path,
            code=code,
        )
        reconciled = SecurityScanResponse(
            summary=validated.summary,
            findings=grounded_findings,
            total_findings=len(grounded_findings),
            scan_status="completed",
            provider=resolved_provider,
            model_used=validated.model_used,
            tokens_used=validated.tokens_used,
        )
        redacted = redact_scan_response(reconciled, code)
        fingerprints = [
            {"finding": f, "fingerprint": compute_finding_fingerprint(f)} for f in redacted.findings
        ]
        return redacted, fingerprints

    async def analyze_github_pr(
        self,
        *,
        plaintext_api_key: str,
        repo_full_name: str,
        pr_number: int,
        annotated_diff: str,
        raw_diff_text: str,
        valid_lines_by_file: dict[str, set[int]],
        diff_text_by_file: dict[str, str],
        is_partial: bool,
        tokens_saved: int = 0,
        review_mode: str = "balanced",
        provider: str = "gemini",
        file_contents: dict[str, str] | None = None,
    ) -> tuple[SecurityScanResponse, list[dict[str, Any]]]:
        resolved_provider = normalize_provider(provider)
        static_res = run_static_prefilter_on_pr_diff(annotated_diff)
        ast_context = build_ast_context_section(
            file_contents=file_contents or {},
            valid_lines_by_file=valid_lines_by_file,
        )
        prompt = build_pr_diff_user_prompt(
            repo_full_name=repo_full_name,
            pr_number=pr_number,
            annotated_diff=annotated_diff,
            ast_context=ast_context,
            static_hints=static_res.summary_hints,
        )
        system_instruction = build_system_instruction(review_mode)
        validated = await self._call_and_validate(
            provider=resolved_provider,
            plaintext_api_key=plaintext_api_key,
            user_prompt=prompt,
            system_instruction=system_instruction,
            diff_text_by_file=diff_text_by_file,
        )
        merged_findings = merge_prefilter_and_llm_findings(
            static_findings=static_res.findings,
            llm_findings=validated.findings,
        )
        grounded_findings = ground_github_diff_findings(
            merged_findings,
            valid_lines_by_file=valid_lines_by_file,
            diff_text_by_file=diff_text_by_file,
        )
        reconciled = SecurityScanResponse(
            summary=validated.summary,
            findings=grounded_findings,
            total_findings=len(grounded_findings),
            scan_status="partial" if is_partial else "completed",
            tokens_saved=max(0, tokens_saved),
            provider=resolved_provider,
            model_used=validated.model_used,
            tokens_used=validated.tokens_used,
        )
        redacted = redact_scan_response(reconciled, raw_diff_text)
        fingerprints = [
            {"finding": f, "fingerprint": compute_finding_fingerprint(f)} for f in redacted.findings
        ]
        return redacted, fingerprints
