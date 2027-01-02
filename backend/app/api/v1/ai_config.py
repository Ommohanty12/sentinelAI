from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_user
from app.core.crypto import KeyringCryptoService
from app.core.rate_limit import enforce_shared_rate_limit
from app.core.security import AuthenticatedUser
from app.db.api_keys_repo import ApiKeysRepository
from app.db.audit_repo import AuditRepository
from app.db.client import get_supabase_client
from app.schemas.ai_config import (
    AIStatusResponse,
    ConfigureKeyRequest,
    VerifyKeyRequest,
    VerifyKeyResponse,
)
from app.schemas.common import ApiResponse
from app.services.ai_key_service import AIKeyService
from app.services.audit_service import AuditService

router = APIRouter(prefix="/ai", tags=["ai-config"])


def _build_ai_key_service() -> AIKeyService:
    db = get_supabase_client()
    return AIKeyService(
        repo=ApiKeysRepository(db),
        crypto=KeyringCryptoService.from_settings(),
        audit=AuditService(AuditRepository(db)),
    )


@router.post("/verify-key", response_model=ApiResponse[VerifyKeyResponse])
async def verify_gemini_key(
    payload: VerifyKeyRequest,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> ApiResponse[VerifyKeyResponse]:
    await enforce_shared_rate_limit(
        bucket_key=f"ai_verify:{current_user.id}",
        limit=15,
        window_seconds=60,
    )
    service = _build_ai_key_service()
    result = await service.verify_key(
        user_id=current_user.id,
        plaintext_key=payload.api_key.get_secret_value(),
        provider=payload.provider,
    )
    return ApiResponse(
        success=True,
        message="AI provider API key verified successfully",
        data=result,
    )


@router.post("/configure", response_model=ApiResponse[AIStatusResponse])
async def configure_gemini_key(
    payload: ConfigureKeyRequest,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> ApiResponse[AIStatusResponse]:
    await enforce_shared_rate_limit(
        bucket_key=f"ai_configure:{current_user.id}",
        limit=15,
        window_seconds=60,
    )
    service = _build_ai_key_service()
    result = await service.configure_key(
        user_id=current_user.id,
        plaintext_key=payload.api_key.get_secret_value(),
        provider=payload.provider,
    )
    return ApiResponse(
        success=True,
        message="AI provider API key configured securely",
        data=result,
    )


@router.get("/status", response_model=ApiResponse[AIStatusResponse])
async def get_gemini_status(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    provider: Annotated[str | None, Query()] = None,
) -> ApiResponse[AIStatusResponse]:
    service = _build_ai_key_service()
    result = service.get_status(user_id=current_user.id, provider=provider)
    return ApiResponse(
        success=True,
        message="AI configuration status retrieved",
        data=result,
    )


@router.delete("/configure", response_model=ApiResponse[dict[str, bool]])
async def delete_gemini_key(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    provider: Annotated[str | None, Query()] = "gemini",
) -> ApiResponse[dict[str, bool]]:
    service = _build_ai_key_service()
    service.delete_key(user_id=current_user.id, provider=provider)
    return ApiResponse(
        success=True,
        message="AI provider API key deleted",
        data={"configured": False},
    )
