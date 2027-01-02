import re

from app.core.logging import redact_secrets
from app.schemas.scan import SecurityFinding, SecurityScanResponse

_ASSIGNMENT_SECRET_RE = re.compile(
    r"""(?ix)
    (?:api_?key|secret|token|password|passwd|private_key|auth_?key|access_key)
    \s*[:=]\s*
    (["'])([A-Za-z0-9_\-./+=]{10,})\1
    """
)

_PLACEHOLDER_MARKERS = ("example", "changeme", "your_", "placeholder", "dummy", "xxxx", "****")


def extract_input_secrets(raw_input: str) -> set[str]:
    """Extract literal secrets present in submitted code so outputs never echo them verbatim."""
    secrets: set[str] = set()
    for match in _ASSIGNMENT_SECRET_RE.finditer(raw_input):
        candidate = match.group(2).strip()
        lowered = candidate.lower()
        if any(marker in lowered for marker in _PLACEHOLDER_MARKERS) and len(candidate) < 20:
            continue
        secrets.add(candidate)
    return secrets


def redact_with_input_secrets(text: str, input_secrets: set[str]) -> str:
    """Scrub standard credential patterns and any literal secret found in original input."""
    sanitized = redact_secrets(text)
    for secret in sorted(input_secrets, key=len, reverse=True):
        if secret in sanitized:
            prefix = secret[:4] if len(secret) >= 8 else ""
            mask = f"{prefix}****[REDACTED]" if prefix else "[REDACTED_SECRET]"
            sanitized = sanitized.replace(secret, mask)
    return sanitized


def redact_scan_response(
    response: SecurityScanResponse,
    raw_input: str,
) -> SecurityScanResponse:
    """Apply input-aware secret redaction across summary and every finding field."""
    input_secrets = extract_input_secrets(raw_input)
    redacted_findings: list[SecurityFinding] = []
    for finding in response.findings:
        redacted_fix = (
            redact_with_input_secrets(finding.suggested_fix_code, input_secrets)
            if finding.suggested_fix_code
            else None
        )
        redacted_findings.append(
            finding.model_copy(
                update={
                    "description": redact_with_input_secrets(finding.description, input_secrets),
                    "evidence": redact_with_input_secrets(finding.evidence, input_secrets),
                    "recommendation": redact_with_input_secrets(
                        finding.recommendation, input_secrets
                    ),
                    "suggested_fix_code": redacted_fix,
                }
            )
        )
    return response.model_copy(
        update={
            "summary": redact_with_input_secrets(response.summary, input_secrets),
            "findings": redacted_findings,
            "total_findings": len(redacted_findings),
        }
    )
