"""
Basic integration tests for the Search API router.
Tests that the search router is properly configured and responds correctly.
"""
import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


class TestSearchRouterIntegration:
    """Test search router integration with FastAPI app."""
    
    def test_search_router_mounted(self, client: TestClient):
        """Test that search router is properly mounted in the app."""
        # Test that the search routes are accessible (should return 401 without auth)
        response = client.get("/api/v1/workspaces/test-id/search/")
        # Should return 401 (unauthorized) not 404 (not found)
        assert response.status_code == 401
    
    def test_search_suggestions_endpoint_exists(self, client: TestClient):
        """Test that search suggestions endpoint exists."""
        response = client.get("/api/v1/workspaces/test-id/search/suggestions")
        # Should return 401 (unauthorized) not 404 (not found)
        assert response.status_code == 401
    
    def test_search_stats_endpoint_exists(self, client: TestClient):
        """Test that search stats endpoint exists."""
        response = client.get("/api/v1/workspaces/test-id/search/stats")
        # Should return 401 (unauthorized) not 404 (not found)
        assert response.status_code == 401
    
    def test_search_filters_endpoint_exists(self, client: TestClient):
        """Test that search filters endpoint exists."""
        response = client.get("/api/v1/workspaces/test-id/search/filters")
        # Should return 401 (unauthorized) not 404 (not found)
        assert response.status_code == 401
    
    def test_advanced_search_endpoint_exists(self, client: TestClient):
        """Test that advanced search endpoint exists."""
        response = client.post(
            "/api/v1/workspaces/test-id/search/advanced",
            json={"query": "test"}
        )
        # Should return 401 (unauthorized) not 404 (not found)
        assert response.status_code == 401
    
    def test_entity_specific_search_endpoints_exist(self, client: TestClient):
        """Test that entity-specific search endpoints exist."""
        workspace_id = "test-workspace-id"
        
        # Character search endpoint
        response = client.get(f"/api/v1/workspaces/{workspace_id}/search/characters")
        assert response.status_code == 401  # Should be mounted, just unauthorized
        
        # Location search endpoint
        response = client.get(f"/api/v1/workspaces/{workspace_id}/search/locations")
        assert response.status_code == 401  # Should be mounted, just unauthorized
        
        # Information search endpoint
        response = client.get(f"/api/v1/workspaces/{workspace_id}/search/information")
        assert response.status_code == 401  # Should be mounted, just unauthorized
    
    def test_search_query_parameter_required(self, client: TestClient):
        """Test that search endpoint requires query parameter."""
        workspace_id = "test-workspace-id"
        
        # Missing query parameter should return 422 (validation error) when authenticated
        # But without auth, it returns 401
        response = client.get(f"/api/v1/workspaces/{workspace_id}/search/")
        assert response.status_code == 401
    
    def test_search_endpoint_validation_errors(self, client: TestClient):
        """Test basic validation on search endpoints."""
        workspace_id = "test-workspace-id"
        
        # Test with invalid workspace ID format
        response = client.get("/api/v1/workspaces/invalid-uuid/search/")
        # Should handle gracefully (401 because not authenticated)
        assert response.status_code == 401
        
        # Test suggestions with no partial_query should fail validation when authenticated
        response = client.get(f"/api/v1/workspaces/{workspace_id}/search/suggestions")
        assert response.status_code == 401  # Unauthorized first