import math
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.api.deps import get_current_user
from app.core.security import AuthenticatedUser
from app.db.audit_repo import AuditRepository
from app.db.client import get_supabase_client
from app.schemas.audit import AuditLogItem
from app.schemas.common import ApiResponse, PaginationMeta

router = APIRouter(prefix="/audit-logs", tags=["audit-logs"])


class AuditLogListResponse(BaseModel):
    items: list[AuditLogItem]
    pagination: PaginationMeta


@router.get("", response_model=ApiResponse[AuditLogListResponse])
async def list_audit_logs(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    event_type: str | None = Query(default=None, max_length=80),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> ApiResponse[AuditLogListResponse]:
    repo = AuditRepository(get_supabase_client())
    rows, total = repo.list_by_user(
        current_user.id,
        event_type=event_type,
        page=page,
        page_size=page_size,
    )
    items = [AuditLogItem(**row) for row in rows]
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return ApiResponse(
        success=True,
        message="Audit logs retrieved successfully",
        data=AuditLogListResponse(
            items=items,
            pagination=PaginationMeta(
                page=page,
                page_size=page_size,
                total_items=total,
                total_pages=total_pages,
            ),
        ),
    )
