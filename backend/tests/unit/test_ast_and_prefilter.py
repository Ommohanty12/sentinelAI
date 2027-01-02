import json

from app.services.static_prefilter import run_static_prefilter_on_pr_diff

from app.services.ai_analyzer import parse_and_critique_review_output
from app.services.ast_context import build_ast_context_section, extract_enclosing_context


def test_python_ast_extracts_full_enclosing_function() -> None:
    source = (
        "def helper():\n"
        "    return 1\n\n"
        "def process_order(cursor, order_id: str):\n"
        "    prefix = 'ORD'\n"
        "    sql = f\"SELECT * FROM orders WHERE id = '{order_id}'\"\n"
        "    cursor.execute(sql)\n"
        "    return prefix\n"
    )
    scopes = extract_enclosing_context(
        file_path="app/orders.py",
        source_code=source,
        changed_lines={6},
    )
    assert len(scopes) == 1
    assert scopes[0].name == "def process_order"
    assert "[L4] def process_order" in scopes[0].snippet
    assert "[L7]     cursor.execute(sql)" in scopes[0].snippet

    section = build_ast_context_section(
        file_contents={"app/orders.py": source},
        valid_lines_by_file={"app/orders.py": {6}},
    )
    assert "ENCLOSING CONTEXT: app/orders.py (def process_order" in section


def test_static_prefilter_catches_sqli_secrets_and_eval_without_false_positives() -> None:
    diff = (
        "=== FILE: app/vuln.py ===\n"
        "@@ -1,1 +1,5 @@\n"
        '[L1] +API_KEY = "AIzaSyDummyKeyValue1234567890abcd"\n'
        "[L2] +q = f\"SELECT * FROM users WHERE name = '{name}'\"\n"
        "[L3] +result = eval(user_expr)\n"
        '[L4] +cursor.execute("SELECT * FROM users WHERE name = %s", (name,))\n'
    )
    res = run_static_prefilter_on_pr_diff(diff)
    categories = {f.category for f in res.findings}
    lines = {f.line_start for f in res.findings}
    assert "Hardcoded Credentials" in categories
    assert "SQL Injection" in categories
    assert "Command Injection" in categories
    assert 4 not in lines


def test_two_stage_critique_drops_low_confidence_and_stylistic_nitpicks() -> None:
    raw = json.dumps(
        {
            "summary": "Found one real SQL injection issue.",
            "findings": [
                {
                    "file_path": "app/db.py",
                    "line_number": 12,
                    "severity": "Critical",
                    "category": "SQL Injection",
                    "issue_summary": "User input is interpolated directly into SQL query.",
                    "suggested_fix_code": (
                        'cursor.execute("SELECT * FROM users WHERE id = %s", (uid,))'
                    ),
                    "confidence_score": 0.94,
                },
                {
                    "file_path": "app/db.py",
                    "line_number": 4,
                    "severity": "Low",
                    "category": "Logic Bug",
                    "issue_summary": "Uncertain edge case in helper.",
                    "suggested_fix_code": None,
                    "confidence_score": 0.65,
                },
                {
                    "file_path": "app/db.py",
                    "line_number": 2,
                    "severity": "Info",
                    "category": "Other",
                    "issue_summary": "Missing docstring and stylistic whitespace formatting issue.",
                    "suggested_fix_code": None,
                    "confidence_score": 0.95,
                },
            ],
        }
    )
    res = parse_and_critique_review_output(raw)
    assert res.total_findings == 1
    assert res.findings[0].category == "SQL Injection"
    assert res.findings[0].suggested_fix_code == (
        'cursor.execute("SELECT * FROM users WHERE id = %s", (uid,))'
    )
