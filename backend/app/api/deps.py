from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.exceptions import AuthenticationError, AuthorizationError
from app.core.logging import user_id_ctx
from app.core.security import AuthenticatedUser, verify_supabase_jwt
from app.db.client import get_supabase_client
from app.db.profiles_repo import ProfilesRepository

_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
) -> AuthenticatedUser:
    """Authenticate request via Supabase Bearer JWT and derive user identity from sub claim."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Missing Bearer authentication token")

    http_client = getattr(request.app.state, "http_client", None)
    user = await verify_supabase_jwt(credentials.credentials, http_client=http_client)
    user_id_ctx.set(str(user.id))
    return user


async def require_admin(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> AuthenticatedUser:
    """Verify database-backed admin role; never trust client or unverified claims."""
    repo = ProfilesRepository(get_supabase_client())
    profile = repo.get_by_id(current_user.id)
    if profile.get("role") != "admin":
        raise AuthorizationError("Administrator access required")
    return current_user
