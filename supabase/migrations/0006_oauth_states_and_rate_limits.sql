-- 0006_oauth_states_and_rate_limits.sql
-- Single-use CSRF state store for GitHub App installation & shared multi-instance rate limiting.

CREATE TABLE public.oauth_states (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    state_hash TEXT NOT NULL UNIQUE,
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_oauth_states_expires_at
    ON public.oauth_states (expires_at);

ALTER TABLE public.oauth_states ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.oauth_states FROM anon, authenticated;

CREATE TABLE public.rate_limits (
    bucket_key TEXT PRIMARY KEY,
    window_start TIMESTAMPTZ NOT NULL,
    request_count INTEGER NOT NULL CHECK (request_count >= 0)
);

ALTER TABLE public.rate_limits ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.rate_limits FROM anon, authenticated;

-- Atomic single-use state consumption
CREATE OR REPLACE FUNCTION public.consume_oauth_state(
    p_state_hash TEXT,
    p_user_id UUID
)
RETURNS BOOLEAN
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_deleted_id UUID;
BEGIN
    DELETE FROM public.oauth_states
    WHERE state_hash = p_state_hash
      AND user_id = p_user_id
      AND expires_at > NOW()
    RETURNING id INTO v_deleted_id;

    RETURN v_deleted_id IS NOT NULL;
END;
$$;

-- Shared multi-instance fixed-window rate limiter
CREATE OR REPLACE FUNCTION public.check_rate_limit(
    p_bucket_key TEXT,
    p_limit INTEGER,
    p_window_seconds INTEGER
)
RETURNS BOOLEAN
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_count INTEGER;
    v_now TIMESTAMPTZ := NOW();
BEGIN
    INSERT INTO public.rate_limits (bucket_key, window_start, request_count)
    VALUES (p_bucket_key, v_now, 1)
    ON CONFLICT (bucket_key) DO UPDATE
    SET request_count = CASE
            WHEN public.rate_limits.window_start + make_interval(secs => p_window_seconds) <= v_now
            THEN 1
            ELSE public.rate_limits.request_count + 1
        END,
        window_start = CASE
            WHEN public.rate_limits.window_start + make_interval(secs => p_window_seconds) <= v_now
            THEN v_now
            ELSE public.rate_limits.window_start
        END
    RETURNING request_count INTO v_count;

    RETURN v_count <= p_limit;
END;
$$;

REVOKE ALL ON FUNCTION public.consume_oauth_state(TEXT, UUID) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.check_rate_limit(TEXT, INTEGER, INTEGER) FROM PUBLIC, anon, authenticated;
