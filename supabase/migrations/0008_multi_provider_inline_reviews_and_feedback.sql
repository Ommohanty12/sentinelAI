-- 0008_multi_provider_inline_reviews_and_feedback.sql
-- Upgrades SentinelAI to multi-provider BYOK, inline PR suggestions, and false-positive feedback tracking.

-- 1. Expand user_api_keys for multi-provider BYOK + active provider tracking
ALTER TABLE public.user_api_keys
    DROP CONSTRAINT IF EXISTS user_api_keys_provider_check;

ALTER TABLE public.user_api_keys
    ADD CONSTRAINT chk_user_api_keys_provider
    CHECK (provider IN ('gemini', 'anthropic', 'groq', 'openai', 'mistral', 'openrouter'));

ALTER TABLE public.user_api_keys
    ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT TRUE;

ALTER TABLE public.profiles
    ADD COLUMN IF NOT EXISTS active_provider TEXT
    CHECK (
        active_provider IS NULL
        OR active_provider IN ('gemini', 'anthropic', 'groq', 'openai', 'mistral', 'openrouter')
    );

-- 2. Extend scan_results with provider, model, PR title, and token usage telemetry
ALTER TABLE public.scan_results
    ADD COLUMN IF NOT EXISTS provider TEXT NOT NULL DEFAULT 'gemini',
    ADD COLUMN IF NOT EXISTS model_used TEXT,
    ADD COLUMN IF NOT EXISTS pr_title TEXT,
    ADD COLUMN IF NOT EXISTS tokens_used INTEGER NOT NULL DEFAULT 0 CHECK (tokens_used >= 0);

-- 3. Extend security_findings with one-click suggestion code and false-positive feedback status
ALTER TABLE public.security_findings
    ADD COLUMN IF NOT EXISTS suggested_fix_code TEXT,
    ADD COLUMN IF NOT EXISTS github_comment_id BIGINT,
    ADD COLUMN IF NOT EXISTS dismissed BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS dismissed_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS idx_security_findings_github_comment_id
    ON public.security_findings (github_comment_id)
    WHERE github_comment_id IS NOT NULL;

-- 4. Update atomic PR webhook ingestion RPC to accept any active BYOK AI provider
CREATE OR REPLACE FUNCTION public.enqueue_pr_webhook_scan(
    p_delivery_id TEXT,
    p_github_installation_id BIGINT,
    p_github_repo_id BIGINT,
    p_event_type TEXT,
    p_action TEXT,
    p_pr_number INTEGER,
    p_head_sha TEXT
)
RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_webhook_id UUID;
    v_repo RECORD;
    v_key_active BOOLEAN;
    v_scan_id UUID;
    v_job_id UUID;
BEGIN
    -- Level 1: Delivery-level idempotency
    INSERT INTO public.webhook_events (
        delivery_id, github_installation_id, github_repo_id, event_type, action, processing_status
    )
    VALUES (
        p_delivery_id, p_github_installation_id, p_github_repo_id, p_event_type, p_action, 'received'
    )
    ON CONFLICT (delivery_id) DO NOTHING
    RETURNING id INTO v_webhook_id;

    IF v_webhook_id IS NULL THEN
        RETURN jsonb_build_object('outcome', 'duplicate_delivery');
    END IF;

    -- Resolve installation + repository ownership
    SELECT r.id, r.user_id, r.monitoring_enabled, gi.installation_status
    INTO v_repo
    FROM public.repositories r
    JOIN public.github_installations gi
      ON gi.id = r.installation_id AND gi.user_id = r.user_id
    WHERE r.github_repo_id = p_github_repo_id
      AND gi.github_installation_id = p_github_installation_id
    LIMIT 1;

    IF NOT FOUND OR v_repo.installation_status <> 'active' OR NOT v_repo.monitoring_enabled THEN
        UPDATE public.webhook_events
        SET processing_status = 'skipped',
            error_message = 'Repository not monitored or installation inactive',
            processed_at = NOW()
        WHERE id = v_webhook_id;
        RETURN jsonb_build_object('outcome', 'skipped', 'reason', 'repo_unmonitored');
    END IF;

    -- Verify owner has at least one active BYOK AI provider key
    SELECT EXISTS (
        SELECT 1 FROM public.user_api_keys
        WHERE user_id = v_repo.user_id
          AND key_status = 'active'
    ) INTO v_key_active;

    IF NOT v_key_active THEN
        UPDATE public.webhook_events
        SET processing_status = 'skipped',
            error_message = 'No active AI provider API key configured for repository owner',
            processed_at = NOW()
        WHERE id = v_webhook_id;
        RETURN jsonb_build_object('outcome', 'skipped', 'reason', 'ai_key_missing');
    END IF;

    -- Level 2: PR Revision-level idempotency
    BEGIN
        INSERT INTO public.scan_results (
            user_id, repository_id, scan_type, pr_number, head_sha, scan_status
        )
        VALUES (
            v_repo.user_id, v_repo.id, 'github_pr', p_pr_number, p_head_sha, 'queued'
        )
        RETURNING id INTO v_scan_id;
    EXCEPTION WHEN unique_violation THEN
        UPDATE public.webhook_events
        SET processing_status = 'skipped',
            error_message = 'PR revision already queued or scanned',
            processed_at = NOW()
        WHERE id = v_webhook_id;
        RETURN jsonb_build_object('outcome', 'duplicate_revision');
    END;

    INSERT INTO public.scan_jobs (
        scan_id, user_id, webhook_event_id, repository_id,
        github_installation_id, pr_number, head_sha, status
    )
    VALUES (
        v_scan_id, v_repo.user_id, v_webhook_id, v_repo.id,
        p_github_installation_id, p_pr_number, p_head_sha, 'pending'
    )
    RETURNING id INTO v_job_id;

    UPDATE public.webhook_events
    SET processing_status = 'processing'
    WHERE id = v_webhook_id;

    RETURN jsonb_build_object(
        'outcome', 'enqueued',
        'webhook_event_id', v_webhook_id,
        'scan_id', v_scan_id,
        'job_id', v_job_id,
        'user_id', v_repo.user_id
    );
END;
$$;

REVOKE ALL ON FUNCTION public.enqueue_pr_webhook_scan(TEXT, BIGINT, BIGINT, TEXT, TEXT, INTEGER, TEXT) FROM PUBLIC, anon, authenticated;
