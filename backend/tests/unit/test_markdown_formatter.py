from app.schemas.scan import SecurityFinding, SecurityScanResponse, SeverityLevel
from app.services.markdown_formatter import build_review_marker, format_pr_review_markdown


def test_markdown_distinguishes_partial_and_clean_scans_and_includes_marker() -> None:
    sha = "abcdef1234567890"
    clean_resp = SecurityScanResponse(
        summary="No vulnerabilities found.",
        findings=[],
        total_findings=0,
        scan_status="completed",
    )
    clean_md = format_pr_review_markdown(clean_resp, head_sha=sha)
    assert build_review_marker(sha) in clean_md
    assert "Partial Scan Notice" not in clean_md
    assert "No security vulnerabilities were detected in the scanned changes." in clean_md

    partial_resp = SecurityScanResponse(
        summary="Partial analysis completed.",
        findings=[
            SecurityFinding(
                category="SQL Injection",
                severity=SeverityLevel.CRITICAL,
                title="Unsafe query",
                file_path="app.py",
                line_start=12,
                line_end=12,
                description="Interpolated user input in SQL.",
                evidence="db.execute(f'SELECT {u}')",
                recommendation="Use parameterized SQL.",
                confidence=0.9,
            )
        ],
        total_findings=1,
        scan_status="partial",
    )
    partial_md = format_pr_review_markdown(partial_resp, head_sha=sha)
    assert "Partial Scan Notice" in partial_md
    assert "| Critical | SQL Injection | `app.py` | 12 |" in partial_md
