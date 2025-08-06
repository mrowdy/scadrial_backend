"""
Basic integration tests for the Character API router.
Tests that the router is properly configured and responds correctly.
"""
import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


class TestCharacterRouterIntegration:
    """Test character router integration with FastAPI app."""
    
    def test_character_router_mounted(self, client: TestClient):
        """Test that character router is properly mounted in the app."""
        # Test that the character routes are accessible (should return 401 without auth)
        response = client.get("/api/v1/workspaces/test-id/characters/")
        # Should return 401 (unauthorized) not 404 (not found)
        assert response.status_code == 401
    
    def test_character_types_endpoint_exists(self, client: TestClient):
        """Test that character types endpoint exists."""
        response = client.get("/api/v1/workspaces/test-id/characters/types")
        # Should return 401 (unauthorized) not 404 (not found)
        assert response.status_code == 401
    
    def test_character_stats_endpoint_exists(self, client: TestClient):
        """Test that character stats endpoint exists."""
        response = client.get("/api/v1/workspaces/test-id/characters/stats")
        # Should return 401 (unauthorized) not 404 (not found)
        assert response.status_code == 401
    
    def test_character_by_type_endpoint_exists(self, client: TestClient):
        """Test that character by type endpoint exists."""
        response = client.get("/api/v1/workspaces/test-id/characters/by-type/npc")
        # Should return 401 (unauthorized) not 404 (not found)
        assert response.status_code == 401
    
    def test_character_crud_endpoints_exist(self, client: TestClient):
        """Test that basic CRUD endpoints exist."""
        workspace_id = "test-workspace-id"
        character_id = "test-character-id"
        
        # GET individual character
        response = client.get(f"/api/v1/workspaces/{workspace_id}/characters/{character_id}")
        assert response.status_code == 401  # Not 404
        
        # POST create character
        response = client.post(f"/api/v1/workspaces/{workspace_id}/characters/", json={})
        assert response.status_code == 401  # Not 404
        
        # PATCH update character (the actual endpoint is PATCH, not PUT)
        response = client.patch(f"/api/v1/workspaces/{workspace_id}/characters/{character_id}", json={})
        assert response.status_code == 401  # Not 404
        
        # DELETE character
        response = client.delete(f"/api/v1/workspaces/{workspace_id}/characters/{character_id}")
        assert response.status_code == 401  # Not 404
    
    def test_openapi_schema_includes_characters(self, client: TestClient):
        """Test that OpenAPI schema includes character endpoints."""
        response = client.get("/openapi.json")
        assert response.status_code == 200
        
        schema = response.json()
        paths = schema.get("paths", {})
        
        # Check that character endpoints are in the schema
        character_endpoints = [
            "/api/v1/workspaces/{workspace_id}/characters/",
            "/api/v1/workspaces/{workspace_id}/characters/{character_id}",
            "/api/v1/workspaces/{workspace_id}/characters/types",
            "/api/v1/workspaces/{workspace_id}/characters/stats",
            "/api/v1/workspaces/{workspace_id}/characters/by-type/{character_type}"
        ]
        
        for endpoint in character_endpoints:
            assert endpoint in paths, f"Endpoint {endpoint} not found in OpenAPI schema"
    
    def test_character_schema_definitions(self, client: TestClient):
        """Test that character schemas are properly defined in OpenAPI."""
        response = client.get("/openapi.json")
        assert response.status_code == 200
        
        schema = response.json()
        components = schema.get("components", {})
        schemas = components.get("schemas", {})
        
        # Check that character schemas are defined
        character_schemas = [
            "CharacterCreate",
            "CharacterUpdate", 
            "CharacterResponse",
            "EntityListResponse"  # The actual schema name used by the router
        ]
        
        for schema_name in character_schemas:
            assert schema_name in schemas, f"Schema {schema_name} not found in OpenAPI definitions"
    
    def test_character_endpoints_have_proper_tags(self, client: TestClient):
        """Test that character endpoints have proper tags."""
        response = client.get("/openapi.json")
        assert response.status_code == 200
        
        schema = response.json()
        paths = schema.get("paths", {})
        
        # Check a few character endpoints for proper tagging
        character_list_path = "/api/v1/workspaces/{workspace_id}/characters/"
        if character_list_path in paths:
            get_operation = paths[character_list_path].get("get", {})
            tags = get_operation.get("tags", [])
            assert "characters" in tags, "Character endpoints should be tagged with 'characters'"
    
    def test_character_type_enum_in_schema(self, client: TestClient):
        """Test that CharacterType enum is properly defined in schema."""
        response = client.get("/openapi.json")
        assert response.status_code == 200
        
        schema = response.json()
        components = schema.get("components", {})
        schemas = components.get("schemas", {})
        
        # Check for CharacterType enum schema directly
        if "CharacterType" in schemas:
            char_type_schema = schemas["CharacterType"]
            if "enum" in char_type_schema:
                enum_values = char_type_schema["enum"]
                expected_types = ["npc", "pc", "monster"]
                for expected_type in expected_types:
                    assert expected_type in enum_values, f"Character type '{expected_type}' not found in enum"
                return  # Test passed
        
        # Fallback: Find CharacterType reference in character schemas
        character_type_ref_found = False
        for schema_name, schema_def in schemas.items():
            if "character_type" in schema_def.get("properties", {}):
                char_type_prop = schema_def["properties"]["character_type"]
                if "$ref" in char_type_prop and "CharacterType" in char_type_prop["$ref"]:
                    character_type_ref_found = True
                    break
        
        assert character_type_ref_found, "CharacterType enum or reference not found in schemas"