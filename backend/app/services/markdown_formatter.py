from app.schemas.scan import SecurityFinding, SecurityScanResponse

REVIEW_MARKER_PREFIX = "<!-- sentinelai-review sha:"


def build_review_marker(head_sha: str) -> str:
    return f"{REVIEW_MARKER_PREFIX}{head_sha} -->"


def _escape_md_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


def format_pr_review_markdown(
    response: SecurityScanResponse,
    *,
    head_sha: str,
) -> str:
    """Format validated AI findings into readable Markdown without exposing secrets."""
    marker = build_review_marker(head_sha)
    lines: list[str] = [
        marker,
        "## SentinelAI Security Review",
        "",
        "### Summary",
        "",
    ]

    if response.scan_status == "partial":
        lines.append(
            "> **Partial Scan Notice:** Some files in this pull request were skipped or "
            "truncated due to size limits or missing diffs. Do not treat this review as "
            "a complete scan of the entire diff."
        )
        lines.append("")

    lines.append(response.summary)
    lines.append("")

    if not response.findings:
        status_note = (
            "No security vulnerabilities were detected in the scanned changes."
            if response.scan_status == "completed"
            else "No security vulnerabilities were detected in the partially scanned changes."
        )
        lines.extend(
            [
                status_note,
                "",
                "---",
                f"Automated security review by SentinelAI (`{head_sha[:7]}`).",
            ]
        )
        return "\n".join(lines)

    lines.extend(
        [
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

    lines.extend(["", "### Security Findings", ""])
    for idx, finding in enumerate(response.findings, start=1):
        lines.extend(_format_finding_block(idx, finding))

    lines.extend(
        [
            "---",
            f"Automated security review by SentinelAI (`{head_sha[:7]}`).",
        ]
    )
    return "\n".join(lines)


def _format_finding_block(idx: int, finding: SecurityFinding) -> list[str]:
    loc = f"`{finding.file_path}`"
    if finding.line_start is not None:
        loc = f"`{finding.file_path}:{finding.line_start}`"
    return [
        f"#### {idx}. [{finding.severity.value}] {finding.title}",
        "",
        f"**Category:** {finding.category} · **Location:** {loc} · "
        f"**Confidence:** {finding.confidence:.0%}",
        "",
        "**Description:**",
        finding.description,
        "",
        "**Evidence:**",
        "```text",
        finding.evidence,
        "```",
        "",
        "**Recommendation:**",
        finding.recommendation,
        "",
    ]
