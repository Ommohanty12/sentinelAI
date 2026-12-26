-- 0005_durable_jobs_and_rpcs.sql
-- PostgreSQL-backed durable scan job queue with atomic SKIP LOCKED claiming & lease recovery.

CREATE TABLE public.scan_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    scan_id UUID NOT NULL UNIQUE,
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    webhook_event_id UUID REFERENCES public.webhook_events(id) ON DELETE SET NULL,
    repository_id UUID NOT NULL,
    github_installation_id BIGINT NOT NULL,
    pr_number INTEGER NOT NULL CHECK (pr_number > 0),
    head_sha TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'processing', 'completed', 'failed')),
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    max_attempts INTEGER NOT NULL DEFAULT 3 CHECK (max_attempts >= 1),
    locked_by TEXT,
    locked_at TIMESTAMPTZ,
    lease_expires_at TIMESTAMPTZ,
    next_run_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_error_code TEXT,
    last_error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_scan_jobs_scan_owner
        FOREIGN KEY (scan_id, user_id) REFERENCES public.scan_results (id, user_id) ON DELETE CASCADE,
    CONSTRAINT fk_scan_jobs_repo_owner
        FOREIGN KEY (repository_id, user_id) REFERENCES public.repositories (id, user_id) ON DELETE CASCADE
);

CREATE INDEX idx_scan_jobs_claimable
    ON public.scan_jobs (status, next_run_at, created_at)
    WHERE status IN ('pending', 'processing');

CREATE INDEX idx_scan_jobs_user_processing
    ON public.scan_jobs (user_id, status)
    WHERE status = 'processing';

CREATE TRIGGER trg_scan_jobs_updated_at
    BEFORE UPDATE ON public.scan_jobs
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.scan_jobs ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.scan_jobs FROM anon, authenticated;

-- Atomic webhook ingestion RPC: persists webhook_events + scan_results + scan_jobs before HTTP 202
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

    -- Verify owner has an active Gemini BYOK key
    SELECT EXISTS (
        SELECT 1 FROM public.user_api_keys
        WHERE user_id = v_repo.user_id
          AND provider = 'gemini'
          AND key_status = 'active'
    ) INTO v_key_active;

    IF NOT v_key_active THEN
        UPDATE public.webhook_events
        SET processing_status = 'skipped',
            error_message = 'No active Gemini API key configured for repository owner',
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

-- Atomic job claiming with FOR UPDATE SKIP LOCKED, lease recovery & per-user concurrency cap
CREATE OR REPLACE FUNCTION public.claim_next_scan_job(
    p_worker_id TEXT,
    p_lease_seconds INTEGER DEFAULT 180,
    p_max_user_concurrency INTEGER DEFAULT 2
)
RETURNS SETOF public.scan_jobs
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_job public.scan_jobs%ROWTYPE;
BEGIN
    SELECT sj.*
    INTO v_job
    FROM public.scan_jobs sj
    WHERE (
        (sj.status = 'pending' AND sj.next_run_at <= NOW())
        OR
        (sj.status = 'processing' AND sj.lease_expires_at < NOW())
    )
      AND sj.attempts < sj.max_attempts
      AND (
          SELECT COUNT(*)
          FROM public.scan_jobs active
          WHERE active.user_id = sj.user_id
            AND active.status = 'processing'
            AND active.lease_expires_at >= NOW()
      ) < p_max_user_concurrency
    ORDER BY sj.created_at ASC
    FOR UPDATE SKIP LOCKED
    LIMIT 1;

    IF NOT FOUND THEN
        RETURN;
    END IF;

    UPDATE public.scan_jobs
    SET status = 'processing',
        locked_by = p_worker_id,
        locked_at = NOW(),
        lease_expires_at = NOW() + make_interval(secs => p_lease_seconds),
        attempts = attempts + 1
    WHERE id = v_job.id
    RETURNING * INTO v_job;

    UPDATE public.scan_results
    SET scan_status = 'processing'
    WHERE id = v_job.scan_id
      AND scan_status = 'queued';

    RETURN NEXT v_job;
END;
$$;

REVOKE ALL ON FUNCTION public.enqueue_pr_webhook_scan(TEXT, BIGINT, BIGINT, TEXT, TEXT, INTEGER, TEXT) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.claim_next_scan_job(TEXT, INTEGER, INTEGER) FROM PUBLIC, anon, authenticated;
