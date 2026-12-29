from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.core.security import AuthenticatedUser
from app.db.client import get_supabase_client
from app.db.profiles_repo import ProfilesRepository
from app.schemas.common import ApiResponse
from app.schemas.user import DeleteAccountRequest, ReviewMode, UpdateProfileRequest, UserProfileOut

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=ApiResponse[UserProfileOut])
async def get_my_profile(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> ApiResponse[UserProfileOut]:
    repo = ProfilesRepository(get_supabase_client())
    profile = repo.get_by_id(current_user.id)
    return ApiResponse(
        success=True,
        message="Profile retrieved successfully",
        data=UserProfileOut(
            id=current_user.id,
            email=current_user.email,
            full_name=profile.get("full_name"),
            avatar_url=profile.get("avatar_url"),
            role=profile["role"],
            onboarding_completed=bool(profile.get("onboarding_completed", False)),
            review_mode=ReviewMode(str(profile.get("review_mode") or ReviewMode.BALANCED)),
            created_at=profile["created_at"],
        ),
    )


@router.patch("/me", response_model=ApiResponse[UserProfileOut])
async def update_my_profile(
    payload: UpdateProfileRequest,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> ApiResponse[UserProfileOut]:
    repo = ProfilesRepository(get_supabase_client())
    profile = repo.update_profile(
        current_user.id,
        full_name=payload.full_name,
        avatar_url=payload.avatar_url,
        onboarding_completed=payload.onboarding_completed,
        review_mode=payload.review_mode.value if payload.review_mode is not None else None,
    )
    return ApiResponse(
        success=True,
        message="Profile updated successfully",
        data=UserProfileOut(
            id=current_user.id,
            email=current_user.email,
            full_name=profile.get("full_name"),
            avatar_url=profile.get("avatar_url"),
            role=profile["role"],
            onboarding_completed=bool(profile.get("onboarding_completed", False)),
            review_mode=ReviewMode(str(profile.get("review_mode") or ReviewMode.BALANCED)),
            created_at=profile["created_at"],
        ),
    )


@router.get("/me/export", response_model=ApiResponse[dict[str, Any]])
async def export_my_data(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> ApiResponse[dict[str, Any]]:
    repo = ProfilesRepository(get_supabase_client())
    exported = repo.export_user_data(current_user.id)
    return ApiResponse(
        success=True,
        message="Account data exported successfully",
        data=exported,
    )


@router.delete("/me", response_model=ApiResponse[dict[str, bool]])
async def delete_my_account(
    _payload: DeleteAccountRequest,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> ApiResponse[dict[str, bool]]:
    repo = ProfilesRepository(get_supabase_client())
    repo.delete_user_account(current_user.id)
    return ApiResponse(
        success=True,
        message="Account deleted successfully",
        data={"deleted": True},
    )
