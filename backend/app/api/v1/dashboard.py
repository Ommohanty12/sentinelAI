from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_user
from app.core.security import AuthenticatedUser
from app.db.analytics_repo import AnalyticsRepository
from app.db.client import get_supabase_client
from app.schemas.common import ApiResponse
from app.schemas.dashboard import AnalyticsResponse, OverviewKPIs, RecentActivityItem
from app.services.dashboard_service import DashboardService

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


def _build_dashboard_service() -> DashboardService:
    return DashboardService(AnalyticsRepository(get_supabase_client()))


@router.get("/overview", response_model=ApiResponse[OverviewKPIs])
async def get_dashboard_overview(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    scan_type: Annotated[Literal["github_pr", "sandbox", "all"], Query()] = "github_pr",
) -> ApiResponse[OverviewKPIs]:
    data = _build_dashboard_service().get_overview(current_user.id, scan_type=scan_type)
    return ApiResponse(success=True, message="Dashboard overview retrieved", data=data)


@router.get("/analytics", response_model=ApiResponse[AnalyticsResponse])
async def get_dashboard_analytics(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    scan_type: Annotated[Literal["github_pr", "sandbox", "all"], Query()] = "all",
    repository_id: Annotated[UUID | None, Query()] = None,
    date_from: Annotated[str | None, Query(alias="from")] = None,
    date_to: Annotated[str | None, Query(alias="to")] = None,
) -> ApiResponse[AnalyticsResponse]:
    data = _build_dashboard_service().get_analytics(
        current_user.id,
        scan_type=scan_type,
        repository_id=repository_id,
        date_from=date_from,
        date_to=date_to,
    )
    return ApiResponse(success=True, message="Security analytics retrieved", data=data)


@router.get("/activity", response_model=ApiResponse[list[RecentActivityItem]])
async def get_recent_activity(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
) -> ApiResponse[list[RecentActivityItem]]:
    items = _build_dashboard_service().get_recent_activity(current_user.id, limit=limit)
    return ApiResponse(success=True, message="Recent activity retrieved", data=items)
