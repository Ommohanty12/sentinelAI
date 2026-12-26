from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, SecretStr, field_validator


class VerifyKeyRequest(BaseModel):
    api_key: SecretStr

    @field_validator("api_key")
    @classmethod
    def validate_non_empty(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("API key must not be empty")
        return value


class ConfigureKeyRequest(VerifyKeyRequest):
    pass


class VerifyKeyResponse(BaseModel):
    valid: bool
    model: str


class AIStatusResponse(BaseModel):
    configured: bool
    provider: Literal["gemini"] = "gemini"
    key_status: Literal["active", "invalid", "revoked", "not_configured"]
    key_hint: str | None = None
    last_verified_at: datetime | None = None
    model: str = Field(...)
