from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_user
from app.api.v1.ai_config import _build_ai_key_service
from app.core.rate_limit import enforce_shared_rate_limit
from app.core.security import AuthenticatedUser
from app.schemas.ai_config import (
    AIStatusResponse,
    ProviderSettingRequest,
    VerifyKeyResponse,
)
from app.schemas.common import ApiResponse

router = APIRouter(prefix="/api/settings", tags=["provider-settings"])


@router.post("/provider", response_model=ApiResponse[AIStatusResponse | VerifyKeyResponse])
async def verify_and_save_provider(
    payload: ProviderSettingRequest,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> ApiResponse[AIStatusResponse | VerifyKeyResponse]:
    """Verify a pasted BYOK key with a lightweight 1-token ping, then encrypt and store it."""
    await enforce_shared_rate_limit(
        bucket_key=f"ai_configure:{current_user.id}",
        limit=15,
        window_seconds=60,
    )
    service = _build_ai_key_service()
    if payload.verify_only:
        verified = await service.verify_key(
            user_id=current_user.id,
            plaintext_key=payload.api_key.get_secret_value(),
            provider=payload.provider,
        )
        return ApiResponse(
            success=True,
            message="Provider API key verified successfully",
            data=verified,
        )

    configured = await service.configure_key(
        user_id=current_user.id,
        plaintext_key=payload.api_key.get_secret_value(),
        provider=payload.provider,
    )
    return ApiResponse(
        success=True,
        message="Provider API key verified and saved securely",
        data=configured,
    )


@router.get("/provider", response_model=ApiResponse[AIStatusResponse])
async def get_provider_settings(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    provider: Annotated[str | None, Query()] = None,
) -> ApiResponse[AIStatusResponse]:
    service = _build_ai_key_service()
    status = service.get_status(user_id=current_user.id, provider=provider)
    return ApiResponse(
        success=True,
        message="Provider settings retrieved",
        data=status,
    )


@router.delete("/provider", response_model=ApiResponse[dict[str, bool]])
async def delete_provider_setting(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    provider: Annotated[str | None, Query()] = None,
) -> ApiResponse[dict[str, bool]]:
    service = _build_ai_key_service()
    service.delete_key(user_id=current_user.id, provider=provider)
    return ApiResponse(
        success=True,
        message="Provider API key deleted",
        data={"configured": False},
    )
