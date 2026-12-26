-- 0002_composite_ownership_and_indexes.sql
-- Enforces database-level composite ownership FKs, PR revision idempotency, and query indexes.

-- Composite Ownership Foreign Keys
ALTER TABLE public.repositories
    ADD CONSTRAINT fk_repositories_installation_owner
    FOREIGN KEY (installation_id, user_id)
    REFERENCES public.github_installations (id, user_id)
    ON DELETE CASCADE;

ALTER TABLE public.scan_results
    ADD CONSTRAINT fk_scan_results_repository_owner
    FOREIGN KEY (repository_id, user_id)
    REFERENCES public.repositories (id, user_id)
    ON DELETE SET NULL (repository_id);

ALTER TABLE public.security_findings
    ADD CONSTRAINT fk_security_findings_scan_owner
    FOREIGN KEY (scan_id, user_id)
    REFERENCES public.scan_results (id, user_id)
    ON DELETE CASCADE;

-- Level 2 PR Revision Idempotency (prevents duplicate active/completed scans per commit)
CREATE UNIQUE INDEX uq_scan_results_pr_revision
    ON public.scan_results (repository_id, pr_number, head_sha)
    WHERE scan_type = 'github_pr'
      AND repository_id IS NOT NULL
      AND scan_status IN ('queued', 'processing', 'completed', 'partial');

-- Performance Indexes
CREATE INDEX idx_repositories_github_repo_id
    ON public.repositories (github_repo_id);

CREATE INDEX idx_repositories_user_id
    ON public.repositories (user_id);

CREATE INDEX idx_scan_results_user_created
    ON public.scan_results (user_id, created_at DESC);

CREATE INDEX idx_scan_results_repo_pr
    ON public.scan_results (repository_id, pr_number, created_at DESC);

CREATE INDEX idx_security_findings_scan_id
    ON public.security_findings (scan_id);

CREATE INDEX idx_security_findings_user_sev
    ON public.security_findings (user_id, severity);

CREATE INDEX idx_audit_logs_user_created
    ON public.audit_logs (user_id, created_at DESC);

CREATE INDEX idx_webhook_events_status_received
    ON public.webhook_events (processing_status, received_at DESC);
