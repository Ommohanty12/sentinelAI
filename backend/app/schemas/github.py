from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class GitHubInstallUrlOut(BaseModel):
    install_url: str


class GitHubConnectRequest(BaseModel):
    installation_id: int = Field(..., ge=1)
    setup_action: str = Field(default="install", max_length=40)
    code: str = Field(..., min_length=1, max_length=500)
    state: str = Field(..., min_length=10, max_length=1000)


class GitHubInstallationOut(BaseModel):
    id: UUID
    github_installation_id: int
    account_login: str
    account_type: str
    installation_status: str
    created_at: datetime


class RepositoryOut(BaseModel):
    id: UUID
    installation_id: UUID
    github_repo_id: int
    full_name: str
    default_branch: str | None = None
    visibility: str
    monitoring_enabled: bool
    total_prs_scanned: int = 0
    last_scanned_at: datetime | None = None
    created_at: datetime


class GitHubConnectResponse(BaseModel):
    installation: GitHubInstallationOut
    repositories: list[RepositoryOut]


class ToggleMonitoringRequest(BaseModel):
    monitoring_enabled: bool


class WebhookAck(BaseModel):
    status: str
    delivery_id: str | None = None
    scan_id: str | None = None
