import base64
import os
import uuid
from typing import Any

import pytest

from app.core.crypto import CryptoError, KeyringCryptoService, mask_api_key
from app.workers.rotate_keys import rotate_api_keys_batch


def _b64_key() -> str:
    return base64.urlsafe_b64encode(os.urandom(32)).rstrip(b"=").decode("ascii")


def test_aes_gcm_round_trip_and_unique_nonces() -> None:
    crypto = KeyringCryptoService({"k1": _b64_key()}, "k1")
    user_id = uuid.uuid4()
    secret = "AIzaSyD1234567890abcdefghijklmnopqrstuv"

    env1, kid1 = crypto.encrypt_api_key(secret, user_id=user_id)
    env2, kid2 = crypto.encrypt_api_key(secret, user_id=user_id)

    assert kid1 == "k1"
    assert kid2 == "k1"
    assert env1 != env2  # Fresh 96-bit nonce guarantees distinct ciphertexts
    assert crypto.decrypt_api_key(env1, user_id=user_id) == secret
    assert crypto.decrypt_api_key(env2, user_id=user_id) == secret


def test_aad_prevents_cross_user_decryption() -> None:
    crypto = KeyringCryptoService({"k1": _b64_key()}, "k1")
    user_a = uuid.uuid4()
    user_b = uuid.uuid4()

    envelope, _ = crypto.encrypt_api_key("AIzaSySecretForUserA1234567890", user_id=user_a)
    with pytest.raises(CryptoError):
        crypto.decrypt_api_key(envelope, user_id=user_b)


def test_key_rotation_reencrypts_cleanly() -> None:
    k1 = _b64_key()
    k2 = _b64_key()
    user_id = uuid.uuid4()
    secret = "AIzaSyRotateMe1234567890abcdef"

    crypto_v1 = KeyringCryptoService({"k1": k1}, "k1")
    old_envelope, _ = crypto_v1.encrypt_api_key(secret, user_id=user_id)

    row_id = uuid.uuid4()
    fake_store: list[dict[str, Any]] = [
        {
            "id": str(row_id),
            "user_id": str(user_id),
            "provider": "gemini",
            "encrypted_api_key": old_envelope,
            "encryption_key_id": "k1",
        }
    ]

    class FakeApiKeysRepo:
        def list_keys_for_rotation(
            self, *, target_key_id: str, limit: int = 100
        ) -> list[dict[str, Any]]:
            return [r for r in fake_store if r["encryption_key_id"] != target_key_id][:limit]

        def update_rotated_key(
            self,
            record_id: uuid.UUID,
            uid: uuid.UUID,
            *,
            encrypted_api_key: str,
            encryption_key_id: str,
        ) -> None:
            for r in fake_store:
                if r["id"] == str(record_id) and r["user_id"] == str(uid):
                    r["encrypted_api_key"] = encrypted_api_key
                    r["encryption_key_id"] = encryption_key_id

    crypto_v2 = KeyringCryptoService({"k1": k1, "k2": k2}, "k2")
    rotated = rotate_api_keys_batch(FakeApiKeysRepo(), crypto_v2, target_key_id="k2")  # type: ignore[arg-type]

    assert rotated == 1
    assert fake_store[0]["encryption_key_id"] == "k2"
    assert fake_store[0]["encrypted_api_key"].startswith("v1:k2:")

    crypto_k2_only = KeyringCryptoService({"k2": k2}, "k2")
    assert (
        crypto_k2_only.decrypt_api_key(fake_store[0]["encrypted_api_key"], user_id=user_id)
        == secret
    )


def test_mask_api_key() -> None:
    assert mask_api_key("AIzaSyD1234567890abcd") == "AIza••••abcd"
    assert mask_api_key("short") == "••••"
