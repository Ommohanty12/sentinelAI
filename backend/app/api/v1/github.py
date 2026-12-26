from typing import Annotated
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, Request

from app.api.deps import get_current_user
from app.core.rate_limit import enforce_shared_rate_limit
from app.core.security import AuthenticatedUser
from app.db.audit_repo import AuditRepository
from app.db.client import get_supabase_client
from app.db.github_repo import GitHubRepositoryStore
from app.schemas.audit import AuditEventType
from app.schemas.common import ApiResponse
from app.schemas.github import (
    GitHubConnectRequest,
    GitHubConnectResponse,
    GitHubInstallationOut,
    GitHubInstallUrlOut,
    RepositoryOut,
    ToggleMonitoringRequest,
)
from app.services.audit_service import AuditService
from app.services.github_auth import GitHubAuthService
from app.services.github_client import GitHubClient

router = APIRouter(prefix="/github", tags=["github"])


def _get_http_client(request: Request) -> httpx.AsyncClient:
    return request.app.state.http_client  # type: ignore[no-any-return]


@router.get("/install-url", response_model=ApiResponse[GitHubInstallUrlOut])
async def get_github_install_url(
    request: Request,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> ApiResponse[GitHubInstallUrlOut]:
    db = get_supabase_client()
    auth_service = GitHubAuthService(
        http_client=_get_http_client(request),
        repo=GitHubRepositoryStore(db),
    )
    url = auth_service.create_install_url(user_id=current_user.id)
    return ApiResponse(
        success=True,
        message="GitHub App installation URL generated",
        data=GitHubInstallUrlOut(install_url=url),
    )


@router.post("/connect", response_model=ApiResponse[GitHubConnectResponse])
async def connect_github_installation(
    payload: GitHubConnectRequest,
    request: Request,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> ApiResponse[GitHubConnectResponse]:
    await enforce_shared_rate_limit(
        bucket_key=f"github_connect:{current_user.id}",
        limit=10,
        window_seconds=60,
    )
    db = get_supabase_client()
    repo_store = GitHubRepositoryStore(db)
    http_client = _get_http_client(request)
    auth_service = GitHubAuthService(http_client=http_client, repo=repo_store)
    audit = AuditService(AuditRepository(db))

    auth_service.verify_and_consume_state(state_param=payload.state, user_id=current_user.id)
    inst_info = await auth_service.exchange_oauth_code_and_verify_installation(
        code=payload.code,
        github_installation_id=payload.installation_id,
    )

    account = inst_info.get("account", {})
    saved_inst = repo_store.upsert_installation(
        current_user.id,
        github_installation_id=payload.installation_id,
        github_account_id=int(account["id"]),
        account_login=str(account["login"]),
        account_type=str(account["type"]),
    )
    inst_token = await auth_service.get_installation_token(payload.installation_id)
    gh_repos = await GitHubClient(http_client).list_installation_repositories(token=inst_token)
    saved_repos = repo_store.upsert_repositories(
        current_user.id,
        installation_uuid=UUID(str(saved_inst["id"])),
        repos=gh_repos,
    )

    audit.log(
        user_id=current_user.id,
        event_type=AuditEventType.GITHUB_APP_INSTALLED,
        description=f"Connected GitHub installation for {saved_inst['account_login']}",
        metadata={"github_installation_id": payload.installation_id},
    )
    for r in saved_repos:
        audit.log(
            user_id=current_user.id,
            event_type=AuditEventType.REPOSITORY_CONNECTED,
            description=f"Connected repository {r['full_name']}",
            metadata={"repository_id": str(r["id"]), "full_name": r["full_name"]},
        )

    return ApiResponse(
        success=True,
        message="GitHub installation and repositories connected",
        data=GitHubConnectResponse(
            installation=GitHubInstallationOut(**saved_inst),
            repositories=[RepositoryOut(**r) for r in saved_repos],
        ),
    )


@router.get("/installations", response_model=ApiResponse[list[GitHubInstallationOut]])
async def list_installations(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> ApiResponse[list[GitHubInstallationOut]]:
    rows = GitHubRepositoryStore(get_supabase_client()).list_installations(current_user.id)
    return ApiResponse(
        success=True,
        message="GitHub installations retrieved",
        data=[GitHubInstallationOut(**r) for r in rows],
    )


@router.get("/repositories", response_model=ApiResponse[list[RepositoryOut]])
async def list_repositories(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> ApiResponse[list[RepositoryOut]]:
    rows = GitHubRepositoryStore(get_supabase_client()).list_repositories(current_user.id)
    return ApiResponse(
        success=True,
        message="Connected repositories retrieved",
        data=[RepositoryOut(**r) for r in rows],
    )


@router.patch("/repositories/{repository_id}", response_model=ApiResponse[RepositoryOut])
async def toggle_repository_monitoring(
    repository_id: UUID,
    payload: ToggleMonitoringRequest,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> ApiResponse[RepositoryOut]:
    row = GitHubRepositoryStore(get_supabase_client()).set_monitoring(
        repository_id,
        current_user.id,
        monitoring_enabled=payload.monitoring_enabled,
    )
    return ApiResponse(
        success=True,
        message="Repository monitoring updated",
        data=RepositoryOut(**row),
    )


@router.delete("/repositories/{repository_id}", response_model=ApiResponse[dict[str, bool]])
async def disconnect_repository(
    repository_id: UUID,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> ApiResponse[dict[str, bool]]:
    db = get_supabase_client()
    removed = GitHubRepositoryStore(db).delete_repository(repository_id, current_user.id)
    AuditService(AuditRepository(db)).log(
        user_id=current_user.id,
        event_type=AuditEventType.REPOSITORY_DISCONNECTED,
        description=f"Disconnected repository {removed['full_name']}",
        metadata={"repository_id": str(repository_id)},
    )
    return ApiResponse(
        success=True,
        message="Repository disconnected",
        data={"disconnected": True},
    )
