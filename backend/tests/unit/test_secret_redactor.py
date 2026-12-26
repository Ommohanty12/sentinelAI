from app.schemas.scan import SecurityFinding, SecurityScanResponse, SeverityLevel
from app.services.secret_redactor import redact_scan_response


def test_redacts_input_extracted_secrets_from_ai_output() -> None:
    raw_code = 'API_KEY = "my_super_secret_custom_token_987654"\n'
    response = SecurityScanResponse(
        summary='Detected secret "my_super_secret_custom_token_987654" in code.',
        findings=[
            SecurityFinding(
                category="Hardcoded Credentials",
                severity=SeverityLevel.HIGH,
                title="Hardcoded API Key",
                file_path="sandbox.py",
                line_start=1,
                line_end=1,
                description="Found literal key my_super_secret_custom_token_987654 in source.",
                evidence='API_KEY = "my_super_secret_custom_token_987654"',
                recommendation="Move secrets to environment variables.",
                confidence=0.98,
            )
        ],
        total_findings=1,
    )

    redacted = redact_scan_response(response, raw_code)
    assert "my_super_secret_custom_token_987654" not in redacted.summary
    assert "my_super_secret_custom_token_987654" not in redacted.findings[0].evidence
    assert "my_super_secret_custom_token_987654" not in redacted.findings[0].description
    assert "****[REDACTED]" in redacted.findings[0].evidence
