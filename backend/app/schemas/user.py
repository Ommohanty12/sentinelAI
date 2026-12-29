from datetime import datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class ReviewMode(StrEnum):
    BALANCED = "balanced"
    STRICT_SECURITY = "strict_security"
    PERFORMANCE = "performance"
    CLEAN_CODE = "clean_code"


class UserProfileOut(BaseModel):
    id: UUID
    email: str | None = None
    full_name: str | None = None
    avatar_url: str | None = None
    role: Literal["user", "admin"]
    onboarding_completed: bool
    review_mode: ReviewMode = ReviewMode.BALANCED
    created_at: datetime


class UpdateProfileRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    avatar_url: str | None = Field(default=None, max_length=500)
    onboarding_completed: bool | None = None
    review_mode: ReviewMode | None = None


class DeleteAccountRequest(BaseModel):
    confirmation: Literal["DELETE"]
