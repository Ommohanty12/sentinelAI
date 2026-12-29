-- 0007_review_profiles_and_metrics.sql
-- Adds per-user AI review_mode profiles and tokens_saved observability metrics for PR reviews.

ALTER TABLE public.profiles
    ADD COLUMN IF NOT EXISTS review_mode TEXT NOT NULL DEFAULT 'balanced'
    CHECK (review_mode IN ('balanced', 'strict_security', 'performance', 'clean_code'));

ALTER TABLE public.scan_results
    ADD COLUMN IF NOT EXISTS tokens_saved INTEGER NOT NULL DEFAULT 0
    CHECK (tokens_saved >= 0);
