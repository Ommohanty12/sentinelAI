from datetime import UTC, datetime

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import get_settings
from app.schemas.common import ApiResponse

router = APIRouter(tags=["health"])


class HealthPayload(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    timestamp: str


@router.get("/health", response_model=ApiResponse[HealthPayload])
async def health_check() -> ApiResponse[HealthPayload]:
    """Public availability check endpoint monitored by UptimeRobot."""
    settings = get_settings()
    return ApiResponse(
        success=True,
        message="SentinelAI backend is healthy",
        data=HealthPayload(
            status="ok",
            service=settings.APP_NAME,
            version=settings.APP_VERSION,
            environment=settings.ENVIRONMENT,
            timestamp=datetime.now(UTC).isoformat(),
        ),
    )
