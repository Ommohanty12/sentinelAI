import math

from app.db.admin_repo import AdminRepository
from app.schemas.admin import (
    AdminHealthOut,
    AdminMetricsOut,
    AdminWebhookEventListOut,
    AdminWebhookEventOut,
)
from app.schemas.common import PaginationMeta


class AdminService:
    """Platform-wide operational reporting without exposing user secrets or private code."""

    def __init__(self, repo: AdminRepository) -> None:
        self._repo = repo

    def get_metrics(self) -> AdminMetricsOut:
        return AdminMetricsOut(**self._repo.get_platform_metrics())

    def list_webhook_events(
        self,
        *,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> AdminWebhookEventListOut:
        rows, total = self._repo.list_webhook_events(
            status=status,
            page=page,
            page_size=page_size,
        )
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return AdminWebhookEventListOut(
            items=[AdminWebhookEventOut(**r) for r in rows],
            pagination=PaginationMeta(
                page=page,
                page_size=page_size,
                total_items=total,
                total_pages=total_pages,
            ),
        )

    def get_health(self) -> AdminHealthOut:
        return AdminHealthOut(**self._repo.get_system_health())
