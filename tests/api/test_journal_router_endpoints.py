"""
Tests for journal router endpoints.

This module tests the journal router's endpoint structure and behavior.
Journals router is currently NOT workspace-scoped (based on main app routes).
"""
import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI
from uuid import uuid4
from unittest.mock import Mock

from app.api.routers.journals import router
from app.core.dependencies import get_db, get_workspace_access, WorkspaceAccess
from app.models.workspace import Workspace, WorkspaceRole


@pytest.fixture
def mock_workspace():
    """Create a mock workspace for testing."""
    workspace = Mock(spec=Workspace)
    workspace.id = uuid4()
    workspace.name = "Test Workspace"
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


def test_journal_router_exists():
    """Test that the journal router can be imported - currently NOT workspace-scoped."""
    assert router is not None
    # Currently journals router is NOT workspace-scoped
    assert router.prefix == "/journals"
    assert "journals" in router.tags


def test_journal_router_endpoints_exist():
    """Test that all expected endpoints exist in the journal router."""
    routes = [route.path for route in router.routes]
    
    # Based on main app routes
    expected_core_paths = [
        "/journals/",
        "/journals/{entry_id}",
        "/journals/timeline",
        "/journals/major-events", 
        "/journals/entry-types",
        "/journals/types/{entry_type}",
        "/journals/date-range/{start_date}/{end_date}",
        "/journals/{entry_id}/major-event"
    ]
    
    for path in expected_core_paths:
        assert path in routes, f"Expected path {path} not found in router routes"


def test_journal_schema_imports():
    """Test that all required schemas can be imported."""
    from app.api.schemas_dir.campaign import (
        JournalEntryCreate,
        JournalEntryUpdate,
        JournalEntryResponse,
        EntityListResponse
    )
    
    assert JournalEntryCreate is not None
    assert JournalEntryUpdate is not None
    assert JournalEntryResponse is not None
    assert EntityListResponse is not None


def test_journal_router_structure():
    """Test that journal router has current structure (not workspace-scoped yet)."""
    # Verify that routes do NOT include workspace_id parameter (current state)
    for route in router.routes:
        if not hasattr(route, 'path') or route.path.endswith("/openapi.json"):
            continue
            
        # Current journals router is NOT workspace-scoped
        assert "{workspace_id}" not in route.path, (
            f"Route {route.path} unexpectedly includes workspace_id parameter. "
            f"Journals router is currently NOT workspace-scoped."
        )


def test_journal_entry_types():
    """Test journal entry types are available."""
    from app.models.campaign import JournalEntryType
    
    # Verify expected journal entry types exist (actual values)
    available_types = [entry_type.value for entry_type in JournalEntryType]
    expected_types = ["general", "world_event", "campaign_note"]
    
    for expected_type in expected_types:
        assert expected_type in available_types


def test_journal_router_methods():
    """Test that journal router has expected HTTP methods."""
    # Check that main CRUD routes have expected methods
    create_routes = [route for route in router.routes 
                    if route.path == "/journals/" and hasattr(route, 'methods')]
    
    # Should have POST and GET for /journals/
    methods_found = set()
    for route in create_routes:
        methods_found.update(route.methods)
    
    assert "POST" in methods_found, "POST method missing for journal entry creation"
    assert "GET" in methods_found, "GET method missing for journal entries listing"