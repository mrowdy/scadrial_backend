"""
Tests for relationship router endpoints.
Relationships router is currently NOT workspace-scoped.
"""
import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI
from uuid import uuid4
from unittest.mock import Mock

from app.api.routers.relationships import router
from app.core.dependencies import get_db, get_workspace_access, WorkspaceAccess
from app.models.workspace import Workspace, WorkspaceRole


@pytest.fixture
def mock_workspace():
    workspace = Mock(spec=Workspace)
    workspace.id = uuid4()
    return workspace


@pytest.fixture
def mock_workspace_access(mock_workspace):
    def create_workspace_access():
        return WorkspaceAccess(mock_workspace, WorkspaceRole.OWNER)
    return create_workspace_access


@pytest.fixture
def mock_db_session():
    return Mock()


@pytest.fixture
def app_with_mocked_deps(mock_workspace_access, mock_db_session):
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_workspace_access] = mock_workspace_access
    app.dependency_overrides[get_db] = lambda: mock_db_session
    return app


@pytest.fixture
def client(app_with_mocked_deps):
    return TestClient(app_with_mocked_deps)


def test_relationship_router_exists():
    assert router is not None
    assert router.prefix == "/relationships"
    assert "relationships" in router.tags


def test_relationship_router_endpoints_exist():
    routes = [route.path for route in router.routes]
    expected_paths = [
        "/relationships/",
        "/relationships/{relationship_id}",
        "/relationships/entity/{entity_type}/{entity_id}",
        "/relationships/types",
        "/relationships/relationship-types"
    ]
    for path in expected_paths:
        assert path in routes


def test_relationship_schema_imports():
    from app.api.schemas_dir.campaign import (
        EntityRelationshipCreate,
        EntityRelationshipResponse,
        EntityListResponse
    )
    assert EntityRelationshipCreate is not None
    assert EntityRelationshipResponse is not None
    assert EntityListResponse is not None


def test_relationship_router_structure():
    for route in router.routes:
        if not hasattr(route, 'path'):
            continue
        assert "{workspace_id}" not in route.path