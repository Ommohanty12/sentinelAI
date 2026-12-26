-- 0001_initial_schema.sql
-- Core 8 SentinelAI domain tables with strict primary keys, foreign keys, and check constraints.

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. User Profiles (extends Supabase auth.users)
CREATE TABLE public.profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    full_name TEXT,
    avatar_url TEXT,
    role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
    onboarding_completed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Encrypted User AI Provider Keys (BYOK)
CREATE TABLE public.user_api_keys (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    provider TEXT NOT NULL DEFAULT 'gemini' CHECK (provider IN ('gemini')),
    encrypted_api_key TEXT NOT NULL,
    encryption_key_id TEXT NOT NULL DEFAULT 'k1',
    key_hint TEXT NOT NULL,
    key_status TEXT NOT NULL DEFAULT 'active' CHECK (key_status IN ('active', 'invalid', 'revoked')),
    last_verified_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_user_api_keys_user_provider UNIQUE (user_id, provider)
);

-- 3. GitHub App Installations (distinguishes internal UUID from GitHub numeric ID)
CREATE TABLE public.github_installations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    github_installation_id BIGINT NOT NULL UNIQUE,
    github_account_id BIGINT NOT NULL,
    account_login TEXT NOT NULL,
    account_type TEXT NOT NULL CHECK (account_type IN ('User', 'Organization')),
    installation_status TEXT NOT NULL DEFAULT 'active'
        CHECK (installation_status IN ('active', 'suspended', 'deleted')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_github_installations_id_user UNIQUE (id, user_id)
);

-- 4. Connected Repositories
CREATE TABLE public.repositories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    installation_id UUID NOT NULL,
    github_repo_id BIGINT NOT NULL,
    full_name TEXT NOT NULL,
    default_branch TEXT,
    visibility TEXT NOT NULL DEFAULT 'private' CHECK (visibility IN ('public', 'private', 'internal')),
    monitoring_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_repositories_id_user UNIQUE (id, user_id),
    CONSTRAINT uq_repositories_user_github_repo UNIQUE (user_id, github_repo_id)
);

-- 5. Security Scan Results (Sandbox and GitHub PR scans)
CREATE TABLE public.scan_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    repository_id UUID,
    scan_type TEXT NOT NULL CHECK (scan_type IN ('sandbox', 'github_pr')),
    language TEXT,
    pr_number INTEGER CHECK (pr_number IS NULL OR pr_number > 0),
    head_sha TEXT,
    scan_status TEXT NOT NULL
        CHECK (scan_status IN ('queued', 'processing', 'completed', 'failed', 'partial')),
    summary TEXT,
    error_code TEXT,
    error_message TEXT,
    total_findings INTEGER NOT NULL DEFAULT 0 CHECK (total_findings >= 0),
    highest_severity TEXT
        CHECK (highest_severity IN ('Critical', 'High', 'Medium', 'Low', 'Info')),
    processing_duration_ms INTEGER
        CHECK (processing_duration_ms IS NULL OR processing_duration_ms >= 0),
    review_posted BOOLEAN NOT NULL DEFAULT FALSE,
    review_url TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    CONSTRAINT uq_scan_results_id_user UNIQUE (id, user_id),
    CONSTRAINT chk_scan_results_type_fields CHECK (
        (scan_type = 'sandbox' AND repository_id IS NULL AND pr_number IS NULL)
        OR
        (scan_type = 'github_pr' AND pr_number IS NOT NULL AND head_sha IS NOT NULL)
    )
);

-- 6. Individual Security Findings
CREATE TABLE public.security_findings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    scan_id UUID NOT NULL,
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    category TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('Critical', 'High', 'Medium', 'Low', 'Info')),
    title TEXT NOT NULL,
    file_path TEXT NOT NULL,
    line_start INTEGER CHECK (line_start IS NULL OR line_start >= 1),
    line_end INTEGER CHECK (line_end IS NULL OR line_end >= 1),
    description TEXT NOT NULL,
    evidence TEXT NOT NULL,
    recommendation TEXT NOT NULL,
    confidence DOUBLE PRECISION NOT NULL CHECK (confidence >= 0.0 AND confidence <= 1.0),
    fingerprint TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_security_findings_line_range CHECK (
        line_end IS NULL OR (line_start IS NOT NULL AND line_end >= line_start)
    )
);

-- 7. GitHub Webhook Delivery Records (Level 1 Idempotency)
CREATE TABLE public.webhook_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    delivery_id TEXT NOT NULL UNIQUE,
    github_installation_id BIGINT,
    github_repo_id BIGINT,
    event_type TEXT NOT NULL,
    action TEXT,
    processing_status TEXT NOT NULL
        CHECK (processing_status IN ('received', 'processing', 'completed', 'failed', 'skipped')),
    error_message TEXT,
    received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    processed_at TIMESTAMPTZ
);

-- 8. Platform & Security Audit Logs
CREATE TABLE public.audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    event_type TEXT NOT NULL,
    description TEXT NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
