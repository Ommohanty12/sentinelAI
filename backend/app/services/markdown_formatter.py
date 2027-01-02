from pathlib import PurePosixPath
from typing import Any

from app.schemas.scan import SecurityFinding, SecurityScanResponse

REVIEW_MARKER_PREFIX = "<!-- sentinelai-review sha:"

_EXT_TO_LANG: dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "jsx",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".java": "java",
    ".php": "php",
    ".go": "go",
    ".rb": "ruby",
}


def build_review_marker(head_sha: str) -> str:
    return f"{REVIEW_MARKER_PREFIX}{head_sha} -->"


def _escape_md_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


def classify_finding_group(category: str) -> str:
    lowered = category.lower()
    if any(
        token in lowered
        for token in (
            "edge case",
            "null",
            "boundary",
            "missing",
            "empty",
            "timeout",
            "pagination",
        )
    ):
        return "Missing Edge Cases"
    if any(
        token in lowered
        for token in ("logic", "bug", "race", "concurrency", "performance", "clean")
    ):
        return "Logic Bugs"
    return "Critical Security"


def format_inline_review_comment(finding: SecurityFinding) -> str:
    """Format an inline GitHub PR review comment with native one-click ```suggestion block."""
    group = classify_finding_group(finding.category)
    lines: list[str] = [
        f"**[{finding.severity.value}] {finding.title}**",
        "",
        f"**Type:** {group} ({finding.category}) · **Confidence:** {finding.confidence:.0%}",
        "",
        finding.description,
    ]
    if finding.suggested_fix_code and finding.suggested_fix_code.strip():
        lines.extend(
            [
                "",
                "Suggested fix (commit in one click):",
                "```suggestion",
                finding.suggested_fix_code.rstrip("\n"),
                "```",
            ]
        )
    else:
        lines.extend(["", f"**Recommendation:** {finding.recommendation}"])
    return "\n".join(lines)


def build_inline_review_comments(
    findings: list[SecurityFinding],
    valid_lines_by_file: dict[str, set[int]],
) -> tuple[list[dict[str, Any]], list[SecurityFinding]]:
    """Split findings into GitHub inline diff comments and fallback summary-only findings."""
    normalized_lines = {
        path.strip().lstrip("./").replace("\\", "/"): lines
        for path, lines in valid_lines_by_file.items()
    }
    inline_comments: list[dict[str, Any]] = []
    summary_only: list[SecurityFinding] = []

    for finding in findings:
        norm_path = finding.file_path.strip().lstrip("./").replace("\\", "/")
        allowed = normalized_lines.get(norm_path, set())
        if finding.line_start is not None and finding.line_start in allowed:
            comment: dict[str, Any] = {
                "path": norm_path,
                "line": finding.line_start,
                "side": "RIGHT",
                "body": format_inline_review_comment(finding),
            }
            inline_comments.append(comment)
        else:
            summary_only.append(finding)

    return inline_comments, summary_only


def format_pr_review_markdown(
    response: SecurityScanResponse,
    *,
    head_sha: str,
    inline_count: int = 0,
    unplaced_findings: list[SecurityFinding] | None = None,
) -> str:
    """Format a concise top-level PR review summary table and any non-inline findings."""
    marker = build_review_marker(head_sha)
    provider_label = response.provider.upper()
    model_note = f" (`{response.model_used}`)" if response.model_used else ""
    lines: list[str] = [
        marker,
        "## SentinelAI PR Security & Quality Review",
        "",
    ]

    if response.scan_status == "partial":
        lines.append(
            "> **Partial Scan Notice:** Some files in this pull request were skipped or "
            "truncated due to size limits or missing diffs."
        )
        lines.append("")

    lines.append(response.summary)
    lines.append("")

    if not response.findings:
        status_note = (
            "No security vulnerabilities were detected in the scanned changes."
            if response.scan_status == "completed"
            else "No issues detected in the partially scanned changes."
        )
        lines.extend(
            [
                status_note,
                "",
                "---",
                f"Automated review by SentinelAI · Provider: `{provider_label}`{model_note} · "
                f"Commit `{head_sha[:7]}`.",
            ]
        )
        return "\n".join(lines)

    group_counts: dict[str, int] = {
        "Critical Security": 0,
        "Logic Bugs": 0,
        "Missing Edge Cases": 0,
    }
    for finding in response.findings:
        group_counts[classify_finding_group(finding.category)] += 1

    lines.extend(
        [
            "### Findings Overview",
            "",
            "| Category Group | Count |",
            "|---|---|",
            f"| Critical Security | {group_counts['Critical Security']} |",
            f"| Logic Bugs | {group_counts['Logic Bugs']} |",
            f"| Missing Edge Cases | {group_counts['Missing Edge Cases']} |",
            "",
            "| Severity | Category | File | Line |",
            "|---|---|---|---|",
        ]
    )
    for finding in response.findings:
        line_label = str(finding.line_start) if finding.line_start is not None else "—"
        lines.append(
            f"| {_escape_md_cell(finding.severity.value)} | "
            f"{_escape_md_cell(finding.category)} | "
            f"`{_escape_md_cell(finding.file_path)}` | {line_label} |"
        )

    if inline_count > 0:
        lines.extend(
            [
                "",
                f"> Posted **{inline_count}** inline review comment(s) with one-click suggestions "
                "directly on the PR diff.",
            ]
        )

    details_to_render = unplaced_findings if unplaced_findings is not None else response.findings
    if details_to_render:
        lines.extend(["", "### Additional Findings", ""])
        for idx, finding in enumerate(details_to_render, start=1):
            lines.extend(_format_finding_block(idx, finding))

    lines.extend(
        [
            "---",
            f"Automated review by SentinelAI · Provider: `{provider_label}`{model_note} · "
            f"Commit `{head_sha[:7]}`.",
        ]
    )
    return "\n".join(lines)


def _format_finding_block(idx: int, finding: SecurityFinding) -> list[str]:
    loc = f"`{finding.file_path}`"
    if finding.line_start is not None:
        loc = f"`{finding.file_path}:{finding.line_start}`"
    ext = PurePosixPath(finding.file_path).suffix.lower()
    lang = _EXT_TO_LANG.get(ext, "text")
    block = [
        f"#### {idx}. [{finding.severity.value}] {finding.title}",
        "",
        f"**Category:** {finding.category} · **Location:** {loc} · "
        f"**Confidence:** {finding.confidence:.0%}",
        "",
        "**Description:**",
        finding.description,
        "",
        "**Evidence:**",
        f"```{lang}",
        finding.evidence,
        "```",
        "",
        "**Recommendation:**",
        finding.recommendation,
        "",
    ]
    if finding.suggested_fix_code and finding.suggested_fix_code.strip():
        block.extend(
            [
                "**Suggested Fix:**",
                f"```{lang}",
                finding.suggested_fix_code.rstrip("\n"),
                "```",
                "",
            ]
        )
    return block
