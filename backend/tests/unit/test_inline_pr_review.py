import hashlib
import hmac
import json
from typing import Any

from app.core.config import Settings
from app.schemas.scan import SecurityFinding, SecurityScanResponse, SeverityLevel
from app.services.markdown_formatter import (
    build_inline_review_comments,
    format_pr_review_markdown,
)
from app.services.webhook_service import WebhookService


def test_inline_comments_include_native_github_suggestion_blocks() -> None:
    finding = SecurityFinding(
        category="SQL Injection",
        severity=SeverityLevel.CRITICAL,
        title="SQL injection via f-string",
        file_path="app/users.py",
        line_start=12,
        line_end=12,
        description="Unsanitized input reaches SQL query.",
        evidence='cursor.execute(f"SELECT * FROM users WHERE id={uid}")',
        recommendation="Use parameterized query.",
        suggested_fix_code='cursor.execute("SELECT * FROM users WHERE id=%s", (uid,))',
        confidence=0.95,
    )
    inline, unplaced = build_inline_review_comments([finding], {"app/users.py": {11, 12, 13}})
    assert len(inline) == 1
    assert len(unplaced) == 0
    assert inline[0]["path"] == "app/users.py"
    assert inline[0]["line"] == 12
    assert inline[0]["side"] == "RIGHT"
    assert "```suggestion" in inline[0]["body"]
    assert 'cursor.execute("SELECT * FROM users WHERE id=%s", (uid,))' in inline[0]["body"]

    summary_md = format_pr_review_markdown(
        SecurityScanResponse(
            summary="Detected 1 critical SQL injection.",
            findings=[finding],
            total_findings=1,
            provider="anthropic",
            model_used="anthropic/claude-sonnet-4-5",
        ),
        head_sha="abcdef1234567",
        inline_count=len(inline),
        unplaced_findings=unplaced,
    )
    assert "| Critical Security | 1 |" in summary_md
    assert "| Logic Bugs | 0 |" in summary_md
    assert "| Missing Edge Cases | 0 |" in summary_md


def test_webhook_records_dismissed_comment_feedback() -> None:
    dismissed_ids: list[int] = []

    class _FakeWebhookRepo:
        pass

    class _FakeGitHubRepo:
        pass

    class _FakeScansRepo:
        def mark_finding_dismissed_by_comment_id(self, cid: int) -> bool:
            dismissed_ids.append(cid)
            return True

    secret = "wh-secret-123"
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_SERVICE_ROLE_KEY="service-key",
        GEMINI_ENCRYPTION_KEYS={"k1": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="},
        GEMINI_ACTIVE_KEY_ID="k1",
        GITHUB_WEBHOOK_SECRET=secret,  # type: ignore[arg-type]
    )
    svc = WebhookService(
        webhook_repo=_FakeWebhookRepo(),  # type: ignore[arg-type]
        github_repo=_FakeGitHubRepo(),  # type: ignore[arg-type]
        scans_repo=_FakeScansRepo(),  # type: ignore[arg-type]
        settings=settings,
    )

    payload: dict[str, Any] = {
        "action": "deleted",
        "comment": {"id": 987654, "body": "false positive"},
    }
    raw_body = json.dumps(payload).encode()
    sig = "sha256=" + hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()

    code, ack = svc.handle_github_webhook(
        raw_body=raw_body,
        signature_header=sig,
        delivery_id="deliv-fb-1",
        event_type="pull_request_review_comment",
        payload=payload,
    )
    assert code == 200
    assert ack.status == "feedback_recorded"
    assert dismissed_ids == [987654]
