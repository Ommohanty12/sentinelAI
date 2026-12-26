import json
import time
import uuid
from typing import Any

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from app.core.config import Settings
from app.core.exceptions import AuthenticationError
from app.core.security import JWKSCache, verify_supabase_jwt


def _generate_ec_keypair() -> tuple[ec.EllipticCurvePrivateKey, dict[str, Any]]:
    private_key = ec.generate_private_key(ec.SECP256R1())
    jwk_json = json.loads(jwt.algorithms.ECAlgorithm.to_jwk(private_key.public_key()))
    return private_key, jwk_json


def _make_settings(
    *, algorithms: list[str] | None = None, jwt_secret: str | None = None
) -> Settings:
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_SERVICE_ROLE_KEY="service-role-key",
        GEMINI_ENCRYPTION_KEYS={"k1": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="},
        GEMINI_ACTIVE_KEY_ID="k1",
        ALLOWED_JWT_ALGORITHMS=algorithms or ["ES256"],
        SUPABASE_JWT_SECRET=jwt_secret,  # type: ignore[arg-type]
    )


def _sign_es256(
    private_key: ec.EllipticCurvePrivateKey,
    *,
    kid: str,
    sub: str,
    iss: str = "https://example.supabase.co/auth/v1",
    aud: str = "authenticated",
    exp_offset: int = 300,
) -> str:
    now = int(time.time())
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    return jwt.encode(
        {
            "sub": sub,
            "iss": iss,
            "aud": aud,
            "iat": now,
            "exp": now + exp_offset,
            "email": "dev@sentinelai.dev",
        },
        private_pem,
        algorithm="ES256",
        headers={"kid": kid},
    )


async def test_valid_es256_jwt_and_kid_rotation_refresh() -> None:
    priv_k1, jwk_k1 = _generate_ec_keypair()
    jwk_k1["kid"] = "kid-1"
    priv_k2, jwk_k2 = _generate_ec_keypair()
    jwk_k2["kid"] = "kid-2"

    jwks_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal jwks_calls
        jwks_calls += 1
        keys = [jwk_k1] if jwks_calls == 1 else [jwk_k1, jwk_k2]
        return httpx.Response(200, json={"keys": keys})

    transport = httpx.MockTransport(handler)
    cache = JWKSCache(ttl_seconds=3600, refresh_cooldown_seconds=0)
    settings = _make_settings(algorithms=["ES256"])
    user_id = str(uuid.uuid4())

    async with httpx.AsyncClient(transport=transport) as client:
        token1 = _sign_es256(priv_k1, kid="kid-1", sub=user_id)
        user1 = await verify_supabase_jwt(
            token1, settings=settings, http_client=client, jwks_cache=cache
        )
        assert str(user1.id) == user_id
        assert jwks_calls == 1

        # Token signed with newly rotated kid-2 triggers single JWKS refresh
        token2 = _sign_es256(priv_k2, kid="kid-2", sub=user_id)
        user2 = await verify_supabase_jwt(
            token2, settings=settings, http_client=client, jwks_cache=cache
        )
        assert str(user2.id) == user_id
        assert jwks_calls == 2


async def test_rejects_algorithm_confusion_and_alg_none() -> None:
    settings = _make_settings(algorithms=["ES256"])
    sub = str(uuid.uuid4())
    now = int(time.time())

    hs_token = jwt.encode(
        {
            "sub": sub,
            "iss": "https://example.supabase.co/auth/v1",
            "aud": "authenticated",
            "iat": now,
            "exp": now + 300,
        },
        "some-secret",
        algorithm="HS256",
    )
    with pytest.raises(AuthenticationError):
        await verify_supabase_jwt(hs_token, settings=settings)

    none_token = jwt.encode(
        {
            "sub": sub,
            "iss": "https://example.supabase.co/auth/v1",
            "aud": "authenticated",
            "iat": now,
            "exp": now + 300,
        },
        "",
        algorithm="none",
    )
    with pytest.raises(AuthenticationError):
        await verify_supabase_jwt(none_token, settings=settings)


async def test_rejects_wrong_issuer_audience_and_expired_token() -> None:
    priv_k1, jwk_k1 = _generate_ec_keypair()
    jwk_k1["kid"] = "kid-1"
    transport = httpx.MockTransport(lambda _r: httpx.Response(200, json={"keys": [jwk_k1]}))
    cache = JWKSCache()
    settings = _make_settings(algorithms=["ES256"])
    sub = str(uuid.uuid4())

    async with httpx.AsyncClient(transport=transport) as client:
        bad_iss = _sign_es256(priv_k1, kid="kid-1", sub=sub, iss="https://evil.example.com/auth/v1")
        with pytest.raises(AuthenticationError):
            await verify_supabase_jwt(
                bad_iss, settings=settings, http_client=client, jwks_cache=cache
            )

        bad_aud = _sign_es256(priv_k1, kid="kid-1", sub=sub, aud="wrong-aud")
        with pytest.raises(AuthenticationError):
            await verify_supabase_jwt(
                bad_aud, settings=settings, http_client=client, jwks_cache=cache
            )

        expired = _sign_es256(priv_k1, kid="kid-1", sub=sub, exp_offset=-120)
        with pytest.raises(AuthenticationError):
            await verify_supabase_jwt(
                expired, settings=settings, http_client=client, jwks_cache=cache
            )
