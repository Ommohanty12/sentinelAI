from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class OverviewKPIs(BaseModel):
    total_prs_scanned: int
    total_pr_scan_runs: int
    total_sandbox_scans: int
    total_vulnerabilities: int
    critical_vulnerabilities: int
    repositories_connected: int
    total_repositories: int
    avg_scan_latency_ms: float | None = None
    total_tokens_saved: int = 0
    gemini_configured: bool
    github_connected: bool


class SeverityCountItem(BaseModel):
    severity: str
    count: int


class WeeklyActivityItem(BaseModel):
    week_start: str
    pr_scans: int
    sandbox_scans: int


class VulnerabilityTrendItem(BaseModel):
    date: str
    critical: int
    high: int
    medium: int
    low: int
    info: int


class RepositoryComparisonItem(BaseModel):
    repository_id: UUID
    repository_name: str
    total_scans: int
    total_findings: int
    critical_count: int


class CategoryDistributionItem(BaseModel):
    category: str
    count: int


class AnalyticsResponse(BaseModel):
    severity_distribution: list[SeverityCountItem] = Field(default_factory=list)
    weekly_activity: list[WeeklyActivityItem] = Field(default_factory=list)
    vulnerabilities_over_time: list[VulnerabilityTrendItem] = Field(default_factory=list)
    repository_comparison: list[RepositoryComparisonItem] = Field(default_factory=list)
    category_distribution: list[CategoryDistributionItem] = Field(default_factory=list)


class RecentActivityItem(BaseModel):
    scan_id: UUID
    scan_type: str
    repository_name: str | None = None
    language: str | None = None
    pr_number: int | None = None
    scan_status: str
    total_findings: int
    tokens_saved: int = 0
    processing_duration_ms: int | None = None
    highest_severity: str | None = None
    review_url: str | None = None
    created_at: datetime
