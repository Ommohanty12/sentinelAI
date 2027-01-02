from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class AuditEventType(StrEnum):
    USER_REGISTERED = "user_registered"
    GEMINI_KEY_CONFIGURED = "gemini_key_configured"
    GEMINI_KEY_VERIFICATION_FAILED = "gemini_key_verification_failed"
    GEMINI_KEY_DELETED = "gemini_key_deleted"
    AI_PROVIDER_CONFIGURED = "ai_provider_configured"
    AI_PROVIDER_VERIFICATION_FAILED = "ai_provider_verification_failed"
    AI_PROVIDER_DELETED = "ai_provider_deleted"
    FINDING_DISMISSED = "finding_dismissed"
    GITHUB_APP_INSTALLED = "github_app_installed"
    REPOSITORY_CONNECTED = "repository_connected"
    REPOSITORY_DISCONNECTED = "repository_disconnected"
    PR_SCAN_STARTED = "pr_scan_started"
    PR_SCAN_COMPLETED = "pr_scan_completed"
    PR_SCAN_FAILED = "pr_scan_failed"
    GITHUB_REVIEW_POSTED = "github_review_posted"


class AuditLogItem(BaseModel):
    id: UUID
    event_type: str
    description: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
