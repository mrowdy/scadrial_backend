import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI
from uuid import uuid4
from unittest.mock import Mock

from app.api.routers.locations import router
from app.core.dependencies import get_db, get_workspace_access, WorkspaceAccess
from app.models.workspace import Workspace, WorkspaceRole


@pytest.fixture
def mock_workspace():
    """Create a mock workspace for testing."""
    workspace = Mock(spec=Workspace)
    workspace.id = uuid4()
    workspace.name = "Test Workspace"
    workspace.description = "Test workspace for router testing"
    return workspace


@pytest.fixture
def mock_workspace_access(mock_workspace):
    """Create a mock WorkspaceAccess with owner permissions."""
    def create_workspace_access():
        return WorkspaceAccess(mock_workspace, WorkspaceRole.OWNER)
    return create_workspace_access


@pytest.fixture
def mock_db_session():
    """Create a mock database session."""
    return Mock()


@pytest.fixture
def app_with_mocked_deps(mock_workspace_access, mock_db_session):
    """Create a test FastAPI app with mocked dependencies."""
    app = FastAPI()
    app.include_router(router)
    
    # Override dependencies with mocks
    app.dependency_overrides[get_workspace_access] = mock_workspace_access
    app.dependency_overrides[get_db] = lambda: mock_db_session
    
    return app


@pytest.fixture
def client(app_with_mocked_deps):
    """Create a test client with mocked dependencies."""
    return TestClient(app_with_mocked_deps)


def test_location_router_exists():
    """Test that the location router can be imported with workspace scope."""
    assert router is not None
    assert router.prefix == "/workspaces/{workspace_id}/locations"
    assert "locations" in router.tags


def test_location_types_endpoint(client):
    """Test that location types endpoint works correctly."""
    workspace_id = uuid4()
    
    # The types endpoint is at /types/list not /types to avoid route ordering issues
    response = client.get(f"/workspaces/{workspace_id}/locations/types/list")
    
    # Should return 200 with a list of location types
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    expected_types = ["city", "region", "building", "dungeon"]
    for expected_type in expected_types:
        assert expected_type in data


def test_router_endpoints_exist():
    """Test that all expected workspace-scoped endpoints exist in the router."""
    routes = [route.path for route in router.routes]
    
    expected_workspace_scoped_paths = [
        "/workspaces/{workspace_id}/locations/",
        "/workspaces/{workspace_id}/locations/{location_id}",
        "/workspaces/{workspace_id}/locations/types/list",
        "/workspaces/{workspace_id}/locations/by-type/{location_type}",
        "/workspaces/{workspace_id}/locations/{location_id}/children",
        "/workspaces/{workspace_id}/locations/{location_id}/restore",
        "/workspaces/{workspace_id}/locations/roots/list"
    ]
    
    for path in expected_workspace_scoped_paths:
        assert path in routes, f"Expected path {path} not found in router routes"


def test_location_schema_imports():
    """Test that all required schemas can be imported."""
    from app.api.schemas_dir.campaign import (
        LocationCreate,
        LocationUpdate,
        LocationResponse,
        EntityListResponse  # Corrected schema name
    )
    
    # If we reach here, imports are successful
    assert LocationCreate is not None
    assert LocationUpdate is not None
    assert LocationResponse is not None
    assert EntityListResponse is not None


def test_workspace_scoped_router_structure():
    """Test that router has proper workspace-scoped structure."""
    # Verify all routes include workspace_id parameter
    for route in router.routes:
        # Skip OPTIONS routes that are auto-generated
        if not hasattr(route, 'path') or route.path.endswith("/openapi.json"):
            continue
            
        assert "{workspace_id}" in route.path, (
            f"Route {route.path} does not include workspace_id parameter"
        )


def test_workspace_access_dependency_injection():
    """Test that routes have proper workspace access dependency injection."""
    import inspect
    
    # Check that routes requiring workspace access have the dependency
    routes_requiring_workspace = [
        route for route in router.routes 
        if hasattr(route, 'endpoint') and callable(route.endpoint) 
        and not route.path.endswith("/types/list")  # types endpoint doesn't need workspace access
    ]
    
    for route in routes_requiring_workspace:
        if not hasattr(route, 'endpoint'):
            continue
            
        sig = inspect.signature(route.endpoint)
        param_names = list(sig.parameters.keys())
        
        # Should have workspace_access parameter
        assert 'workspace_access' in param_names, (
            f"Route {route.path} methods {getattr(route, 'methods', 'N/A')} "
            f"missing workspace_access dependency"
        )


def test_location_types_available():
    """Test that all location types are available."""
    from app.models.campaign import LocationType
    
    available_types = [loc_type.value for loc_type in LocationType]
    
    # Verify expected types exist
    expected_types = ["city", "region", "building", "dungeon"]
    for expected_type in expected_types:
        assert expected_type in available_types


def test_location_type_values_are_strings():
    """Test that location type values are strings."""
    from app.models.campaign import LocationType
    
    for loc_type in LocationType:
        assert isinstance(loc_type.value, str)
        assert len(loc_type.value) > 0