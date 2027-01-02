import base64
import os
from uuid import UUID

from cryptography.exceptions import InvalidTag
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import Settings, get_settings
from app.core.encryption import (
    PAYLOAD_PREFIX as GCM_HEX_PREFIX,
)
from app.core.encryption import (
    EncryptionConfigError,
    EncryptionError,
    decrypt_secret,
)
from app.core.exceptions import SentinelError


class CryptoError(SentinelError):
    def __init__(self, message: str = "Unable to process encrypted credential") -> None:
        super().__init__(message, status_code=500, error_code="CRYPTO_ERROR")


def _decode_base64url_key(encoded: str) -> bytes:
    padded = encoded + "=" * (-len(encoded) % 4)
    raw = base64.urlsafe_b64decode(padded.encode("ascii"))
    if len(raw) != 32:
        raise CryptoError("Invalid AES-256 key length")
    return raw


def _b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64u_decode(data: str) -> bytes:
    padded = data + "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(padded.encode("ascii"))


def mask_api_key(plaintext_key: str) -> str:
    """Return a non-secret masked hint for UI and audit metadata."""
    cleaned = plaintext_key.strip()
    if len(cleaned) <= 8:
        return "••••"
    return f"{cleaned[:4]}••••{cleaned[-4:]}"


class KeyringCryptoService:
    """AES-256-GCM authenticated encryption with 96-bit nonces, AAD binding, and key rotation."""

    VERSION = "v1"

    def __init__(
        self,
        keys_by_id: dict[str, str],
        active_key_id: str,
        *,
        encryption_secret_hex: str | None = None,
    ) -> None:
        if active_key_id not in keys_by_id:
            raise CryptoError(f"Active key ID '{active_key_id}' not found in keyring")
        self._keyring: dict[str, bytes] = {
            kid: _decode_base64url_key(encoded) for kid, encoded in keys_by_id.items()
        }
        self._active_key_id = active_key_id
        self._encryption_secret_hex = encryption_secret_hex

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> "KeyringCryptoService":
        cfg = settings or get_settings()
        keys = cfg.resolved_encryption_keys
        if not keys:
            raise CryptoError("ENCRYPTION_SECRET or GEMINI_ENCRYPTION_KEYS is not configured")
        secret_hex = (
            cfg.ENCRYPTION_SECRET.get_secret_value() if cfg.ENCRYPTION_SECRET is not None else None
        )
        return cls(keys, cfg.GEMINI_ACTIVE_KEY_ID, encryption_secret_hex=secret_hex)

    @property
    def active_key_id(self) -> str:
        return self._active_key_id

    @staticmethod
    def _build_aad(user_id: UUID, provider: str) -> bytes:
        return f"{user_id}:{provider}".encode()

    def encrypt_api_key(
        self,
        plaintext_key: str,
        *,
        user_id: UUID,
        provider: str = "gemini",
        key_id: str | None = None,
    ) -> tuple[str, str]:
        """Encrypt plaintext API key with a fresh 96-bit nonce and user_id:provider AAD."""
        chosen_key_id = key_id or self._active_key_id
        raw_key = self._keyring.get(chosen_key_id)
        if raw_key is None:
            raise CryptoError("Configured encryption key ID is unavailable")

        nonce = os.urandom(12)  # 96-bit unique nonce
        aad = self._build_aad(user_id, provider)
        ciphertext = AESGCM(raw_key).encrypt(nonce, plaintext_key.encode("utf-8"), aad)
        envelope = (
            f"{self.VERSION}:{chosen_key_id}:{_b64u_encode(nonce)}:{_b64u_encode(ciphertext)}"
        )
        return envelope, chosen_key_id

    def decrypt_api_key(
        self,
        envelope: str,
        *,
        user_id: UUID,
        provider: str = "gemini",
    ) -> str:
        """Decrypt envelope verifying version, key_id, GCM/Fernet tag, and user_id:provider AAD."""
        if envelope.startswith("fernet:"):
            parts = envelope.split(":", 2)
            if len(parts) != 3:
                raise CryptoError("Malformed encrypted Fernet credential envelope")
            _, key_id, token = parts
            raw_key = self._keyring.get(key_id)
            if raw_key is None:
                raise CryptoError(f"Decryption key '{key_id}' is not present in keyring")
            try:
                fernet_key = base64.urlsafe_b64encode(raw_key)
                return Fernet(fernet_key).decrypt(token.encode("ascii")).decode("utf-8")
            except (InvalidToken, ValueError) as exc:
                raise CryptoError("Credential integrity verification failed") from exc

        if envelope.startswith(f"{GCM_HEX_PREFIX}:"):
            aad = self._build_aad(user_id, provider)
            secret_hex = self._encryption_secret_hex or self._keyring[self._active_key_id].hex()
            try:
                return decrypt_secret(envelope, secret_hex=secret_hex, aad=aad)
            except (EncryptionConfigError, EncryptionError) as exc:
                raise CryptoError(exc.message) from exc

        parts = envelope.split(":")
        if len(parts) != 4 or parts[0] != self.VERSION:
            raise CryptoError("Malformed encrypted credential envelope")

        _, key_id, nonce_b64, ct_b64 = parts
        raw_key = self._keyring.get(key_id)
        if raw_key is None:
            raise CryptoError(f"Decryption key '{key_id}' is not present in keyring")

        try:
            nonce = _b64u_decode(nonce_b64)
            ciphertext = _b64u_decode(ct_b64)
            aad = self._build_aad(user_id, provider)
            plaintext_bytes = AESGCM(raw_key).decrypt(nonce, ciphertext, aad)
        except (InvalidTag, ValueError) as exc:
            raise CryptoError("Credential integrity verification failed") from exc

        return plaintext_bytes.decode("utf-8")
