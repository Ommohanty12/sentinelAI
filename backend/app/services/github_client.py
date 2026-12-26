import asyncio
import re
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from app.core.exceptions import GitHubIntegrationError
from app.services.markdown_formatter import build_review_marker

_LINK_NEXT_RE = re.compile(r'<([^>]+)>;\s*rel="next"')


class GitHubRateLimitError(GitHubIntegrationError):
    """Retryable GitHub API rate-limit error carrying reset timestamp."""

    def __init__(self, reset_at: datetime) -> None:
        self.reset_at = reset_at
        super().__init__(
            "GitHub API rate limit reached; scan rescheduled.",
            status_code=429,
            error_code="GITHUB_RATE_LIMITED",
        )


class GitHubUpstreamError(GitHubIntegrationError):
    """Retryable transient upstream GitHub 5xx or network error."""

    def __init__(self, message: str = "Transient GitHub API error") -> None:
        super().__init__(message, status_code=502, error_code="GITHUB_UPSTREAM_5XX")


class GitHubClient:
    """Async GitHub REST API client enforcing pagination, rate-limits, and comment-only reviews."""

    def __init__(self, http_client: httpx.AsyncClient) -> None:
        self._http = http_client

    @staticmethod
    def _headers(token: str) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    async def _request(
        self,
        method: str,
        url: str,
        *,
        token: str,
        json_body: dict[str, Any] | None = None,
    ) -> httpx.Response:
        try:
            response = await self._http.request(
                method,
                url,
                headers=self._headers(token),
                json=json_body,
            )
        except httpx.RequestError as exc:
            raise GitHubUpstreamError("Network error communicating with GitHub API") from exc

        if response.status_code in (403, 429):
            remaining = response.headers.get("X-RateLimit-Remaining")
            retry_after = response.headers.get("Retry-After")
            reset_header = response.headers.get("X-RateLimit-Reset")
            if response.status_code == 429 or remaining == "0" or retry_after is not None:
                now = datetime.now(UTC)
                if retry_after and retry_after.isdigit():
                    delay = int(retry_after)
                    reset_at = now + timedelta(seconds=delay + 2)
                elif reset_header and reset_header.isdigit():
                    reset_at = datetime.fromtimestamp(int(reset_header), tz=UTC) + timedelta(
                        seconds=5
                    )
                else:
                    reset_at = now + timedelta(seconds=60)

                if (reset_at - now).total_seconds() <= 15:
                    await asyncio.sleep(max(1.0, (reset_at - now).total_seconds()))
                    return await self._request(method, url, token=token, json_body=json_body)
                raise GitHubRateLimitError(reset_at)

            raise GitHubIntegrationError(
                "Missing required GitHub repository permissions.",
                status_code=403,
                error_code="GITHUB_PERMISSION_DENIED",
            )

        if response.status_code == 404:
            raise GitHubIntegrationError(
                "GitHub repository or pull request not found.",
                status_code=404,
                error_code="GITHUB_NOT_FOUND",
            )
        if response.status_code >= 500:
            raise GitHubUpstreamError(f"GitHub API returned HTTP {response.status_code}")
        if response.status_code >= 400:
            raise GitHubIntegrationError("GitHub API rejected the request")

        return response

    async def list_installation_repositories(self, *, token: str) -> list[dict[str, Any]]:
        repos: list[dict[str, Any]] = []
        url: str | None = "https://api.github.com/installation/repositories?per_page=100"
        pages = 0
        while url and pages < 10:
            res = await self._request("GET", url, token=token)
            data = res.json()
            batch = data.get("repositories", [])
            if isinstance(batch, list):
                repos.extend(r for r in batch if isinstance(r, dict))
            link_header = res.headers.get("Link", "")
            match = _LINK_NEXT_RE.search(link_header)
            url = match.group(1) if match else None
            pages += 1
        return repos

    async def get_pull_request_head_sha(
        self,
        *,
        token: str,
        repo_full_name: str,
        pr_number: int,
    ) -> str:
        url = f"https://api.github.com/repos/{repo_full_name}/pulls/{pr_number}"
        res = await self._request("GET", url, token=token)
        head = res.json().get("head", {})
        return str(head["sha"])

    async def list_pull_request_files(
        self,
        *,
        token: str,
        repo_full_name: str,
        pr_number: int,
        max_files: int = 100,
    ) -> list[dict[str, Any]]:
        files: list[dict[str, Any]] = []
        url: str | None = (
            f"https://api.github.com/repos/{repo_full_name}/pulls/{pr_number}/files?per_page=100"
        )
        while url and len(files) < max_files:
            res = await self._request("GET", url, token=token)
            batch = res.json()
            if isinstance(batch, list):
                files.extend(f for f in batch if isinstance(f, dict))
            link_header = res.headers.get("Link", "")
            match = _LINK_NEXT_RE.search(link_header)
            url = match.group(1) if match else None
        return files[:max_files]

    async def has_existing_sentinel_review(
        self,
        *,
        token: str,
        repo_full_name: str,
        pr_number: int,
        head_sha: str,
    ) -> bool:
        marker = build_review_marker(head_sha)
        url = (
            f"https://api.github.com/repos/{repo_full_name}/pulls/{pr_number}/reviews?per_page=100"
        )
        res = await self._request("GET", url, token=token)
        reviews = res.json()
        if not isinstance(reviews, list):
            return False
        return any(marker in str(review.get("body", "")) for review in reviews)

    async def post_comment_review(
        self,
        *,
        token: str,
        repo_full_name: str,
        pr_number: int,
        commit_id: str,
        body: str,
    ) -> str | None:
        """Post a non-blocking COMMENT review (never APPROVE or REQUEST_CHANGES)."""
        url = f"https://api.github.com/repos/{repo_full_name}/pulls/{pr_number}/reviews"
        res = await self._request(
            "POST",
            url,
            token=token,
            json_body={
                "commit_id": commit_id,
                "body": body,
                "event": "COMMENT",
            },
        )
        html_url = res.json().get("html_url")
        return str(html_url) if html_url else None
