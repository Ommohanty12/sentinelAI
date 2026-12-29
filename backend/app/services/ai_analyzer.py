import asyncio
import hashlib
import json
import logging
from typing import Any

from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.exceptions import AIProviderError
from app.schemas.scan import SecurityFinding, SecurityScanResponse
from app.services.ai_models import (
    build_gemini_model_candidates,
    discover_supported_gemini_models,
)
from app.services.line_grounding import (
    ground_github_diff_findings,
    ground_sandbox_findings,
)
from app.services.prompts import (
    SECURITY_SYSTEM_INSTRUCTION,
    build_pr_diff_user_prompt,
    build_sandbox_user_prompt,
    build_system_instruction,
)
from app.services.secret_redactor import redact_scan_response

logger = logging.getLogger(__name__)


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
    if isinstance(exc, AIProviderError):
        return exc
    if isinstance(exc, TimeoutError | asyncio.TimeoutError):
        return AIProviderError(
            "AI security analysis timed out. Please retry.",
            status_code=504,
            error_code="AI_TIMEOUT",
        )
    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", None)
        if code in (400, 401, 403):
            return AIProviderError(
                "Your Gemini API key is invalid or unauthorized.",
                status_code=422,
                error_code="AI_KEY_INVALID",
            )
        if code == 404:
            return AIProviderError(
                "Configured Gemini model is unavailable.",
                status_code=502,
                error_code="AI_MODEL_UNAVAILABLE",
            )
        if code == 429:
            return AIProviderError(
                "Gemini API quota exceeded or rate limit reached.",
                status_code=429,
                error_code="AI_QUOTA_EXCEEDED",
            )
    if isinstance(exc, ValidationError | json.JSONDecodeError):
        return AIProviderError(
            "AI returned an invalid structured response.",
            status_code=502,
            error_code="AI_INVALID_RESPONSE",
        )
    return AIProviderError(
        "Unable to complete AI security analysis.",
        status_code=502,
        error_code="AI_PROVIDER_ERROR",
    )


class SecurityAnalysisService:
    """Shared AI security engine used by both Sandbox scans and GitHub PR scans."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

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
        client = genai.Client(api_key=plaintext_api_key)
        response = client.models.generate_content(
            model=model_name or self._settings.GEMINI_MODEL,
            contents=user_prompt,
            config=genai_types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=SecurityScanResponse,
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

    async def _call_and_validate(
        self,
        *,
        plaintext_api_key: str,
        user_prompt: str,
        system_instruction: str = SECURITY_SYSTEM_INSTRUCTION,
    ) -> SecurityScanResponse:
        candidates = build_gemini_model_candidates(self._settings.GEMINI_MODEL)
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
                    if idx > 0:
                        invoke_kwargs["model_name"] = model_name
                    raw_json = await asyncio.wait_for(
                        asyncio.to_thread(self._invoke_gemini_sync, **invoke_kwargs),
                        timeout=45.0,
                    )
                    return SecurityScanResponse.model_validate_json(raw_json)
                except (ValidationError, json.JSONDecodeError) as exc:
                    last_exc = exc
                    logger.warning("Gemini structured output invalid on attempt %d", attempt)
                    continue
                except genai_errors.APIError as exc:
                    if getattr(exc, "code", None) == 404:
                        logger.warning(
                            "Gemini model '%s' returned 404 during analysis; trying fallback",
                            model_name,
                        )
                        last_exc = exc
                        model_unavailable = True
                        if idx == len(queue) - 1 and not discovered_checked:
                            discovered_checked = True
                            discovered = await asyncio.to_thread(
                                discover_supported_gemini_models,
                                genai.Client(api_key=plaintext_api_key),
                                exclude=tried,
                            )
                            queue.extend(discovered)
                        break
                    raise _map_analysis_error(exc) from exc
                except Exception as exc:
                    raise _map_analysis_error(exc) from exc

            if not model_unavailable:
                break
            idx += 1

        assert last_exc is not None
        raise _map_analysis_error(last_exc) from last_exc

    async def analyze_sandbox(
        self,
        *,
        plaintext_api_key: str,
        language: str,
        virtual_path: str,
        code: str,
    ) -> tuple[SecurityScanResponse, list[dict[str, Any]]]:
        prompt = build_sandbox_user_prompt(
            language=language,
            virtual_path=virtual_path,
            code=code,
        )
        validated = await self._call_and_validate(
            plaintext_api_key=plaintext_api_key,
            user_prompt=prompt,
        )
        grounded_findings = ground_sandbox_findings(
            validated.findings,
            virtual_path=virtual_path,
            code=code,
        )
        reconciled = SecurityScanResponse(
            summary=validated.summary,
            findings=grounded_findings,
            total_findings=len(grounded_findings),
            scan_status="completed",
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
    ) -> tuple[SecurityScanResponse, list[dict[str, Any]]]:
        prompt = build_pr_diff_user_prompt(
            repo_full_name=repo_full_name,
            pr_number=pr_number,
            annotated_diff=annotated_diff,
        )
        system_instruction = build_system_instruction(review_mode)
        validated = await self._call_and_validate(
            plaintext_api_key=plaintext_api_key,
            user_prompt=prompt,
            system_instruction=system_instruction,
        )
        grounded_findings = ground_github_diff_findings(
            validated.findings,
            valid_lines_by_file=valid_lines_by_file,
            diff_text_by_file=diff_text_by_file,
        )
        reconciled = SecurityScanResponse(
            summary=validated.summary,
            findings=grounded_findings,
            total_findings=len(grounded_findings),
            scan_status="partial" if is_partial else "completed",
            tokens_saved=max(0, tokens_saved),
        )
        redacted = redact_scan_response(reconciled, raw_diff_text)
        fingerprints = [
            {"finding": f, "fingerprint": compute_finding_fingerprint(f)} for f in redacted.findings
        ]
        return redacted, fingerprints
