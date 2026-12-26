from pathlib import Path

from fastapi.testclient import TestClient

from app.schemas.dashboard import AnalyticsResponse, OverviewKPIs, RecentActivityItem
from app.schemas.github import GitHubInstallationOut, RepositoryOut
from app.schemas.scan import PersistedFindingOut, ScanResultOut

FRONTEND_TYPES = (
    Path(__file__).resolve().parents[3] / "frontend" / "src" / "types" / "api.ts"
).read_text(encoding="utf-8")


def test_openapi_schema_parity_with_frontend_types(client: TestClient) -> None:
    openapi = client.get("/openapi.json").json()
    schemas = openapi["components"]["schemas"]

    # Verify all core response schemas exist in OpenAPI spec
    for model_cls in (
        OverviewKPIs,
        AnalyticsResponse,
        RecentActivityItem,
        GitHubInstallationOut,
        RepositoryOut,
        ScanResultOut,
        PersistedFindingOut,
    ):
        name = model_cls.__name__
        assert name in schemas, f"{name} missing from OpenAPI components"
        for field_name in schemas[name]["properties"]:
            assert field_name in FRONTEND_TYPES, (
                f"Backend field '{name}.{field_name}' missing from frontend/src/types/api.ts"
            )
