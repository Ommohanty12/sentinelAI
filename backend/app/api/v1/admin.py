from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import require_admin
from app.core.security import AuthenticatedUser
from app.db.admin_repo import AdminRepository
from app.db.client import get_supabase_client
from app.schemas.admin import AdminHealthOut, AdminMetricsOut, AdminWebhookEventListOut
from app.schemas.common import ApiResponse
from app.services.admin_service import AdminService

router = APIRouter(prefix="/admin", tags=["admin"])


def _build_admin_service() -> AdminService:
    return AdminService(AdminRepository(get_supabase_client()))


@router.get("/metrics", response_model=ApiResponse[AdminMetricsOut])
async def get_admin_metrics(
    _admin: Annotated[AuthenticatedUser, Depends(require_admin)],
) -> ApiResponse[AdminMetricsOut]:
    return ApiResponse(
        success=True,
        message="Platform metrics retrieved",
        data=_build_admin_service().get_metrics(),
    )


@router.get("/webhook-events", response_model=ApiResponse[AdminWebhookEventListOut])
async def get_admin_webhook_events(
    _admin: Annotated[AuthenticatedUser, Depends(require_admin)],
    status: Annotated[str | None, Query(max_length=40)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ApiResponse[AdminWebhookEventListOut]:
    return ApiResponse(
        success=True,
        message="Webhook diagnostics retrieved",
        data=_build_admin_service().list_webhook_events(
            status=status, page=page, page_size=page_size
        ),
    )


@router.get("/health", response_model=ApiResponse[AdminHealthOut])
async def get_admin_health(
    _admin: Annotated[AuthenticatedUser, Depends(require_admin)],
) -> ApiResponse[AdminHealthOut]:
    return ApiResponse(
        success=True,
        message="System health retrieved",
        data=_build_admin_service().get_health(),
    )
