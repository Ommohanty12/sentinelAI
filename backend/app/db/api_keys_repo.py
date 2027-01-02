import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from supabase import Client

from app.db.base import extract_rows, is_missing_column_error, raise_for_db_error

logger = logging.getLogger(__name__)


class ApiKeysRepository:
    """User-scoped persistence for encrypted multi-provider BYOK AI credentials."""

    def __init__(self, db: Client) -> None:
        self._db = db

    def get_by_user(self, user_id: UUID, *, provider: str = "gemini") -> dict[str, Any] | None:
        full_cols = (
            "id, user_id, provider, encrypted_api_key, encryption_key_id, "
            "key_hint, key_status, is_active, last_verified_at, created_at, updated_at"
        )
        legacy_cols = (
            "id, user_id, provider, encrypted_api_key, encryption_key_id, "
            "key_hint, key_status, last_verified_at, created_at, updated_at"
        )
        try:
            res = (
                self._db.table("user_api_keys")
                .select(full_cols)
                .eq("user_id", str(user_id))
                .eq("provider", provider)
                .limit(1)
                .execute()
            )
        except Exception as exc:
            if not is_missing_column_error(exc, "is_active"):
                raise_for_db_error(exc, "api_keys.get_by_user")
            try:
                res = (
                    self._db.table("user_api_keys")
                    .select(legacy_cols)
                    .eq("user_id", str(user_id))
                    .eq("provider", provider)
                    .limit(1)
                    .execute()
                )
            except Exception as fallback_exc:
                raise_for_db_error(fallback_exc, "api_keys.get_by_user")
        rows = extract_rows(res)
        if not rows:
            return None
        row = rows[0]
        row.setdefault("is_active", True)
        return row

    def list_by_user(self, user_id: UUID) -> list[dict[str, Any]]:
        full_cols = (
            "id, user_id, provider, encrypted_api_key, encryption_key_id, "
            "key_hint, key_status, is_active, last_verified_at, created_at, updated_at"
        )
        legacy_cols = (
            "id, user_id, provider, encrypted_api_key, encryption_key_id, "
            "key_hint, key_status, last_verified_at, created_at, updated_at"
        )
        try:
            res = (
                self._db.table("user_api_keys")
                .select(full_cols)
                .eq("user_id", str(user_id))
                .order("updated_at", desc=True)
                .execute()
            )
        except Exception as exc:
            if not is_missing_column_error(exc, "is_active"):
                raise_for_db_error(exc, "api_keys.list_by_user")
            try:
                res = (
                    self._db.table("user_api_keys")
                    .select(legacy_cols)
                    .eq("user_id", str(user_id))
                    .order("updated_at", desc=True)
                    .execute()
                )
            except Exception as fallback_exc:
                raise_for_db_error(fallback_exc, "api_keys.list_by_user")
        rows = extract_rows(res)
        for row in rows:
            row.setdefault("is_active", True)
        return rows

    def get_active_for_user(self, user_id: UUID) -> dict[str, Any] | None:
        rows = [r for r in self.list_by_user(user_id) if r.get("key_status") == "active"]
        if not rows:
            return None
        for row in rows:
            if row.get("is_active", True):
                return row
        return rows[0]

    def upsert_key(
        self,
        user_id: UUID,
        *,
        encrypted_api_key: str,
        encryption_key_id: str,
        key_hint: str,
        provider: str = "gemini",
        is_active: bool = True,
    ) -> dict[str, Any]:
        now = datetime.now(UTC).isoformat()
        payload: dict[str, Any] = {
            "user_id": str(user_id),
            "provider": provider,
            "encrypted_api_key": encrypted_api_key,
            "encryption_key_id": encryption_key_id,
            "key_hint": key_hint,
            "key_status": "active",
            "is_active": is_active,
            "last_verified_at": now,
        }
        try:
            if is_active:
                try:
                    (
                        self._db.table("user_api_keys")
                        .update({"is_active": False})
                        .eq("user_id", str(user_id))
                        .neq("provider", provider)
                        .execute()
                    )
                except Exception as exc:
                    if not is_missing_column_error(exc, "is_active"):
                        logger.warning("Could not deactivate other providers: %s", exc)
            res = (
                self._db.table("user_api_keys")
                .upsert(payload, on_conflict="user_id,provider")
                .execute()
            )
        except Exception as exc:
            if not is_missing_column_error(exc, "is_active"):
                raise_for_db_error(exc, "api_keys.upsert_key")
            legacy_payload = {k: v for k, v in payload.items() if k != "is_active"}
            try:
                res = (
                    self._db.table("user_api_keys")
                    .upsert(legacy_payload, on_conflict="user_id,provider")
                    .execute()
                )
            except Exception as fallback_exc:
                raise_for_db_error(fallback_exc, "api_keys.upsert_key")
        rows = extract_rows(res)
        result = rows[0] if rows else payload
        result.setdefault("is_active", is_active)
        return result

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

    def delete_key(self, user_id: UUID, *, provider: str | None = "gemini") -> bool:
        try:
            query = self._db.table("user_api_keys").delete().eq("user_id", str(user_id))
            if provider is not None:
                query = query.eq("provider", provider)
            res = query.execute()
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
