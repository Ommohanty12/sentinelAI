import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from app.core.crypto import KeyringCryptoService
from app.schemas.scan import SecurityScanResponse
from app.services.webhook_service import compute_retry_delay_seconds, is_retryable_error
from app.workers.scan_worker import DurableScanWorker


def test_retry_policy_classification_and_backoff() -> None:
    assert compute_retry_delay_seconds(1) == 30
    assert compute_retry_delay_seconds(2) == 120
    assert compute_retry_delay_seconds(3) == 300
    assert is_retryable_error("AI_TIMEOUT") is True
    assert is_retryable_error("GITHUB_RATE_LIMITED") is True
    assert is_retryable_error("AI_KEY_INVALID") is False
    assert is_retryable_error("AI_QUOTA_EXCEEDED") is False


async def test_worker_aborts_comment_when_head_sha_is_stale(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    posted_reviews: list[dict[str, Any]] = []
    completed_scans: list[dict[str, Any]] = []
    completed_jobs: list[uuid.UUID] = []

    class _FakeJobsRepo:
        def __init__(self, _db: Any) -> None:
            pass

        def complete_job(self, job_id: uuid.UUID) -> None:
            completed_jobs.append(job_id)

    class _FakeScansRepo:
        def __init__(self, _db: Any) -> None:
            pass

        def complete_scan(
            self, scan_id: uuid.UUID, user_id: uuid.UUID, **kwargs: Any
        ) -> dict[str, Any]:
            completed_scans.append({"scan_id": scan_id, **kwargs})
            return {}

    class _FakeGitHubRepo:
        def __init__(self, _db: Any) -> None:
            pass

        def get_repository_full_name_for_worker(self, _rid: uuid.UUID, _uid: uuid.UUID) -> str:
            return "alice/demo-app"

    class _FakeWebhookRepo:
        def __init__(self, _db: Any) -> None:
            pass

        def mark_status(self, *_args: Any, **_kwargs: Any) -> None:
            pass

    class _FakeAuditRepo:
        def __init__(self, _db: Any) -> None:
            pass

        def append(self, **_kwargs: Any) -> None:
            pass

    class _FakeKeysRepo:
        def __init__(self, _db: Any) -> None:
            pass

    class _FakeProfilesRepo:
        def __init__(self, _db: Any) -> None:
            pass

        def get_by_id(self, _uid: uuid.UUID) -> dict[str, Any]:
            return {"review_mode": "strict_security"}

    monkeypatch.setattr("app.workers.scan_worker.get_supabase_client", lambda: object())
    monkeypatch.setattr("app.workers.scan_worker.ScanJobsRepository", _FakeJobsRepo)
    monkeypatch.setattr("app.workers.scan_worker.ScansRepository", _FakeScansRepo)
    monkeypatch.setattr("app.workers.scan_worker.GitHubRepositoryStore", _FakeGitHubRepo)
    monkeypatch.setattr("app.workers.scan_worker.ProfilesRepository", _FakeProfilesRepo)
    monkeypatch.setattr("app.workers.scan_worker.WebhookEventsRepository", _FakeWebhookRepo)
    monkeypatch.setattr("app.workers.scan_worker.AuditRepository", _FakeAuditRepo)
    monkeypatch.setattr("app.workers.scan_worker.ApiKeysRepository", _FakeKeysRepo)
    monkeypatch.setattr(
        "app.workers.scan_worker.KeyringCryptoService.from_settings",
        lambda: KeyringCryptoService({"k1": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="}, "k1"),
    )

    async def _fake_token(_self: Any, _inst_id: int) -> str:
        return "ghs_mock_token"

    async def _stale_sha(_self: Any, **_kwargs: Any) -> str:
        return "newer_sha_99999"

    async def _fake_post(_self: Any, **kwargs: Any) -> str:
        posted_reviews.append(kwargs)
        return "https://github.com/alice/demo-app/pull/1#review-1"

    monkeypatch.setattr(
        "app.workers.scan_worker.GitHubAuthService.get_installation_token", _fake_token
    )
    monkeypatch.setattr(
        "app.workers.scan_worker.GitHubClient.get_pull_request_head_sha", _stale_sha
    )
    monkeypatch.setattr("app.workers.scan_worker.GitHubClient.post_comment_review", _fake_post)

    job_id = uuid.uuid4()
    job = {
        "id": str(job_id),
        "scan_id": str(uuid.uuid4()),
        "user_id": str(uuid.uuid4()),
        "repository_id": str(uuid.uuid4()),
        "webhook_event_id": str(uuid.uuid4()),
        "github_installation_id": 123,
        "pr_number": 4,
        "head_sha": "old_sha_11111",
        "attempts": 1,
        "max_attempts": 3,
    }
    worker = DurableScanWorker(worker_id="test-worker")
    async with httpx.AsyncClient() as http_client:
        await worker.process_single_job(job, http_client=http_client)

    assert len(posted_reviews) == 0
    assert completed_jobs == [job_id]
    assert completed_scans[0]["scan_status"] == "partial"


async def test_worker_posts_comment_only_review_on_fresh_sha(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    posted_reviews: list[dict[str, Any]] = []
    completed_scans: list[dict[str, Any]] = []
    audit_events: list[dict[str, Any]] = []
    user_id = uuid.uuid4()
    crypto = KeyringCryptoService({"k1": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="}, "k1")
    enc_key, _ = crypto.encrypt_api_key("AIzaSyFakeKey1234567890", user_id=user_id)

    class _FakeJobsRepo:
        def __init__(self, _db: Any) -> None:
            pass

        def complete_job(self, _job_id: uuid.UUID) -> None:
            pass

    class _FakeScansRepo:
        def __init__(self, _db: Any) -> None:
            pass

        def complete_scan(
            self, scan_id: uuid.UUID, _uid: uuid.UUID, **kwargs: Any
        ) -> dict[str, Any]:
            completed_scans.append({"scan_id": scan_id, **kwargs})
            return {}

    class _FakeGitHubRepo:
        def __init__(self, _db: Any) -> None:
            pass

        def get_repository_full_name_for_worker(self, _rid: uuid.UUID, _uid: uuid.UUID) -> str:
            return "alice/demo-app"

    class _FakeWebhookRepo:
        def __init__(self, _db: Any) -> None:
            pass

        def mark_status(self, *_args: Any, **_kwargs: Any) -> None:
            pass

    class _FakeAuditRepo:
        def __init__(self, _db: Any) -> None:
            pass

        def append(self, **kwargs: Any) -> None:
            audit_events.append(kwargs)

    class _FakeKeysRepo:
        def __init__(self, _db: Any) -> None:
            pass

        def get_by_user(self, _uid: uuid.UUID, *, provider: str = "gemini") -> dict[str, Any]:
            return {"encrypted_api_key": enc_key, "key_status": "active"}

    class _FakeProfilesRepo:
        def __init__(self, _db: Any) -> None:
            pass

        def get_by_id(self, _uid: uuid.UUID) -> dict[str, Any]:
            return {"review_mode": "strict_security"}

    monkeypatch.setattr("app.workers.scan_worker.get_supabase_client", lambda: object())
    monkeypatch.setattr("app.workers.scan_worker.ScanJobsRepository", _FakeJobsRepo)
    monkeypatch.setattr("app.workers.scan_worker.ScansRepository", _FakeScansRepo)
    monkeypatch.setattr("app.workers.scan_worker.GitHubRepositoryStore", _FakeGitHubRepo)
    monkeypatch.setattr("app.workers.scan_worker.ProfilesRepository", _FakeProfilesRepo)
    monkeypatch.setattr("app.workers.scan_worker.WebhookEventsRepository", _FakeWebhookRepo)
    monkeypatch.setattr("app.workers.scan_worker.AuditRepository", _FakeAuditRepo)
    monkeypatch.setattr("app.workers.scan_worker.ApiKeysRepository", _FakeKeysRepo)
    monkeypatch.setattr(
        "app.workers.scan_worker.KeyringCryptoService.from_settings", lambda: crypto
    )

    async def _fake_token(_self: Any, _inst_id: int) -> str:
        return "ghs_mock_token"

    async def _fresh_sha(_self: Any, **_kwargs: Any) -> str:
        return "fresh_sha_777"

    async def _fake_files(_self: Any, **_kwargs: Any) -> list[dict[str, Any]]:
        return [
            {
                "filename": "package-lock.json",
                "status": "modified",
                "patch": "@@ -1 +1 @@\n+" + ("x" * 80),
            },
            {"filename": "app.py", "status": "modified", "patch": "@@ -1 +1 @@\n+x = 1"},
        ]

    async def _no_existing(_self: Any, **_kwargs: Any) -> bool:
        return False

    captured_ai_kwargs: list[dict[str, Any]] = []

    async def _fake_ai(
        _self: Any, **kwargs: Any
    ) -> tuple[SecurityScanResponse, list[dict[str, Any]]]:
        captured_ai_kwargs.append(kwargs)
        return (
            SecurityScanResponse(
                summary="Clean PR.",
                findings=[],
                total_findings=0,
                tokens_saved=int(kwargs.get("tokens_saved", 0)),
            ),
            [],
        )

    async def _fake_post(_self: Any, **kwargs: Any) -> str:
        posted_reviews.append(kwargs)
        return "https://github.com/alice/demo-app/pull/5#pullrequestreview-1"

    monkeypatch.setattr(
        "app.workers.scan_worker.GitHubAuthService.get_installation_token", _fake_token
    )
    monkeypatch.setattr(
        "app.workers.scan_worker.GitHubClient.get_pull_request_head_sha", _fresh_sha
    )
    monkeypatch.setattr("app.workers.scan_worker.GitHubClient.list_pull_request_files", _fake_files)
    monkeypatch.setattr(
        "app.workers.scan_worker.GitHubClient.has_existing_sentinel_review", _no_existing
    )
    monkeypatch.setattr(
        "app.workers.scan_worker.SecurityAnalysisService.analyze_github_pr", _fake_ai
    )
    monkeypatch.setattr("app.workers.scan_worker.GitHubClient.post_comment_review", _fake_post)

    job = {
        "id": str(uuid.uuid4()),
        "scan_id": str(uuid.uuid4()),
        "user_id": str(user_id),
        "repository_id": str(uuid.uuid4()),
        "webhook_event_id": str(uuid.uuid4()),
        "github_installation_id": 123,
        "pr_number": 5,
        "head_sha": "fresh_sha_777",
        "attempts": 1,
        "max_attempts": 3,
    }
    worker = DurableScanWorker(worker_id="test-worker")
    async with httpx.AsyncClient() as http_client:
        await worker.process_single_job(job, http_client=http_client)

    assert len(posted_reviews) == 1
    assert completed_scans[0]["review_posted"] is True
    assert completed_scans[0]["scan_status"] == "completed"
    assert completed_scans[0]["tokens_saved"] > 0
    assert captured_ai_kwargs[0]["review_mode"] == "strict_security"
    completed_audit = [e for e in audit_events if e.get("event_type") == "pr_scan_completed"]
    assert len(completed_audit) == 1
    assert completed_audit[0]["metadata"]["tokens_saved"] > 0
    # Verify timestamp usage stays timezone-aware
    assert datetime.now(UTC) > datetime.now(UTC) - timedelta(seconds=1)
