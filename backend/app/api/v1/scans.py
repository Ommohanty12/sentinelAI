import math
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.api.deps import get_current_user
from app.core.security import AuthenticatedUser
from app.db.audit_repo import AuditRepository
from app.db.client import get_supabase_client
from app.db.scans_repo import ScansRepository
from app.schemas.audit import AuditEventType
from app.schemas.common import ApiResponse, PaginationMeta
from app.schemas.scan import ScanResultOut, ScanStatus, ScanType, SeverityLevel
from app.services.audit_service import AuditService

router = APIRouter(prefix="/scans", tags=["scans"])


class ScanListResponse(BaseModel):
    items: list[ScanResultOut]
    pagination: PaginationMeta


class DismissFindingRequest(BaseModel):
    dismissed: bool = True


@router.get("", response_model=ApiResponse[ScanListResponse])
async def list_scans(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    scan_type: Annotated[ScanType | None, Query()] = None,
    scan_status: Annotated[ScanStatus | None, Query()] = None,
    severity: Annotated[SeverityLevel | None, Query()] = None,
    repository_id: Annotated[UUID | None, Query()] = None,
    date_from: Annotated[str | None, Query(alias="from")] = None,
    date_to: Annotated[str | None, Query(alias="to")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ApiResponse[ScanListResponse]:
    repo = ScansRepository(get_supabase_client())
    rows, total = repo.list_scans(
        current_user.id,
        scan_type=scan_type.value if scan_type else None,
        scan_status=scan_status.value if scan_status else None,
        severity=severity.value if severity else None,
        repository_id=repository_id,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )
    items = [ScanResultOut(**row, findings=[]) for row in rows]
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return ApiResponse(
        success=True,
        message="Scan history retrieved",
        data=ScanListResponse(
            items=items,
            pagination=PaginationMeta(
                page=page,
                page_size=page_size,
                total_items=total,
                total_pages=total_pages,
            ),
        ),
    )


@router.get("/{scan_id}", response_model=ApiResponse[ScanResultOut])
async def get_scan_detail(
    scan_id: UUID,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> ApiResponse[ScanResultOut]:
    repo = ScansRepository(get_supabase_client())
    row = repo.get_scan_with_findings(scan_id, current_user.id)
    return ApiResponse(
        success=True,
        message="Scan details retrieved",
        data=ScanResultOut(**row),
    )


@router.post(
    "/{scan_id}/findings/{finding_id}/dismiss",
    response_model=ApiResponse[dict[str, bool]],
)
async def dismiss_scan_finding(
    scan_id: UUID,
    finding_id: UUID,
    payload: DismissFindingRequest,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> ApiResponse[dict[str, bool]]:
    db = get_supabase_client()
    repo = ScansRepository(db)
    repo.dismiss_finding(
        scan_id=scan_id,
        finding_id=finding_id,
        user_id=current_user.id,
        dismissed=payload.dismissed,
    )
    AuditService(AuditRepository(db)).log(
        user_id=current_user.id,
        event_type=AuditEventType.FINDING_DISMISSED,
        description="Updated finding dismissal status",
        metadata={
            "scan_id": str(scan_id),
            "finding_id": str(finding_id),
            "dismissed": payload.dismissed,
        },
    )
    return ApiResponse(
        success=True,
        message="Finding status updated",
        data={"dismissed": payload.dismissed},
    )
