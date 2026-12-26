from functools import lru_cache

from supabase import Client, create_client

from app.core.config import get_settings


@lru_cache(maxsize=1)
def get_supabase_client() -> Client:
    """Return singleton Supabase client initialized with service_role credentials.

    SECURITY WARNING: service_role bypasses all PostgreSQL RLS policies.
    Every user-facing repository method MUST explicitly filter by the verified user_id.
    """
    settings = get_settings()
    return create_client(
        settings.SUPABASE_URL,
        settings.SUPABASE_SERVICE_ROLE_KEY.get_secret_value(),
    )
