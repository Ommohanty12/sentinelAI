import hashlib
import hmac

import pytest

from app.core.exceptions import AuthenticationError
from app.services.webhook_service import verify_github_signature


def _sign(body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def test_valid_github_signature_passes() -> None:
    body = b'{"action":"opened"}'
    secret = "super-webhook-secret"
    verify_github_signature(
        raw_body=body,
        signature_header=_sign(body, secret),
        webhook_secret=secret,
    )


def test_invalid_or_missing_signature_raises_401() -> None:
    body = b'{"action":"opened"}'
    with pytest.raises(AuthenticationError):
        verify_github_signature(
            raw_body=body,
            signature_header=None,
            webhook_secret="secret",
        )
    with pytest.raises(AuthenticationError):
        verify_github_signature(
            raw_body=body,
            signature_header="sha256=deadbeef",
            webhook_secret="secret",
        )
