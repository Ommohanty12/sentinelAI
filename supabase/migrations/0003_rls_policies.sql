-- 0003_rls_policies.sql
-- Enables Row Level Security across all core tables.
-- Note: Backend service_role bypasses RLS; FastAPI must explicitly scope queries by user_id.

ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_api_keys ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.github_installations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.repositories ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.scan_results ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.security_findings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.webhook_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;

-- profiles: authenticated users can read/update only their own profile (role protected by trigger)
CREATE POLICY "Users can view own profile"
    ON public.profiles
    FOR SELECT
    TO authenticated
    USING (auth.uid() = id);

CREATE POLICY "Users can update own profile"
    ON public.profiles
    FOR UPDATE
    TO authenticated
    USING (auth.uid() = id)
    WITH CHECK (auth.uid() = id);

-- github_installations: read-only for owning user
CREATE POLICY "Users can view own installations"
    ON public.github_installations
    FOR SELECT
    TO authenticated
    USING (auth.uid() = user_id);

-- repositories: read-only for owning user
CREATE POLICY "Users can view own repositories"
    ON public.repositories
    FOR SELECT
    TO authenticated
    USING (auth.uid() = user_id);

-- scan_results: read-only for owning user
CREATE POLICY "Users can view own scan results"
    ON public.scan_results
    FOR SELECT
    TO authenticated
    USING (auth.uid() = user_id);

-- security_findings: read-only for owning user
CREATE POLICY "Users can view own security findings"
    ON public.security_findings
    FOR SELECT
    TO authenticated
    USING (auth.uid() = user_id);

-- audit_logs: read-only for owning user
CREATE POLICY "Users can view own audit logs"
    ON public.audit_logs
    FOR SELECT
    TO authenticated
    USING (auth.uid() = user_id);

-- user_api_keys & webhook_events: ZERO policies for anon/authenticated -> default DENY ALL
REVOKE ALL ON public.user_api_keys FROM anon, authenticated;
REVOKE ALL ON public.webhook_events FROM anon, authenticated;
