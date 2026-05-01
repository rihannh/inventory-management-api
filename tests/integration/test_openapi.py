"""
Integration tests for OpenAPI documentation completeness.

Verifies that:
- /openapi.json is accessible and returns a valid schema
- /docs (Swagger UI) is accessible
- /redoc (ReDoc) is accessible
- All expected API paths are present in the schema
- Each operation has a summary (derived from docstring first line)
- Tags are properly assigned to all operations
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app

# ---------------------------------------------------------------------------
# Expected paths in the OpenAPI schema (33 routes total including /health)
# ---------------------------------------------------------------------------

EXPECTED_PATHS = [
    # Health check
    "/health",
    # Authentication
    "/api/v1/auth/login",
    # Users
    "/api/v1/users",
    "/api/v1/users/{user_id}",
    # Divisions
    "/api/v1/divisions",
    "/api/v1/divisions/{division_id}",
    # Items
    "/api/v1/items",
    "/api/v1/items/{item_id}",
    "/api/v1/items/{item_id}/stock",
    # Requests
    "/api/v1/requests",
    "/api/v1/requests/my",
    "/api/v1/requests/my/{request_id}",
    "/api/v1/requests/{request_id}/status",
    "/api/v1/requests/{request_id}/complete",
    # Stock movements
    "/api/v1/stock-movements/in",
    "/api/v1/stock-movements",
    # Audit logs
    "/api/v1/audit-logs",
    # Reports
    "/api/v1/reports/stock-in",
    "/api/v1/reports/stock-out",
    "/api/v1/reports/requests",
]

# Expected tags that should appear in the schema
EXPECTED_TAGS = {
    "health",
    "Authentication",
    "Users",
    "Divisions",
    "Items",
    "Requests",
    "Stock Movements",
    "Audit Logs",
    "Reports",
}


@pytest.fixture(scope="module")
def openapi_client() -> TestClient:
    """TestClient for OpenAPI schema inspection (no DB needed)."""
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture(scope="module")
def openapi_schema(openapi_client: TestClient) -> dict:
    """Fetch and return the parsed OpenAPI JSON schema."""
    response = openapi_client.get("/openapi.json")
    assert response.status_code == 200, (
        f"Expected 200 from /openapi.json, got {response.status_code}"
    )
    return response.json()


# ---------------------------------------------------------------------------
# Tests: schema accessibility
# ---------------------------------------------------------------------------


def test_openapi_json_accessible(openapi_client: TestClient) -> None:
    """GET /openapi.json returns HTTP 200."""
    response = openapi_client.get("/openapi.json")
    assert response.status_code == 200


def test_openapi_json_content_type(openapi_client: TestClient) -> None:
    """GET /openapi.json returns JSON content type."""
    response = openapi_client.get("/openapi.json")
    assert "application/json" in response.headers.get("content-type", "")


def test_swagger_ui_accessible(openapi_client: TestClient) -> None:
    """GET /docs returns HTTP 200 (Swagger UI)."""
    response = openapi_client.get("/docs")
    assert response.status_code == 200


def test_redoc_accessible(openapi_client: TestClient) -> None:
    """GET /redoc returns HTTP 200 (ReDoc)."""
    response = openapi_client.get("/redoc")
    assert response.status_code == 200


# ---------------------------------------------------------------------------
# Tests: schema structure
# ---------------------------------------------------------------------------


def test_openapi_schema_has_info(openapi_schema: dict) -> None:
    """Schema contains info block with title and version."""
    info = openapi_schema.get("info", {})
    assert info.get("title") == "Inventory Management System API"
    assert info.get("version") == "1.0.0"
    assert info.get("description"), "API description should not be empty"


def test_openapi_schema_has_paths(openapi_schema: dict) -> None:
    """Schema contains a non-empty paths object."""
    paths = openapi_schema.get("paths", {})
    assert isinstance(paths, dict)
    assert len(paths) > 0, "OpenAPI schema should have at least one path"


# ---------------------------------------------------------------------------
# Tests: all expected paths are present
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("path", EXPECTED_PATHS)
def test_expected_path_present(openapi_schema: dict, path: str) -> None:
    """Each expected API path is present in the OpenAPI schema."""
    paths = openapi_schema.get("paths", {})
    assert path in paths, (
        f"Expected path '{path}' not found in OpenAPI schema. "
        f"Available paths: {sorted(paths.keys())}"
    )


# ---------------------------------------------------------------------------
# Tests: all operations have summary and tags
# ---------------------------------------------------------------------------


def test_all_operations_have_summary(openapi_schema: dict) -> None:
    """Every operation in the schema has a non-empty summary."""
    http_methods = {"get", "post", "put", "patch", "delete", "head", "options"}
    missing_summary = []

    for path, path_item in openapi_schema.get("paths", {}).items():
        for method, operation in path_item.items():
            if method not in http_methods:
                continue
            summary = operation.get("summary", "").strip()
            if not summary:
                missing_summary.append(f"{method.upper()} {path}")

    assert not missing_summary, (
        f"The following operations are missing a summary:\n"
        + "\n".join(f"  - {op}" for op in missing_summary)
    )


def test_all_operations_have_tags(openapi_schema: dict) -> None:
    """Every operation in the schema has at least one tag assigned."""
    http_methods = {"get", "post", "put", "patch", "delete", "head", "options"}
    missing_tags = []

    for path, path_item in openapi_schema.get("paths", {}).items():
        for method, operation in path_item.items():
            if method not in http_methods:
                continue
            tags = operation.get("tags", [])
            if not tags:
                missing_tags.append(f"{method.upper()} {path}")

    assert not missing_tags, (
        f"The following operations are missing tags:\n"
        + "\n".join(f"  - {op}" for op in missing_tags)
    )


def test_expected_tags_present(openapi_schema: dict) -> None:
    """All expected tag groups appear in the schema."""
    http_methods = {"get", "post", "put", "patch", "delete", "head", "options"}
    found_tags: set[str] = set()

    for path_item in openapi_schema.get("paths", {}).values():
        for method, operation in path_item.items():
            if method not in http_methods:
                continue
            found_tags.update(operation.get("tags", []))

    for expected_tag in EXPECTED_TAGS:
        assert expected_tag in found_tags, (
            f"Expected tag '{expected_tag}' not found in any operation. "
            f"Found tags: {sorted(found_tags)}"
        )


# ---------------------------------------------------------------------------
# Tests: schema has components/schemas (Pydantic models)
# ---------------------------------------------------------------------------


def test_schema_has_components(openapi_schema: dict) -> None:
    """Schema contains components/schemas section with Pydantic models."""
    components = openapi_schema.get("components", {})
    schemas = components.get("schemas", {})
    assert len(schemas) > 0, "OpenAPI schema should have component schemas defined"


def test_key_schemas_present(openapi_schema: dict) -> None:
    """Key Pydantic schemas are present in the components section."""
    expected_schemas = [
        "LoginRequest",
        "TokenResponse",
        "ItemCreate",
        "ItemResponse",
        "UserCreate",
        "UserResponse",
        "RequestCreate",
        "RequestResponse",
        "ApprovalResponse",
        "StockInCreate",
        "StockMovementResponse",
        "AuditLogResponse",
    ]
    component_schemas = openapi_schema.get("components", {}).get("schemas", {})
    missing = [s for s in expected_schemas if s not in component_schemas]
    assert not missing, (
        f"The following schemas are missing from components:\n"
        + "\n".join(f"  - {s}" for s in missing)
    )


def test_key_schemas_have_examples(openapi_schema: dict) -> None:
    """Key request/response schemas have json_schema_extra examples defined."""
    schemas_with_examples = [
        "LoginRequest",
        "TokenResponse",
        "ItemCreate",
        "ItemResponse",
        "UserCreate",
        "UserResponse",
        "RequestCreate",
        "RequestResponse",
        "StockInCreate",
        "StockMovementResponse",
        "AuditLogResponse",
    ]
    component_schemas = openapi_schema.get("components", {}).get("schemas", {})
    missing_examples = []

    for schema_name in schemas_with_examples:
        schema = component_schemas.get(schema_name, {})
        if "example" not in schema:
            missing_examples.append(schema_name)

    assert not missing_examples, (
        f"The following schemas are missing 'example' (json_schema_extra):\n"
        + "\n".join(f"  - {s}" for s in missing_examples)
    )


# ---------------------------------------------------------------------------
# Tests: total route count
# ---------------------------------------------------------------------------


def test_total_route_count(openapi_schema: dict) -> None:
    """OpenAPI schema contains at least the expected number of paths."""
    paths = openapi_schema.get("paths", {})
    # We expect at least 20 paths (19 API paths + /health)
    assert len(paths) >= len(EXPECTED_PATHS), (
        f"Expected at least {len(EXPECTED_PATHS)} paths, found {len(paths)}. "
        f"Paths found: {sorted(paths.keys())}"
    )
