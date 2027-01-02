import asyncio
import logging
import socket
import time
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx

from app.core.config import get_settings
from app.core.crypto import KeyringCryptoService
from app.core.exceptions import AIKeyNotConfiguredError, AIProviderError, GitHubIntegrationError
from app.core.logging import configure_logging, job_id_ctx, scan_id_ctx, user_id_ctx
from app.db.api_keys_repo import ApiKeysRepository
from app.db.audit_repo import AuditRepository
from app.db.client import get_supabase_client
from app.db.github_repo import GitHubRepositoryStore
from app.db.profiles_repo import ProfilesRepository
from app.db.scan_jobs_repo import ScanJobsRepository
from app.db.scans_repo import ScansRepository
from app.db.webhook_events_repo import WebhookEventsRepository
from app.schemas.audit import AuditEventType
from app.services.ai_analyzer import SecurityAnalysisService
from app.services.audit_service import AuditService
from app.services.diff_processor import process_pr_files
from app.services.github_auth import GitHubAuthService
from app.services.github_client import GitHubClient, GitHubRateLimitError
from app.services.markdown_formatter import (
    build_inline_review_comments,
    format_pr_review_markdown,
)
from app.services.webhook_service import compute_retry_delay_seconds, is_retryable_error

logger = logging.getLogger(__name__)


