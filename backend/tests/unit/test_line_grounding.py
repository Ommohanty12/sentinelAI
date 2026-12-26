from app.schemas.scan import SecurityFinding, SeverityLevel
from app.services.line_grounding import ground_github_diff_findings, ground_sandbox_findings


def _finding(
    *, file_path: str, line_start: int | None, line_end: int | None, evidence: str
) -> SecurityFinding:
    return SecurityFinding(
        category="SQL Injection",
        severity=SeverityLevel.CRITICAL,
        title="SQL Injection via string formatting",
        file_path=file_path,
        line_start=line_start,
        line_end=line_end,
        description="User input is interpolated directly into SQL execution.",
        evidence=evidence,
        recommendation="Use parameterized queries.",
        confidence=0.92,
    )


def test_sandbox_grounding_rejects_hallucinated_file_and_nulls_oob_lines() -> None:
    code = (
        "def get_user(username):\n"
        "    query = f\"SELECT * FROM users WHERE username='{username}'\"\n"
        "    return db.execute(query)\n"
    )
    findings = [
        _finding(
            file_path="other_invented_file.py",
            line_start=2,
            line_end=2,
            evidence='query = f"SELECT * FROM users',
        ),
        _finding(
            file_path="sandbox.py",
            line_start=99,
            line_end=105,
            evidence='query = f"SELECT * FROM users',
        ),
    ]

    grounded = ground_sandbox_findings(findings, virtual_path="sandbox.py", code=code)
    assert len(grounded) == 1
    assert grounded[0].file_path == "sandbox.py"
    assert grounded[0].line_start is None
    assert grounded[0].line_end is None


def test_github_diff_grounding_enforces_diff_hunk_lines() -> None:
    findings = [
        _finding(
            file_path="app/auth.py",
            line_start=42,
            line_end=43,
            evidence="cursor.execute(f'SELECT * FROM t WHERE id={uid}')",
        ),
        _finding(
            file_path="app/unmodified.py",
            line_start=10,
            line_end=10,
            evidence="something else",
        ),
    ]
    grounded = ground_github_diff_findings(
        findings,
        valid_lines_by_file={"app/auth.py": {41, 42, 43, 44}},
        diff_text_by_file={"app/auth.py": "cursor.execute(f'SELECT * FROM t WHERE id={uid}')"},
    )
    assert len(grounded) == 1
    assert grounded[0].file_path == "app/auth.py"
    assert grounded[0].line_start == 42
