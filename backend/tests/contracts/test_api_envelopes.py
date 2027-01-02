from fastapi.testclient import TestClient


def test_unauthenticated_protected_endpoints_return_standard_error_envelope(
    client: TestClient,
) -> None:
    protected_gets = [
        "/api/v1/users/me",
        "/api/v1/ai/status",
        "/api/settings/provider",
        "/api/v1/github/repositories",
        "/api/v1/dashboard/overview",
        "/api/v1/scans",
        "/api/v1/audit-logs",
        "/api/v1/admin/metrics",
    ]
    for path in protected_gets:
        res = client.get(path)
        assert res.status_code == 401
        body = res.json()
        assert body["success"] is False
        assert isinstance(body["message"], str)
        assert isinstance(body["error_code"], str)
