import argparse
import logging
from uuid import UUID

from app.core.config import get_settings
from app.core.crypto import KeyringCryptoService
from app.core.logging import configure_logging
from app.db.api_keys_repo import ApiKeysRepository
from app.db.client import get_supabase_client

logger = logging.getLogger(__name__)


def rotate_api_keys_batch(
    repo: ApiKeysRepository,
    crypto: KeyringCryptoService,
    *,
    target_key_id: str | None = None,
    batch_size: int = 100,
) -> int:
    """Re-encrypt user Gemini keys to target key ID without logging secrets."""
    chosen_target = target_key_id or crypto.active_key_id
    rotated_count = 0

    while True:
        rows = repo.list_keys_for_rotation(target_key_id=chosen_target, limit=batch_size)
        if not rows:
            break

        for row in rows:
            record_id = UUID(str(row["id"]))
            user_id = UUID(str(row["user_id"]))
            provider = str(row["provider"])
            plaintext = crypto.decrypt_api_key(
                str(row["encrypted_api_key"]),
                user_id=user_id,
                provider=provider,
            )
            new_envelope, new_key_id = crypto.encrypt_api_key(
                plaintext,
                user_id=user_id,
                provider=provider,
                key_id=chosen_target,
            )
            repo.update_rotated_key(
                record_id,
                user_id,
                encrypted_api_key=new_envelope,
                encryption_key_id=new_key_id,
            )
            rotated_count += 1

    return rotated_count


def main() -> None:
    parser = argparse.ArgumentParser(description="Rotate encrypted BYOK Gemini API keys.")
    parser.add_argument("--target-key-id", default=None, help="Target key ID in keyring")
    args = parser.parse_args()

    settings = get_settings()
    configure_logging(settings.LOG_LEVEL)
    crypto = KeyringCryptoService.from_settings(settings)
    repo = ApiKeysRepository(get_supabase_client())
    count = rotate_api_keys_batch(repo, crypto, target_key_id=args.target_key_id)
    logger.info("Rotated %d encrypted API key record(s)", count)


if __name__ == "__main__":
    main()
