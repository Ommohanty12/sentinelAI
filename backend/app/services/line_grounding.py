import logging

from app.schemas.scan import SecurityFinding

logger = logging.getLogger(__name__)


def _normalize_path(path: str) -> str:
    return path.strip().lstrip("./").replace("\\", "/")


def _evidence_appears_in_source(evidence: str, source_text: str) -> bool:
    cleaned = evidence.strip()
    if not cleaned:
        return False
    # Check meaningful non-empty lines of evidence against source text
    lines = [line.strip() for line in cleaned.splitlines() if len(line.strip()) >= 6]
    if not lines:
        return cleaned in source_text
    return any(line in source_text for line in lines)


def ground_sandbox_findings(
    findings: list[SecurityFinding],
    *,
    virtual_path: str,
    code: str,
) -> list[SecurityFinding]:
    """Validate sandbox findings against 1..N snippet lines and submitted code text."""
    total_lines = max(1, len(code.splitlines()))
    valid_lines = set(range(1, total_lines + 1))
    normalized_virtual = _normalize_path(virtual_path)
    grounded: list[SecurityFinding] = []

    for finding in findings:
        norm_path = _normalize_path(finding.file_path)
        if norm_path != normalized_virtual and norm_path not in ("sandbox", "snippet", "input"):
            logger.warning("Dropping sandbox finding with ungrounded file_path=%s", norm_path)
            continue

        line_start = finding.line_start
        line_end = finding.line_end
        lines_valid = (
            line_start is not None
            and line_start in valid_lines
            and (line_end is None or line_end in valid_lines)
        )

        if not lines_valid:
            if not _evidence_appears_in_source(finding.evidence, code):
                logger.warning("Dropping sandbox finding with ungrounded lines and evidence")
                continue
            line_start = None
            line_end = None

        grounded.append(
            finding.model_copy(
                update={
                    "file_path": normalized_virtual,
                    "line_start": line_start,
                    "line_end": line_end,
                }
            )
        )
    return grounded


def ground_github_diff_findings(
    findings: list[SecurityFinding],
    *,
    valid_lines_by_file: dict[str, set[int]],
    diff_text_by_file: dict[str, str],
) -> list[SecurityFinding]:
    """Validate GitHub PR findings strictly against parsed diff hunks and new-file line maps."""
    normalized_map = {_normalize_path(k): v for k, v in valid_lines_by_file.items()}
    normalized_diffs = {_normalize_path(k): v for k, v in diff_text_by_file.items()}
    grounded: list[SecurityFinding] = []

    for finding in findings:
        norm_path = _normalize_path(finding.file_path)
        if norm_path not in normalized_map:
            logger.warning("Dropping PR finding with ungrounded file_path=%s", norm_path)
            continue

        allowed_lines = normalized_map[norm_path]
        file_diff_text = normalized_diffs.get(norm_path, "")
        line_start = finding.line_start
        line_end = finding.line_end

        lines_valid = (
            line_start is not None
            and line_start in allowed_lines
            and (line_end is None or line_end in allowed_lines)
        )

        if not lines_valid:
            if not _evidence_appears_in_source(finding.evidence, file_diff_text):
                logger.warning(
                    "Dropping PR finding on %s with ungrounded lines and evidence", norm_path
                )
                continue
            line_start = None
            line_end = None

        grounded.append(
            finding.model_copy(
                update={
                    "file_path": norm_path,
                    "line_start": line_start,
                    "line_end": line_end,
                }
            )
        )
    return grounded
