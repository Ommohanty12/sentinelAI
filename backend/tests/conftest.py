import os

import pytest

# Provide deterministic test defaults before importing app.main
os.environ.setdefault("ENVIRONMENT", "development")
os.environ.setdefault("ENABLE_EMBEDDED_WORKER", "false")
os.environ.setdefault("FRONTEND_URL", "http://localhost:3000")
os.environ.setdefault("SUPABASE_URL", "https://example.supabase.co")
os.environ.setdefault("SUPABASE_SERVICE_ROLE_KEY", "test-service-role-key")
os.environ.setdefault(
    "GEMINI_ENCRYPTION_KEYS",
    '{"k1":"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="}',
)
os.environ.setdefault("GEMINI_ACTIVE_KEY_ID", "k1")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app  # noqa: E402


@pytest.fixture
def client() -> TestClient:
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client
