import pytest
from pydantic import ValidationError

from app.schemas.scan import SecurityFinding, SecurityScanResponse, SeverityLevel


def test_finding_sanitizes_inverted_and_orphaned_line_numbers() -> None:
    inverted = SecurityFinding(
        category="SQL Injection",
        severity=SeverityLevel.CRITICAL,
        title="Unsafe SQL query",
        file_path="sandbox.py",
        line_start=12,
        line_end=5,
        description="User input concatenated directly into SQL query.",
        evidence='query = f"SELECT * FROM users WHERE u={x}"',
        recommendation="Use parameterized SQL queries instead.",
        confidence=0.95,
    )
    assert inverted.line_start == 12
    assert inverted.line_end == 12

    orphan = SecurityFinding(
        category="SQL Injection",
        severity=SeverityLevel.HIGH,
        title="Unsafe SQL query",
        file_path="sandbox.py",
        line_start=None,
        line_end=9,
        description="User input concatenated directly into SQL query.",
        evidence='query = f"SELECT * FROM users WHERE u={x}"',
        recommendation="Use parameterized SQL queries instead.",
        confidence=0.8,
    )
    assert orphan.line_start is None
    assert orphan.line_end is None


def test_scan_response_reconciles_total_findings_and_rejects_bad_confidence() -> None:
    finding = SecurityFinding(
        category="Hardcoded Credentials",
        severity=SeverityLevel.HIGH,
        title="Hardcoded API key",
        file_path="sandbox.py",
        line_start=1,
        line_end=1,
        description="Hardcoded secret key found in source code.",
        evidence='API_KEY = "sk_live_****"',
        recommendation="Load secrets from environment variables.",
        confidence=0.9,
    )
    resp = SecurityScanResponse(
        summary="One high severity issue detected.",
        findings=[finding],
        total_findings=99,
    )
    assert resp.total_findings == 1

    with pytest.raises(ValidationError):
        SecurityFinding(
            category="SQL Injection",
            severity=SeverityLevel.HIGH,
            title="Bad confidence",
            file_path="sandbox.py",
            description="Description long enough to validate.",
            evidence="evidence",
            recommendation="Recommendation long enough to validate.",
            confidence=1.5,
        )
