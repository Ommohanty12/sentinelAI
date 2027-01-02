from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, SecretStr, field_validator

from app.services.llm_gateway import AIProviderName, normalize_provider


class VerifyKeyRequest(BaseModel):
    api_key: SecretStr
    provider: str | None = None

    @field_validator("api_key")
    @classmethod
    def validate_non_empty(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("API key must not be empty")
        return value

    @field_validator("provider")
    @classmethod
    def validate_provider_alias(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return normalize_provider(value)


class ConfigureKeyRequest(VerifyKeyRequest):
    pass


class ProviderSettingRequest(VerifyKeyRequest):
    verify_only: bool = False


class VerifyKeyResponse(BaseModel):
    valid: bool
    provider: AIProviderName = "gemini"
    model: str
    latency_ms: int = 0


class ConfiguredProviderOut(BaseModel):
    provider: AIProviderName
    display_name: str
    key_status: Literal["active", "invalid", "revoked", "not_configured"]
    key_hint: str | None = None
    is_active: bool = True
    last_verified_at: datetime | None = None
    model: str = "auto"


class AIStatusResponse(BaseModel):
    configured: bool
    provider: AIProviderName = "gemini"
    active_provider: AIProviderName | None = None
    configured_providers: list[ConfiguredProviderOut] = Field(default_factory=list)
    key_status: Literal["active", "invalid", "revoked", "not_configured"]
    key_hint: str | None = None
    last_verified_at: datetime | None = None
    model: str = Field(...)
    latency_ms: int | None = None
