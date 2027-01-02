from datetime import datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class SeverityLevel(StrEnum):
    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    INFO = "Info"


class ScanStatus(StrEnum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"


class ScanType(StrEnum):
    SANDBOX = "sandbox"
    GITHUB_PR = "github_pr"


class SupportedLanguage(StrEnum):
    PYTHON = "python"
    JAVASCRIPT = "javascript"
    TYPESCRIPT = "typescript"
    JAVA = "java"
    PHP = "php"


LANGUAGE_TO_VIRTUAL_PATH: dict[SupportedLanguage, str] = {
    SupportedLanguage.PYTHON: "sandbox.py",
    SupportedLanguage.JAVASCRIPT: "sandbox.js",
    SupportedLanguage.TYPESCRIPT: "sandbox.ts",
    SupportedLanguage.JAVA: "Sandbox.java",
    SupportedLanguage.PHP: "sandbox.php",
}

ALLOWED_CATEGORIES: tuple[str, ...] = (
    "SQL Injection",
    "Cross-Site Scripting",
    "Command Injection",
    "Hardcoded Credentials",
    "Sensitive Information Exposure",
    "Broken Authentication",
    "Broken Authorization",
    "Insecure Direct Object References",
    "Path Traversal",
    "Server-Side Request Forgery",
    "Insecure Deserialization",
    "Unsafe File Upload",
    "Cryptographic Misconfiguration",
    "Security-Relevant Logic Errors",
    "Logic Bug",
    "Edge Case",
    "Other",
)


class SecurityFinding(BaseModel):
    category: str = Field(..., min_length=2, max_length=100)
    severity: SeverityLevel
    title: str = Field(..., min_length=3, max_length=160)
    file_path: str = Field(..., min_length=1, max_length=500)
    line_start: int | None = Field(default=None, ge=1)
    line_end: int | None = Field(default=None, ge=1)
    description: str = Field(..., min_length=10, max_length=2000)
    evidence: str = Field(..., min_length=1, max_length=1000)
    recommendation: str = Field(..., min_length=10, max_length=2000)
    suggested_fix_code: str | None = Field(default=None, max_length=4000)
    confidence: float = Field(..., ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_line_range(self) -> "SecurityFinding":
        if self.line_start is None:
            self.line_end = None
        elif self.line_end is not None and self.line_end < self.line_start:
            self.line_end = self.line_start
        return self


class LLMReviewFinding(BaseModel):
    """Structured stage-1 finding schema enforced on multi-provider LLM JSON output."""

    file_path: str = Field(..., min_length=1, max_length=500)
    line_number: int | None = Field(default=None, ge=1)
    severity: SeverityLevel
    category: str = Field(..., min_length=2, max_length=100)
    issue_summary: str = Field(..., min_length=5, max_length=2000)
    suggested_fix_code: str | None = Field(default=None, max_length=4000)
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    evidence: str | None = Field(default=None, max_length=1000)
    title: str | None = Field(default=None, max_length=160)


class LLMReviewResponse(BaseModel):
    summary: str = Field(..., min_length=5, max_length=2000)
    findings: list[LLMReviewFinding] = Field(default_factory=list)


class SecurityScanResponse(BaseModel):
    summary: str = Field(..., min_length=5, max_length=2000)
    findings: list[SecurityFinding] = Field(default_factory=list)
    total_findings: int = Field(..., ge=0)
    scan_status: Literal["completed", "partial"] = "completed"
    tokens_saved: int = Field(default=0, ge=0)
    provider: str = "gemini"
    model_used: str | None = None
    tokens_used: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def reconcile_counts(self) -> "SecurityScanResponse":
        self.total_findings = len(self.findings)
        return self


class SandboxScanRequest(BaseModel):
    language: SupportedLanguage
    code: str = Field(..., min_length=1, max_length=51_200)


class PersistedFindingOut(SecurityFinding):
    id: UUID
    fingerprint: str
    github_comment_id: int | None = None
    dismissed: bool = False
    dismissed_at: datetime | None = None
    created_at: datetime


class ScanResultOut(BaseModel):
    id: UUID
    repository_id: UUID | None = None
    repository_name: str | None = None
    scan_type: ScanType
    language: str | None = None
    pr_number: int | None = None
    pr_title: str | None = None
    head_sha: str | None = None
    scan_status: ScanStatus
    provider: str = "gemini"
    model_used: str | None = None
    summary: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    total_findings: int
    highest_severity: SeverityLevel | None = None
    processing_duration_ms: int | None = None
    tokens_saved: int = 0
    tokens_used: int = 0
    review_posted: bool = False
    review_url: str | None = None
    created_at: datetime
    completed_at: datetime | None = None
    findings: list[PersistedFindingOut] = Field(default_factory=list)