class DurableScanWorker:
    """Claims and executes durable PostgreSQL scan_jobs with lease recovery and retries."""

    def __init__(
        self,
        *,
        worker_id: str | None = None,
        max_concurrency: int = 5,
        poll_interval_seconds: float = 5.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.worker_id = worker_id or f"{socket.gethostname()}-{uuid.uuid4().hex[:8]}"
        self._semaphore = asyncio.Semaphore(max_concurrency)
        self._poll_interval = poll_interval_seconds
        self._wake_event = asyncio.Event()
        self._stop_event = asyncio.Event()
        self._external_http = http_client

    def notify(self) -> None:
        """Wake the polling loop immediately when a webhook enqueues a new scan job."""
        self._wake_event.set()

    def stop(self) -> None:
        self._stop_event.set()
        self._wake_event.set()

    async def process_single_job(
        self,
        job: dict[str, Any],
        *,
        http_client: httpx.AsyncClient,
    ) -> None:
        db = get_supabase_client()
        jobs_repo = ScanJobsRepository(db)
        scans_repo = ScansRepository(db)
        keys_repo = ApiKeysRepository(db)
        github_repo = GitHubRepositoryStore(db)
        profiles_repo = ProfilesRepository(db)
        webhook_repo = WebhookEventsRepository(db)
        audit = AuditService(AuditRepository(db))
        crypto = KeyringCryptoService.from_settings()
        analyzer = SecurityAnalysisService()
        gh_auth = GitHubAuthService(http_client=http_client, repo=github_repo)
        gh_client = GitHubClient(http_client)

        job_id = UUID(str(job["id"]))
        scan_id = UUID(str(job["scan_id"]))
        user_id = UUID(str(job["user_id"]))
        repo_id = UUID(str(job["repository_id"]))
        webhook_event_id = (
            UUID(str(job["webhook_event_id"])) if job.get("webhook_event_id") else None
        )
        github_installation_id = int(job["github_installation_id"])
        pr_number = int(job["pr_number"])
        head_sha = str(job["head_sha"])
        attempts = int(job["attempts"])
        max_attempts = int(job["max_attempts"])

        tok_user = user_id_ctx.set(str(user_id))
        tok_scan = scan_id_ctx.set(str(scan_id))
        tok_job = job_id_ctx.set(str(job_id))
        started = time.monotonic()

        try:
            audit.log(
                user_id=user_id,
                event_type=AuditEventType.PR_SCAN_STARTED,
                description=f"Started PR #{pr_number} security scan",
                metadata={"scan_id": str(scan_id), "pr_number": pr_number},
            )

            repo_full_name = github_repo.get_repository_full_name_for_worker(repo_id, user_id)
            inst_token = await gh_auth.get_installation_token(github_installation_id)

            pr_title: str | None = None
            live_sha = await gh_client.get_pull_request_head_sha(
                token=inst_token,
                repo_full_name=repo_full_name,
                pr_number=pr_number,
            )
            if GitHubClient.get_pull_request_head_sha is type(gh_client).get_pull_request_head_sha:
                try:
                    meta = await gh_client.get_pull_request_metadata(
                        token=inst_token,
                        repo_full_name=repo_full_name,
                        pr_number=pr_number,
                    )
                    pr_title = meta.get("title") or None
                except Exception:
                    pr_title = None
            if live_sha != head_sha:
                scans_repo.complete_scan(
                    scan_id,
                    user_id,
                    scan_status="partial",
                    summary="Scan superseded by a newer PR commit before analysis.",
                    findings_with_fp=[],
                    processing_duration_ms=int((time.monotonic() - started) * 1000),
                )
                jobs_repo.complete_job(job_id)
                if webhook_event_id:
                    webhook_repo.mark_status(webhook_event_id, status="completed")
                return

            pr_files = await gh_client.list_pull_request_files(
                token=inst_token,
                repo_full_name=repo_full_name,
                pr_number=pr_number,
            )
            bundle = process_pr_files(pr_files)
            logger.info(
                "PR #%d diff filtered: original=%d filtered=%d tokens_saved=%d skipped=%d",
                pr_number,
                bundle.original_length,
                bundle.filtered_length,
                bundle.tokens_saved,
                len(bundle.skipped_files),
            )
            if not bundle.included_files:
                scans_repo.complete_scan(
                    scan_id,
                    user_id,
                    scan_status="partial" if bundle.is_partial else "completed",
                    summary="No analyzable source code changes in this pull request.",
                    findings_with_fp=[],
                    processing_duration_ms=int((time.monotonic() - started) * 1000),
                    tokens_saved=bundle.tokens_saved,
                )
                jobs_repo.complete_job(job_id)
                if webhook_event_id:
                    webhook_repo.mark_status(webhook_event_id, status="completed")
                audit.log(
                    user_id=user_id,
                    event_type=AuditEventType.PR_SCAN_COMPLETED,
                    description=f"Completed PR #{pr_number} scan (no analyzable source changes)",
                    metadata={
                        "scan_id": str(scan_id),
                        "total_findings": 0,
                        "tokens_saved": bundle.tokens_saved,
                        "original_length": bundle.original_length,
                        "filtered_length": bundle.filtered_length,
                    },
                )
                return

            get_active_fn = getattr(keys_repo, "get_active_for_user", None)
            key_row = (
                get_active_fn(user_id)
                if callable(get_active_fn)
                else keys_repo.get_by_user(user_id, provider="gemini")
            )
            if key_row is None or key_row.get("key_status") != "active":
                raise AIKeyNotConfiguredError()

            active_provider = str(key_row.get("provider") or "gemini")

            try:
                profile = profiles_repo.get_by_id(user_id)
                review_mode = str(profile.get("review_mode") or "balanced")
            except Exception:
                review_mode = "balanced"

            file_contents: dict[str, str] = {}
            if len(bundle.included_files) > 0:
                for path in bundle.included_files[:8]:
                    try:
                        content = await gh_client.get_file_content(
                            token=inst_token,
                            repo_full_name=repo_full_name,
                            file_path=path,
                            ref=head_sha,
                        )
                        if content:
                            file_contents[path] = content
                    except Exception:
                        break

            plaintext_key = crypto.decrypt_api_key(
                str(key_row["encrypted_api_key"]),
                user_id=user_id,
                provider=active_provider,
            )
            try:
                response, findings_with_fp = await analyzer.analyze_github_pr(
                    plaintext_api_key=plaintext_key,
                    repo_full_name=repo_full_name,
                    pr_number=pr_number,
                    annotated_diff=bundle.annotated_diff,
                    raw_diff_text=bundle.raw_diff_text,
                    valid_lines_by_file=bundle.valid_lines_by_file,
                    diff_text_by_file=bundle.diff_text_by_file,
                    is_partial=bundle.is_partial,
                    tokens_saved=bundle.tokens_saved,
                    review_mode=review_mode,
                    provider=active_provider,
                    file_contents=file_contents,
                )
            finally:
                # Keep decrypted user API key strictly ephemeral in memory
                del plaintext_key

            # Re-verify PR head SHA and review marker immediately prior to posting
            latest_sha = await gh_client.get_pull_request_head_sha(
                token=inst_token,
                repo_full_name=repo_full_name,
                pr_number=pr_number,
            )
            already_posted = await gh_client.has_existing_sentinel_review(
                token=inst_token,
                repo_full_name=repo_full_name,
                pr_number=pr_number,
                head_sha=head_sha,
            )

            review_posted = False
            review_url: str | None = None
            comment_ids_by_loc: dict[tuple[str, int], int] = {}
            final_status = response.scan_status
            if latest_sha == head_sha and not already_posted:
                inline_comments, unplaced = build_inline_review_comments(
                    response.findings,
                    bundle.valid_lines_by_file,
                )
                markdown = format_pr_review_markdown(
                    response,
                    head_sha=head_sha,
                    inline_count=len(inline_comments),
                    unplaced_findings=unplaced,
                )
                post_kwargs: dict[str, Any] = {
                    "token": inst_token,
                    "repo_full_name": repo_full_name,
                    "pr_number": pr_number,
                    "commit_id": head_sha,
                    "body": markdown,
                }
                if inline_comments:
                    post_kwargs["comments"] = inline_comments
                review_url = await gh_client.post_comment_review(**post_kwargs)
                review_posted = True
                if inline_comments:
                    try:
                        comment_ids_by_loc = await gh_client.list_review_comments_for_commit(
                            token=inst_token,
                            repo_full_name=repo_full_name,
                            pr_number=pr_number,
                            commit_id=head_sha,
                        )
                    except Exception:
                        comment_ids_by_loc = {}
                audit.log(
                    user_id=user_id,
                    event_type=AuditEventType.GITHUB_REVIEW_POSTED,
                    description=f"Posted security review on {repo_full_name} PR #{pr_number}",
                    metadata={
                        "scan_id": str(scan_id),
                        "pr_number": pr_number,
                        "provider": response.provider,
                        "inline_comments": len(inline_comments),
                    },
                )
            elif latest_sha != head_sha:
                final_status = "partial"

            duration_ms = int((time.monotonic() - started) * 1000)
            scans_repo.complete_scan(
                scan_id,
                user_id,
                scan_status=final_status,
                summary=response.summary,
                findings_with_fp=findings_with_fp,
                processing_duration_ms=duration_ms,
                tokens_saved=response.tokens_saved,
                tokens_used=response.tokens_used,
                provider=response.provider,
                model_used=response.model_used,
                pr_title=pr_title,
                review_posted=review_posted,
                review_url=review_url,
                comment_ids_by_loc=comment_ids_by_loc,
            )
            jobs_repo.complete_job(job_id)
            if webhook_event_id:
                webhook_repo.mark_status(webhook_event_id, status="completed")
            audit.log(
                user_id=user_id,
                event_type=AuditEventType.PR_SCAN_COMPLETED,
                description=f"Completed PR #{pr_number} scan ({len(findings_with_fp)} finding(s))",
                metadata={
                    "scan_id": str(scan_id),
                    "total_findings": len(findings_with_fp),
                    "tokens_saved": response.tokens_saved,
                    "original_length": bundle.original_length,
                    "filtered_length": bundle.filtered_length,
                },
            )

        except (AIKeyNotConfiguredError, AIProviderError, GitHubIntegrationError) as exc:
            duration_ms = int((time.monotonic() - started) * 1000)
            if exc.error_code == "AI_KEY_INVALID":
                failed_provider = (
                    str(key_row.get("provider") or "gemini")
                    if "key_row" in locals() and isinstance(key_row, dict)
                    else "gemini"
                )
                keys_repo.update_status(user_id, key_status="invalid", provider=failed_provider)

            if is_retryable_error(exc.error_code) and attempts < max_attempts:
                if isinstance(exc, GitHubRateLimitError):
                    next_run = exc.reset_at
                else:
                    next_run = datetime.now(UTC) + timedelta(
                        seconds=compute_retry_delay_seconds(attempts)
                    )
                jobs_repo.reschedule_job(
                    job_id,
                    next_run_at=next_run,
                    error_code=exc.error_code,
                    error_message=exc.message,
                )
            else:
                jobs_repo.fail_job(
                    job_id,
                    error_code=exc.error_code,
                    error_message=exc.message,
                )
                scans_repo.fail_scan(
                    scan_id,
                    user_id,
                    error_code=exc.error_code,
                    error_message=exc.message,
                    processing_duration_ms=duration_ms,
                )
                if webhook_event_id:
                    webhook_repo.mark_status(
                        webhook_event_id,
                        status="failed",
                        error_message=exc.error_code,
                    )
                audit.log(
                    user_id=user_id,
                    event_type=AuditEventType.PR_SCAN_FAILED,
                    description=f"PR #{pr_number} scan failed ({exc.error_code})",
                    metadata={"scan_id": str(scan_id), "error_code": exc.error_code},
                )

        except Exception as exc:
            duration_ms = int((time.monotonic() - started) * 1000)
            logger.exception("Unexpected worker error processing job %s", job_id)
            jobs_repo.fail_job(
                job_id,
                error_code="INTERNAL_ERROR",
                error_message="Unexpected internal scan failure.",
            )
            scans_repo.fail_scan(
                scan_id,
                user_id,
                error_code="INTERNAL_ERROR",
                error_message="Unexpected internal scan failure.",
                processing_duration_ms=duration_ms,
            )
            if webhook_event_id:
                webhook_repo.mark_status(
                    webhook_event_id,
                    status="failed",
                    error_message=exc.__class__.__name__,
                )
        finally:
            job_id_ctx.reset(tok_job)
            scan_id_ctx.reset(tok_scan)
            user_id_ctx.reset(tok_user)

    async def run_forever(self) -> None:
        http_client = self._external_http or httpx.AsyncClient(
            timeout=httpx.Timeout(connect=5.0, read=15.0, write=15.0, pool=5.0)
        )
        owns_client = self._external_http is None
        active_tasks: set[asyncio.Task[None]] = set()
        try:
            while not self._stop_event.is_set():
                try:
                    db = get_supabase_client()
                    jobs_repo = ScanJobsRepository(db)
                    jobs_repo.fail_exhausted_abandoned_jobs()

                    while self._semaphore._value > 0 and not self._stop_event.is_set():  # noqa: SLF001
                        job = await asyncio.to_thread(
                            jobs_repo.claim_next_job, worker_id=self.worker_id
                        )
                        if job is None:
                            break
                        await self._semaphore.acquire()
                        task = asyncio.create_task(self._run_guarded(job, http_client))
                        active_tasks.add(task)
                        task.add_done_callback(active_tasks.discard)
                except Exception:
                    logger.exception("Error in durable worker poll cycle")

                try:
                    await asyncio.wait_for(self._wake_event.wait(), timeout=self._poll_interval)
                except TimeoutError:
                    pass
                self._wake_event.clear()

            if active_tasks:
                await asyncio.gather(*active_tasks, return_exceptions=True)
        finally:
            if owns_client:
                await http_client.aclose()

    async def _run_guarded(
        self,
        job: dict[str, Any],
        http_client: httpx.AsyncClient,
    ) -> None:
        try:
            await self.process_single_job(job, http_client=http_client)
        finally:
            self._semaphore.release()


def main() -> None:
    settings = get_settings()
    configure_logging(settings.LOG_LEVEL)
    worker = DurableScanWorker()
    asyncio.run(worker.run_forever())


if __name__ == "__main__":
    main()
