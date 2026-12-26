from pathlib import Path

MIGRATIONS_DIR = Path(__file__).resolve().parents[3] / "supabase" / "migrations"


def test_composite_ownership_foreign_keys_defined() -> None:
    sql = (MIGRATIONS_DIR / "0002_composite_ownership_and_indexes.sql").read_text(encoding="utf-8")
    assert "FOREIGN KEY (installation_id, user_id)" in sql
    assert "REFERENCES public.github_installations (id, user_id)" in sql
    assert "FOREIGN KEY (repository_id, user_id)" in sql
    assert "ON DELETE SET NULL (repository_id)" in sql
    assert "FOREIGN KEY (scan_id, user_id)" in sql
    assert "REFERENCES public.scan_results (id, user_id)" in sql


def test_pr_revision_partial_unique_index_and_durable_rpc_present() -> None:
    idx_sql = (MIGRATIONS_DIR / "0002_composite_ownership_and_indexes.sql").read_text(
        encoding="utf-8"
    )
    assert "CREATE UNIQUE INDEX uq_scan_results_pr_revision" in idx_sql
    assert "ON public.scan_results (repository_id, pr_number, head_sha)" in idx_sql

    rpc_sql = (MIGRATIONS_DIR / "0005_durable_jobs_and_rpcs.sql").read_text(encoding="utf-8")
    assert "enqueue_pr_webhook_scan" in rpc_sql
    assert "claim_next_scan_job" in rpc_sql
    assert "FOR UPDATE SKIP LOCKED" in rpc_sql
