from pathlib import Path

MIGRATIONS_DIR = Path(__file__).resolve().parents[3] / "supabase" / "migrations"


def _read_all_migrations() -> str:
    files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    assert len(files) >= 6
    return "\n".join(f.read_text(encoding="utf-8") for f in files)


def test_all_tables_enable_rls_and_lock_internal_tables() -> None:
    sql = _read_all_migrations()
    expected_tables = [
        "public.profiles",
        "public.user_api_keys",
        "public.github_installations",
        "public.repositories",
        "public.scan_results",
        "public.security_findings",
        "public.webhook_events",
        "public.audit_logs",
        "public.scan_jobs",
        "public.oauth_states",
        "public.rate_limits",
    ]
    for table in expected_tables:
        assert f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;" in sql

    locked_tables = [
        "public.user_api_keys",
        "public.webhook_events",
        "public.scan_jobs",
        "public.oauth_states",
        "public.rate_limits",
    ]
    for table in locked_tables:
        assert f"REVOKE ALL ON {table} FROM anon, authenticated;" in sql


def test_role_escalation_trigger_present() -> None:
    sql = _read_all_migrations()
    assert "prevent_profile_role_escalation" in sql
    assert "Only service_role may modify profiles.role" in sql
