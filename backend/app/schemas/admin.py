from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.schemas.common import PaginationMeta


class AdminMetricsOut(BaseModel):
    total_users: int
    active_users_30d: int
    total_completed_scans: int
    total_pr_scans: int
    total_sandbox_scans: int
    total_findings: int
    failed_scans: int
    avg_latency_ms: float | None = None


class AdminWebhookEventOut(BaseModel):
    id: UUID
    delivery_id: str
    github_installation_id: int | None = None
    github_repo_id: int | None = None
    event_type: str
    action: str | None = None
    processing_status: str
    error_message: str | None = None
    received_at: datetime
    processed_at: datetime | None = None


class AdminWebhookEventListOut(BaseModel):
    items: list[AdminWebhookEventOut]
    pagination: PaginationMeta


class AdminHealthOut(BaseModel):
    status: str
    db_latency_ms: float
    pending_jobs: int
    stale_jobs: int
