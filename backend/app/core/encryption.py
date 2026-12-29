import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.exceptions import SentinelError

ENCRYPTION_SECRET_BYTES = 32
ENCRYPTION_SECRET_HEX_LENGTH = ENCRYPTION_SECRET_BYTES * 2
GCM_IV_BYTES = 12
GCM_TAG_BYTES = 16
PAYLOAD_PREFIX = "gcm:v1"


class EncryptionConfigError(SentinelError):
    """Raised when ENCRYPTION_SECRET is missing or not a valid 32-byte hex string."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=500, error_code="ENCRYPTION_CONFIG_ERROR")


class EncryptionError(SentinelError):
    """Raised when AES-256-GCM encryption or decryption fails."""

    def __init__(self, message: str = "Unable to process encrypted credential") -> None:
        super().__init__(message, status_code=500, error_code="CRYPTO_ERROR")


def parse_encryption_secret(secret_hex: str | None = None) -> bytes:
    """Validate and decode a 32-byte (64-char) hex ENCRYPTION_SECRET."""
    raw_secret = secret_hex if secret_hex is not None else os.environ.get("ENCRYPTION_SECRET")
    if raw_secret is None or not raw_secret.strip():
        raise EncryptionConfigError(
            "ENCRYPTION_SECRET environment variable is missing. "
            "Provide a 32-byte (64-character) hexadecimal secret."
        )

    cleaned = raw_secret.strip()
    if len(cleaned) != ENCRYPTION_SECRET_HEX_LENGTH:
        raise EncryptionConfigError(
            f"ENCRYPTION_SECRET must be a {ENCRYPTION_SECRET_HEX_LENGTH}-character hex string "
            f"(32 bytes), got {len(cleaned)} characters."
        )

    try:
        key_bytes = bytes.fromhex(cleaned)
    except ValueError as exc:
        raise EncryptionConfigError(
            "ENCRYPTION_SECRET must contain only valid hexadecimal characters (0-9, a-f)."
        ) from exc

    if len(key_bytes) != ENCRYPTION_SECRET_BYTES:
        raise EncryptionConfigError(
            f"ENCRYPTION_SECRET must decode to {ENCRYPTION_SECRET_BYTES} bytes."
        )
    return key_bytes


def encrypt_secret(
    plaintext: str,
    *,
    secret_hex: str | None = None,
    aad: bytes | None = None,
) -> str:
    """Encrypt plaintext using AES-256-GCM with a random 96-bit IV and 128-bit auth tag."""
    key = parse_encryption_secret(secret_hex)
    iv = os.urandom(GCM_IV_BYTES)
    combined = AESGCM(key).encrypt(iv, plaintext.encode("utf-8"), aad)
    ciphertext, auth_tag = combined[:-GCM_TAG_BYTES], combined[-GCM_TAG_BYTES:]
    return f"{PAYLOAD_PREFIX}:{iv.hex()}:{auth_tag.hex()}:{ciphertext.hex()}"


def decrypt_secret(
    encrypted_payload: str,
    *,
    secret_hex: str | None = None,
    aad: bytes | None = None,
) -> str:
    """Decrypt a gcm:v1:<iv_hex>:<tag_hex>:<ciphertext_hex> payload and verify its GCM auth tag."""
    key = parse_encryption_secret(secret_hex)
    parts = encrypted_payload.split(":")
    if len(parts) != 5 or f"{parts[0]}:{parts[1]}" != PAYLOAD_PREFIX:
        raise EncryptionError("Malformed encrypted credential payload")

    _, _, iv_hex, tag_hex, ct_hex = parts
    try:
        iv = bytes.fromhex(iv_hex)
        auth_tag = bytes.fromhex(tag_hex)
        ciphertext = bytes.fromhex(ct_hex)
    except ValueError as exc:
        raise EncryptionError("Malformed hexadecimal fields in encrypted payload") from exc

    if len(iv) != GCM_IV_BYTES or len(auth_tag) != GCM_TAG_BYTES:
        raise EncryptionError("Invalid IV or authentication tag length in encrypted payload")

    try:
        plaintext_bytes = AESGCM(key).decrypt(iv, ciphertext + auth_tag, aad)
    except InvalidTag as exc:
        raise EncryptionError("Credential integrity verification failed") from exc

    return plaintext_bytes.decode("utf-8")
