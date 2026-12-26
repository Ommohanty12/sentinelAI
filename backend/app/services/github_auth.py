import hashlib
import hmac
import json
import secrets
import time
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx
import jwt

from app.core.config import Settings, get_settings
from app.core.exceptions import AuthorizationError, GitHubIntegrationError, SentinelError
from app.db.github_repo import GitHubRepositoryStore


class GitHubAuthService:
    """Handles GitHub OAuth identity verification, CSRF state, App JWTs, and token caching."""

    def __init__(
        self,
        *,
        http_client: httpx.AsyncClient,
        repo: GitHubRepositoryStore,
        settings: Settings | None = None,
    ) -> None:
        self._http = http_client
        self._repo = repo
        self._settings = settings or get_settings()
        self._token_cache: dict[int, tuple[str, float]] = {}

    def _state_secret(self) -> bytes:
        secret = self._settings.STATE_SIGNING_SECRET
        if secret is None or not secret.get_secret_value().strip():
            raise SentinelError(
                "STATE_SIGNING_SECRET is not configured",
                status_code=500,
                error_code="CONFIG_ERROR",
            )
        return secret.get_secret_value().encode()

    def create_install_url(self, *, user_id: UUID) -> str:
        slug = (self._settings.GITHUB_APP_SLUG or "").strip()
        if not slug:
            raise GitHubIntegrationError(
                "GitHub App slug is not configured",
                status_code=500,
                error_code="GITHUB_CONFIG_ERROR",
            )

        nonce = secrets.token_urlsafe(32)
        state_hash = hashlib.sha256(nonce.encode()).hexdigest()
        expires_at = datetime.now(UTC) + timedelta(minutes=10)
        self._repo.create_oauth_state(
            user_id=user_id,
            state_hash=state_hash,
            expires_at=expires_at,
        )

        payload = json.dumps(
            {"n": nonce, "u": str(user_id), "exp": int(expires_at.timestamp())},
            separators=(",", ":"),
        )
        sig = hmac.new(self._state_secret(), payload.encode(), hashlib.sha256).hexdigest()
        token = f"{payload}.{sig}"
        encoded = jwt.utils.base64url_encode(token.encode()).decode("ascii")
        return f"https://github.com/apps/{slug}/installations/new?state={encoded}"

    def verify_and_consume_state(self, *, state_param: str, user_id: UUID) -> None:
        try:
            decoded = jwt.utils.base64url_decode(state_param.encode("ascii")).decode("utf-8")
            payload_str, sig = decoded.rsplit(".", 1)
            expected_sig = hmac.new(
                self._state_secret(), payload_str.encode(), hashlib.sha256
            ).hexdigest()
            if not hmac.compare_digest(sig, expected_sig):
                raise ValueError("Invalid signature")
            data = json.loads(payload_str)
            if str(data.get("u")) != str(user_id):
                raise ValueError("User mismatch")
            if int(data.get("exp", 0)) < int(time.time()):
                raise ValueError("State expired")
            nonce = str(data["n"])
        except Exception as exc:
            raise AuthorizationError(
                "Invalid or expired GitHub installation state.",
                error_code="INVALID_OR_REUSED_STATE",
            ) from exc

        state_hash = hashlib.sha256(nonce.encode()).hexdigest()
        consumed = self._repo.consume_oauth_state(user_id=user_id, state_hash=state_hash)
        if not consumed:
            raise AuthorizationError(
                "GitHub installation state has already been used or expired.",
                error_code="INVALID_OR_REUSED_STATE",
            )

    async def exchange_oauth_code_and_verify_installation(
        self,
        *,
        code: str,
        github_installation_id: int,
    ) -> dict[str, Any]:
        """Verify GitHub user identity via OAuth and confirm access to installation_id."""
        client_id = (self._settings.GITHUB_CLIENT_ID or "").strip()
        client_secret = self._settings.GITHUB_CLIENT_SECRET
        if not client_id or client_secret is None:
            raise GitHubIntegrationError(
                "GitHub OAuth credentials are not configured",
                status_code=500,
                error_code="GITHUB_CONFIG_ERROR",
            )

        token_res = await self._http.post(
            "https://github.com/login/oauth/access_token",
            headers={"Accept": "application/json"},
            data={
                "client_id": client_id,
                "client_secret": client_secret.get_secret_value(),
                "code": code,
            },
        )
        if token_res.status_code != 200:
            raise GitHubIntegrationError("Failed to exchange GitHub OAuth code")
        token_json = token_res.json()
        user_oauth_token = token_json.get("access_token")
        if not isinstance(user_oauth_token, str) or not user_oauth_token:
            raise GitHubIntegrationError(
                "GitHub OAuth authorization was invalid or expired",
                status_code=400,
                error_code="GITHUB_OAUTH_FAILED",
            )

        headers = {
            "Authorization": f"Bearer {user_oauth_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        # Ephemeral user token used solely for verification and discarded at scope exit
        user_res = await self._http.get("https://api.github.com/user", headers=headers)
        if user_res.status_code != 200:
            raise GitHubIntegrationError("Unable to verify GitHub user identity")

        installs_res = await self._http.get(
            "https://api.github.com/user/installations",
            headers=headers,
        )
        if installs_res.status_code != 200:
            raise GitHubIntegrationError("Unable to verify GitHub installation ownership")

        installations = installs_res.json().get("installations", [])
        for inst in installations:
            if int(inst.get("id", -1)) == github_installation_id:
                return dict(inst)

        raise AuthorizationError(
            "You are not authorized to connect this GitHub App installation.",
            error_code="GITHUB_INSTALLATION_UNAUTHORIZED",
        )

    def mint_app_jwt(self) -> str:
        app_id = (self._settings.GITHUB_APP_ID or "").strip()
        private_key = self._settings.GITHUB_PRIVATE_KEY
        if not app_id or private_key is None:
            raise GitHubIntegrationError(
                "GitHub App ID or private key is not configured",
                status_code=500,
                error_code="GITHUB_CONFIG_ERROR",
            )
        pem = private_key.get_secret_value().replace("\\n", "\n")
        now = int(time.time())
        payload = {"iat": now - 30, "exp": now + 540, "iss": app_id}
        return jwt.encode(payload, pem, algorithm="RS256")

    async def get_installation_token(self, github_installation_id: int) -> str:
        cached = self._token_cache.get(github_installation_id)
        if cached and cached[1] > time.monotonic() + 300:
            return cached[0]

        app_jwt = self.mint_app_jwt()
        res = await self._http.post(
            f"https://api.github.com/app/installations/{github_installation_id}/access_tokens",
            headers={
                "Authorization": f"Bearer {app_jwt}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        if res.status_code == 404:
            raise GitHubIntegrationError(
                "GitHub App installation was removed.",
                status_code=404,
                error_code="GITHUB_INSTALLATION_REMOVED",
            )
        if res.status_code >= 400:
            raise GitHubIntegrationError("Unable to mint GitHub installation access token")

        token = str(res.json()["token"])
        # GitHub installation tokens live 60 minutes; cache for 55 minutes via monotonic clock
        self._token_cache[github_installation_id] = (token, time.monotonic() + 3600)
        return token
