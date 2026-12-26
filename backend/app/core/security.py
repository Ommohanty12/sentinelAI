import asyncio
import logging
import time
from typing import Any
from uuid import UUID

import httpx
import jwt
from jwt import PyJWK
from jwt.exceptions import InvalidTokenError
from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.core.exceptions import AuthenticationError

logger = logging.getLogger(__name__)


class AuthenticatedUser(BaseModel):
    """Identity extracted strictly from verified Supabase JWT claims."""

    id: UUID
    email: str | None = None


class JWKSCache:
    """In-memory JWKS cache supporting TTL expiry and cooldown-gated kid rotation refresh."""

    def __init__(self, ttl_seconds: int = 3600, refresh_cooldown_seconds: int = 60) -> None:
        self._ttl_seconds = ttl_seconds
        self._refresh_cooldown_seconds = refresh_cooldown_seconds
        self._keys_by_kid: dict[str, PyJWK] = {}
        self._fetched_at: float = 0.0
        self._last_forced_refresh_at: float = 0.0
        self._lock = asyncio.Lock()

    def _is_expired(self) -> bool:
        return (time.monotonic() - self._fetched_at) >= self._ttl_seconds

    async def get_signing_key(
        self,
        kid: str | None,
        jwks_url: str,
        http_client: httpx.AsyncClient,
    ) -> PyJWK:
        if not self._is_expired() and kid and kid in self._keys_by_kid:
            return self._keys_by_kid[kid]

        async with self._lock:
            now = time.monotonic()
            should_fetch = self._is_expired() or not self._keys_by_kid
            if (
                not should_fetch
                and kid
                and kid not in self._keys_by_kid
                and (now - self._last_forced_refresh_at) >= self._refresh_cooldown_seconds
            ):
                should_fetch = True
                self._last_forced_refresh_at = now

            if should_fetch:
                await self._refresh(jwks_url, http_client)

            if kid and kid in self._keys_by_kid:
                return self._keys_by_kid[kid]
            if not kid and len(self._keys_by_kid) == 1:
                return next(iter(self._keys_by_kid.values()))

        raise AuthenticationError("Signing key not found for token")

    async def _refresh(self, jwks_url: str, http_client: httpx.AsyncClient) -> None:
        try:
            response = await http_client.get(jwks_url, timeout=5.0)
            response.raise_for_status()
            payload = response.json()
        except Exception as exc:
            logger.warning("Failed to fetch Supabase JWKS: %s", exc.__class__.__name__)
            if self._keys_by_kid:
                return
            raise AuthenticationError("Unable to verify token signing keys") from exc

        keys = payload.get("keys")
        if not isinstance(keys, list):
            raise AuthenticationError("Invalid JWKS response format")

        parsed: dict[str, PyJWK] = {}
        for jwk_data in keys:
            if isinstance(jwk_data, dict) and jwk_data.get("kid"):
                parsed[str(jwk_data["kid"])] = PyJWK.from_dict(jwk_data)
        self._keys_by_kid = parsed
        self._fetched_at = time.monotonic()


_jwks_cache = JWKSCache()


def get_jwks_cache() -> JWKSCache:
    return _jwks_cache


async def verify_supabase_jwt(
    token: str,
    *,
    settings: Settings | None = None,
    http_client: httpx.AsyncClient | None = None,
    jwks_cache: JWKSCache | None = None,
) -> AuthenticatedUser:
    """Strictly validate Supabase JWT signature, algorithm allowlist, iss, aud, exp, and sub."""
    cfg = settings or get_settings()
    cache = jwks_cache or _jwks_cache

    try:
        header = jwt.get_unverified_header(token)
    except InvalidTokenError as exc:
        raise AuthenticationError("Malformed authentication token") from exc

    alg = str(header.get("alg", "")).upper()
    if alg == "NONE" or alg not in cfg.ALLOWED_JWT_ALGORITHMS:
        raise AuthenticationError("Disallowed token signing algorithm")

    key: Any
    if alg == "HS256":
        if cfg.SUPABASE_JWT_SECRET is None:
            raise AuthenticationError("HS256 verification secret is not configured")
        key = cfg.SUPABASE_JWT_SECRET.get_secret_value()
    else:
        kid = header.get("kid")
        if http_client is not None:
            jwk = await cache.get_signing_key(
                str(kid) if kid else None,
                f"{cfg.SUPABASE_URL}/auth/v1/.well-known/jwks.json",
                http_client,
            )
            key = jwk.key
        else:
            async with httpx.AsyncClient() as temp_client:
                jwk = await cache.get_signing_key(
                    str(kid) if kid else None,
                    f"{cfg.SUPABASE_URL}/auth/v1/.well-known/jwks.json",
                    temp_client,
                )
                key = jwk.key

    expected_issuer = f"{cfg.SUPABASE_URL}/auth/v1"
    try:
        claims = jwt.decode(
            token,
            key=key,
            algorithms=[alg],
            audience="authenticated",
            issuer=expected_issuer,
            leeway=10,
            options={
                "verify_signature": True,
                "require": ["exp", "iat", "sub", "aud", "iss"],
            },
        )
    except InvalidTokenError as exc:
        raise AuthenticationError("Invalid or expired authentication token") from exc

    try:
        user_id = UUID(str(claims["sub"]))
    except (ValueError, KeyError) as exc:
        raise AuthenticationError("Token subject is not a valid user identifier") from exc

    email = claims.get("email")
    return AuthenticatedUser(
        id=user_id,
        email=str(email) if isinstance(email, str) else None,
    )
