from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from supabase import Client

from app.db.base import extract_rows, raise_for_db_error


class ApiKeysRepository:
    """User-scoped persistence for encrypted BYOK AI credentials."""

    def __init__(self, db: Client) -> None:
        self._db = db

    def get_by_user(self, user_id: UUID, *, provider: str = "gemini") -> dict[str, Any] | None:
        try:
            res = (
                self._db.table("user_api_keys")
                .select(
                    "id, user_id, provider, encrypted_api_key, encryption_key_id, "
                    "key_hint, key_status, last_verified_at, created_at, updated_at"
                )
                .eq("user_id", str(user_id))
                .eq("provider", provider)
                .limit(1)
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "api_keys.get_by_user")
        rows = extract_rows(res)
        return rows[0] if rows else None

    def upsert_key(
        self,
        user_id: UUID,
        *,
        encrypted_api_key: str,
        encryption_key_id: str,
        key_hint: str,
        provider: str = "gemini",
    ) -> dict[str, Any]:
        now = datetime.now(UTC).isoformat()
        payload = {
            "user_id": str(user_id),
            "provider": provider,
            "encrypted_api_key": encrypted_api_key,
            "encryption_key_id": encryption_key_id,
            "key_hint": key_hint,
            "key_status": "active",
            "last_verified_at": now,
        }
        try:
            res = (
                self._db.table("user_api_keys")
                .upsert(payload, on_conflict="user_id,provider")
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "api_keys.upsert_key")
        rows = extract_rows(res)
        return rows[0] if rows else payload

    def update_status(
        self,
        user_id: UUID,
        *,
        key_status: str,
        provider: str = "gemini",
    ) -> None:
        try:
            (
                self._db.table("user_api_keys")
                .update({"key_status": key_status})
                .eq("user_id", str(user_id))
                .eq("provider", provider)
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "api_keys.update_status")

    def delete_key(self, user_id: UUID, *, provider: str = "gemini") -> bool:
        try:
            res = (
                self._db.table("user_api_keys")
                .delete()
                .eq("user_id", str(user_id))
                .eq("provider", provider)
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "api_keys.delete_key")
        return len(extract_rows(res)) > 0

    def list_keys_for_rotation(
        self,
        *,
        target_key_id: str,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        try:
            res = (
                self._db.table("user_api_keys")
                .select("id, user_id, provider, encrypted_api_key, encryption_key_id")
                .neq("encryption_key_id", target_key_id)
                .limit(limit)
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "api_keys.list_keys_for_rotation")
        return extract_rows(res)

    def update_rotated_key(
        self,
        record_id: UUID,
        user_id: UUID,
        *,
        encrypted_api_key: str,
        encryption_key_id: str,
    ) -> None:
        try:
            (
                self._db.table("user_api_keys")
                .update(
                    {
                        "encrypted_api_key": encrypted_api_key,
                        "encryption_key_id": encryption_key_id,
                    }
                )
                .eq("id", str(record_id))
                .eq("user_id", str(user_id))
                .execute()
            )
        except Exception as exc:
            raise_for_db_error(exc, "api_keys.update_rotated_key")
