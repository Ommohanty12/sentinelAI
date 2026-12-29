import base64
import json
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.encryption import EncryptionConfigError, parse_encryption_secret


class Settings(BaseSettings):
    """Application settings validated at startup."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    APP_NAME: str = "SentinelAI API"
    APP_VERSION: str = "0.1.0"
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    ENABLE_EMBEDDED_WORKER: bool = True

    FRONTEND_URL: str = Field(default="http://localhost:3000", min_length=1)

    # Supabase identity & persistence
    SUPABASE_URL: str = Field(..., min_length=1)
    SUPABASE_SERVICE_ROLE_KEY: SecretStr
    ALLOWED_JWT_ALGORITHMS: list[str] = Field(default_factory=lambda: ["ES256"])
    SUPABASE_JWT_SECRET: SecretStr | None = None

    # AES-256-GCM encryption for BYOK Gemini API keys
    ENCRYPTION_SECRET: SecretStr | None = None
    GEMINI_ENCRYPTION_KEYS: dict[str, str] = Field(default_factory=dict)
    GEMINI_ACTIVE_KEY_ID: str = Field(default="k1", min_length=1)
    GEMINI_MODEL: str = "gemini-2.5-flash"

    # GitHub App & OAuth (populated before Phase 5)
    GITHUB_APP_ID: str | None = None
    GITHUB_APP_SLUG: str | None = None
    GITHUB_CLIENT_ID: str | None = None
    GITHUB_CLIENT_SECRET: SecretStr | None = None
    GITHUB_PRIVATE_KEY: SecretStr | None = None
    GITHUB_WEBHOOK_SECRET: SecretStr | None = None
    STATE_SIGNING_SECRET: SecretStr | None = None

    @field_validator("SUPABASE_URL", "FRONTEND_URL")
    @classmethod
    def validate_http_url(cls, value: str) -> str:
        stripped = value.strip().rstrip("/")
        if not (stripped.startswith("https://") or stripped.startswith("http://")):
            raise ValueError("URL must start with http:// or https://")
        return stripped

    @field_validator("SUPABASE_SERVICE_ROLE_KEY")
    @classmethod
    def validate_non_empty_secret(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("SUPABASE_SERVICE_ROLE_KEY must not be empty")
        return value

    @field_validator("ALLOWED_JWT_ALGORITHMS")
    @classmethod
    def validate_jwt_algorithms(cls, algorithms: list[str]) -> list[str]:
        if not algorithms:
            raise ValueError("ALLOWED_JWT_ALGORITHMS must contain at least one algorithm")
        allowed = {"ES256", "RS256", "HS256"}
        normalized = [alg.strip().upper() for alg in algorithms]
        for alg in normalized:
            if alg == "NONE" or alg not in allowed:
                raise ValueError(f"Unsupported or insecure JWT algorithm: {alg}")
        return normalized

    @field_validator("ENCRYPTION_SECRET")
    @classmethod
    def validate_encryption_secret(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None
        try:
            parse_encryption_secret(value.get_secret_value())
        except EncryptionConfigError as exc:
            raise ValueError(exc.message) from exc
        return value

    @field_validator("GEMINI_ENCRYPTION_KEYS", mode="before")
    @classmethod
    def parse_encryption_keys(cls, value: object) -> dict[str, str]:
        if value is None:
            return {}
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return {}
            parsed = json.loads(raw)
        elif isinstance(value, dict):
            if not value:
                return {}
            parsed = value
        else:
            raise ValueError("GEMINI_ENCRYPTION_KEYS must be a JSON object or dict")

        if not isinstance(parsed, dict):
            raise ValueError("GEMINI_ENCRYPTION_KEYS must be a JSON object or dict")

        validated: dict[str, str] = {}
        for key_id, encoded_key in parsed.items():
            if not isinstance(key_id, str) or not key_id.strip():
                raise ValueError("Encryption key IDs must be non-empty strings")
            if not isinstance(encoded_key, str) or not encoded_key.strip():
                raise ValueError(f"Encryption key '{key_id}' must be non-empty")
            padded = encoded_key + "=" * (-len(encoded_key) % 4)
            try:
                raw_bytes = base64.urlsafe_b64decode(padded.encode("ascii"))
            except Exception as exc:
                raise ValueError(f"Encryption key '{key_id}' is not valid base64url") from exc
            if len(raw_bytes) != 32:
                raise ValueError(
                    f"Encryption key '{key_id}' must decode to 32 bytes (256 bits), "
                    f"got {len(raw_bytes)}"
                )
            validated[key_id] = encoded_key
        return validated

    @model_validator(mode="after")
    def validate_cross_fields(self) -> "Settings":
        if self.ENCRYPTION_SECRET is None and not self.GEMINI_ENCRYPTION_KEYS:
            raise ValueError(
                "ENCRYPTION_SECRET (64-char hex string) or "
                "GEMINI_ENCRYPTION_KEYS must be configured"
            )
        if (
            self.GEMINI_ENCRYPTION_KEYS
            and self.GEMINI_ACTIVE_KEY_ID not in self.GEMINI_ENCRYPTION_KEYS
        ):
            raise ValueError(
                f"GEMINI_ACTIVE_KEY_ID '{self.GEMINI_ACTIVE_KEY_ID}' "
                "must exist in GEMINI_ENCRYPTION_KEYS"
            )
        if "HS256" in self.ALLOWED_JWT_ALGORITHMS and (
            self.SUPABASE_JWT_SECRET is None
            or not self.SUPABASE_JWT_SECRET.get_secret_value().strip()
        ):
            raise ValueError("SUPABASE_JWT_SECRET is required when HS256 is enabled")
        return self

    @property
    def resolved_encryption_keys(self) -> dict[str, str]:
        """Return configured keyring, deriving the active key from ENCRYPTION_SECRET when used."""
        keys = dict(self.GEMINI_ENCRYPTION_KEYS)
        if self.ENCRYPTION_SECRET is not None:
            raw_bytes = parse_encryption_secret(self.ENCRYPTION_SECRET.get_secret_value())
            encoded = base64.urlsafe_b64encode(raw_bytes).rstrip(b"=").decode("ascii")
            keys.setdefault(self.GEMINI_ACTIVE_KEY_ID, encoded)
        return keys

    @property
    def cors_origins(self) -> list[str]:
        origins = [self.FRONTEND_URL]
        if self.ENVIRONMENT == "development":
            for local_origin in ("http://localhost:3000", "http://127.0.0.1:3000"):
                if local_origin not in origins:
                    origins.append(local_origin)
        return origins


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached validated application settings."""
    return Settings()
