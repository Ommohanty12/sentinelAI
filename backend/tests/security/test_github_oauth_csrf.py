import uuid
from datetime import datetime
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.core.config import Settings
from app.core.exceptions import AuthorizationError
from app.services.github_auth import GitHubAuthService


class _InMemoryOAuthRepo:
    def __init__(self) -> None:
        self.states: dict[str, str] = {}

    def create_oauth_state(
        self, *, user_id: uuid.UUID, state_hash: str, expires_at: datetime
    ) -> None:
        self.states[state_hash] = str(user_id)

    def consume_oauth_state(self, *, user_id: uuid.UUID, state_hash: str) -> bool:
        owner = self.states.get(state_hash)
        if owner != str(user_id):
            return False
        del self.states[state_hash]
        return True


def _settings() -> Settings:
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_SERVICE_ROLE_KEY="service-key",
        GEMINI_ENCRYPTION_KEYS={"k1": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="},
        GEMINI_ACTIVE_KEY_ID="k1",
        GITHUB_APP_SLUG="sentinelai-test",
        GITHUB_CLIENT_ID="gh-client",
        GITHUB_CLIENT_SECRET="gh-secret",  # type: ignore[arg-type]
        STATE_SIGNING_SECRET="state-signing-secret-12345",  # type: ignore[arg-type]
    )


async def test_state_is_single_use_and_user_bound() -> None:
    repo = _InMemoryOAuthRepo()
    user_a = uuid.uuid4()
    user_b = uuid.uuid4()
    async with httpx.AsyncClient() as http:
        svc = GitHubAuthService(http_client=http, repo=repo, settings=_settings())  # type: ignore[arg-type]
        url = svc.create_install_url(user_id=user_a)
        state = parse_qs(urlparse(url).query)["state"][0]

        # Cross-user CSRF attempt fails
        with pytest.raises(AuthorizationError):
            svc.verify_and_consume_state(state_param=state, user_id=user_b)

        # Valid user consumes state once
        svc.verify_and_consume_state(state_param=state, user_id=user_a)

        # Replay fails
        with pytest.raises(AuthorizationError):
            svc.verify_and_consume_state(state_param=state, user_id=user_a)


async def test_rejects_unowned_github_installation_id() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if "oauth/access_token" in str(request.url):
            return httpx.Response(200, json={"access_token": "ghu_temp"})
        if str(request.url).endswith("/user"):
            return httpx.Response(200, json={"id": 100, "login": "alice"})
        if str(request.url).endswith("/user/installations"):
            return httpx.Response(200, json={"installations": [{"id": 777}]})
        return httpx.Response(404)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        svc = GitHubAuthService(
            http_client=http,
            repo=_InMemoryOAuthRepo(),  # type: ignore[arg-type]
            settings=_settings(),
        )
        with pytest.raises(AuthorizationError):
            await svc.exchange_oauth_code_and_verify_installation(
                code="oauth-code",
                github_installation_id=999,
            )
