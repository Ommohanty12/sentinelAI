import hashlib
import hmac
import json
import uuid
from typing import Any

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_webhook_delivery_and_revision_idempotency(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    seen_deliveries: set[str] = set()
    seen_revisions: set[tuple[int, int, str]] = set()

    class _FakeWebhookRepo:
        def enqueue_pr_webhook_scan(
            self,
            *,
            delivery_id: str,
            github_installation_id: int,
            github_repo_id: int,
            event_type: str,
            action: str,
            pr_number: int,
            head_sha: str,
        ) -> dict[str, Any]:
            if delivery_id in seen_deliveries:
                return {"outcome": "duplicate_delivery"}
            seen_deliveries.add(delivery_id)
            rev = (github_repo_id, pr_number, head_sha)
            if rev in seen_revisions:
                return {"outcome": "duplicate_revision"}
            seen_revisions.add(rev)
            return {"outcome": "enqueued", "scan_id": str(uuid.uuid4())}

    class _FakeGitHubRepo:
        pass

    secret = "webhook-secret-xyz"
    test_settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_SERVICE_ROLE_KEY="service-key",
        GEMINI_ENCRYPTION_KEYS={"k1": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="},
        GEMINI_ACTIVE_KEY_ID="k1",
        GITHUB_WEBHOOK_SECRET=secret,  # type: ignore[arg-type]
        ENABLE_EMBEDDED_WORKER=False,
    )

    from app.services.webhook_service import WebhookService

    fake_svc = WebhookService(
        webhook_repo=_FakeWebhookRepo(),  # type: ignore[arg-type]
        github_repo=_FakeGitHubRepo(),  # type: ignore[arg-type]
        settings=test_settings,
    )

    monkeypatch.setattr("app.api.webhooks.github.WebhookService", lambda **_kw: fake_svc)

    async def _noop_rl(**_kw: Any) -> None:
        return None

    monkeypatch.setattr("app.api.webhooks.github.enforce_shared_rate_limit", _noop_rl)

    payload = {
        "action": "opened",
        "installation": {"id": 1001},
        "repository": {"id": 5005},
        "pull_request": {"number": 7, "head": {"sha": "abc123456"}},
    }
    raw_body = json.dumps(payload).encode()
    sig = "sha256=" + hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()

    app = create_app()
    with TestClient(app) as client:
        # First delivery -> 202 Accepted
        r1 = client.post(
            "/webhook/github",
            content=raw_body,
            headers={
                "X-Hub-Signature-256": sig,
                "X-GitHub-Delivery": "deliv-1",
                "X-GitHub-Event": "pull_request",
            },
        )
        assert r1.status_code == 202
        assert r1.json()["status"] == "accepted"

        # Same delivery_id -> Level 1 duplicate ignored
        r2 = client.post(
            "/webhook/github",
            content=raw_body,
            headers={
                "X-Hub-Signature-256": sig,
                "X-GitHub-Delivery": "deliv-1",
                "X-GitHub-Event": "pull_request",
            },
        )
        assert r2.status_code == 200
        assert r2.json()["status"] == "duplicate_ignored"

        # New delivery_id for identical PR commit -> Level 2 revision deduplication
        r3 = client.post(
            "/webhook/github",
            content=raw_body,
            headers={
                "X-Hub-Signature-256": sig,
                "X-GitHub-Delivery": "deliv-2",
                "X-GitHub-Event": "pull_request",
            },
        )
        assert r3.status_code == 200
        assert r3.json()["status"] == "duplicate_revision"

        # Bad signature -> 401
        r4 = client.post(
            "/webhook/github",
            content=raw_body,
            headers={
                "X-Hub-Signature-256": "sha256=bad",
                "X-GitHub-Delivery": "deliv-3",
                "X-GitHub-Event": "pull_request",
            },
        )
        assert r4.status_code == 401
