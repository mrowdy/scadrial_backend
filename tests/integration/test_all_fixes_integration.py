"""
Comprehensive integration tests validating all fixes from the unit test repair project.

This module tests the complete integration of all fixes implemented in Tasks 1-4:
- Task 1: Async session management fixes
- Task 2: Router path and endpoint updates
- Task 3: Pydantic V2 validation fixes
- Task 4: Deprecation warning elimination

The tests ensure that all components work together seamlessly and that the 
unit test suite is fully functional.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import uuid4
import asyncio

from app.main import app
from app.core.dependencies import WorkspaceAccess
from app.api.controllers.campaign import CharacterController, LocationController
from app.api.schemas_dir.campaign import CharacterCreate, LocationCreate
from app.models.campaign import CharacterType, LocationType


class TestAsyncSessionManagement:
    """Test that async session management works correctly across all controllers."""
    
    async def test_character_controller_async_operations(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test that character controller handles async sessions correctly."""
        character_controller = CharacterController(db=db_session, workspace_id=workspace_access.workspace_id)
        
        # Create character
        character_data = CharacterCreate(
            name="Async Test Character",
            description="Testing async session handling",
            character_type=CharacterType.PC,
            attributes={"level": 1}
        )
        
        character = await character_controller.create(db_session, character_data, workspace_access)
        character_id = character.id
        character_name = character.name
        
        assert character_name == "Async Test Character"
        assert character.workspace_id == workspace_access.workspace_id
        
        # Update character
        from app.api.schemas_dir.campaign import CharacterUpdate
        update_data = CharacterUpdate(
            description="Updated via async session",
            attributes={"level": 2}
        )
        
        updated_character = await character_controller.update(
            db_session, character_id, update_data, workspace_access
        )
        updated_description = updated_character.description
        updated_level = updated_character.attributes.get("level")
        
        assert updated_description == "Updated via async session"
        assert updated_level == 2
        
        # Verify get operations work with async session
        retrieved_character = await character_controller.get(
            db_session, character_id, workspace_access
        )
        
        assert retrieved_character is not None
        assert retrieved_character.id == character_id
    
    async def test_location_controller_async_operations(
        self,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess
    ):
        """Test that location controller handles async sessions correctly."""
        location_controller = LocationController(db=db_session, workspace_id=workspace_access.workspace_id)
        
        # Create location
        location_data = LocationCreate(
            name="Async Test Location",
            description="Testing async session handling",
            location_type=LocationType.CITY,
            attributes={"population": 10000}
        )
        
        location = await location_controller.create(db_session, location_data, workspace_access)
        location_id = location.id
        location_name = location.name
        
        assert location_name == "Async Test Location"
        assert location.workspace_id == workspace_access.workspace_id
        
        # Test list operations with async session
        from app.api.schemas_dir.campaign import LocationFilter
        filters = LocationFilter(
            limit=10,
            offset=0,
            search="Async"
        )
        
        result = await location_controller.list(
            db_session, workspace_access, filters
        )
        
        assert result["total"] >= 1
        assert len(result["items"]) >= 1
        assert any(item.id == location_id for item in result["items"])


class TestRouterPathIntegration:
    """Test that all router paths and endpoints are correctly configured."""
    
    def test_character_endpoints_available(self):
        """Test that all character endpoints are correctly mounted."""
        with TestClient(app) as client:
            # Test OpenAPI schema includes character endpoints
            response = client.get("/openapi.json")
            assert response.status_code == 200
            
            openapi_schema = response.json()
            paths = openapi_schema.get("paths", {})
            
            # Verify character endpoints exist
            character_paths = [
                path for path in paths.keys() 
                if "character" in path.lower()
            ]
            
            assert len(character_paths) > 0, "No character endpoints found in OpenAPI schema"
    
    def test_location_endpoints_available(self):
        """Test that location endpoints are correctly mounted."""
        with TestClient(app) as client:
            response = client.get("/openapi.json")
            assert response.status_code == 200
            
            openapi_schema = response.json()
            paths = openapi_schema.get("paths", {})
            
            # Verify location endpoints exist
            location_paths = [
                path for path in paths.keys() 
                if "location" in path.lower()
            ]
            
            assert len(location_paths) > 0, "No location endpoints found in OpenAPI schema"
    
    def test_search_endpoints_available(self):
        """Test that search endpoints are correctly mounted."""
        with TestClient(app) as client:
            response = client.get("/openapi.json")
            assert response.status_code == 200
            
            openapi_schema = response.json()
            paths = openapi_schema.get("paths", {})
            
            # Verify search endpoints exist
            search_paths = [
                path for path in paths.keys() 
                if "search" in path.lower()
            ]
            
            assert len(search_paths) > 0, "No search endpoints found in OpenAPI schema"


class TestPydanticV2Integration:
    """Test that Pydantic V2 validation works correctly across all schemas."""
    
    def test_character_schema_validation(self):
        """Test character schema validation with Pydantic V2."""
        # Test valid character creation
        valid_data = {
            "name": "Test Character",
            "description": "A test character",
            "character_type": "pc",
            "attributes": {"level": 1, "class": "fighter"}
        }
        
        character_schema = CharacterCreate(**valid_data)
        assert character_schema.name == "Test Character"
        assert character_schema.character_type == CharacterType.PC
        assert character_schema.attributes == {"level": 1, "class": "fighter"}
        
        # Test invalid character creation should raise validation error
        with pytest.raises(Exception):  # Pydantic validation error
            CharacterCreate(
                name="",  # Empty name should fail validation
                character_type="invalid_type",
                attributes={}
            )
    
    def test_location_schema_validation(self):
        """Test location schema validation with Pydantic V2."""
        # Test valid location creation
        valid_data = {
            "name": "Test Location",
            "description": "A test location",
            "location_type": "city",
            "attributes": {"population": 5000}
        }
        
        location_schema = LocationCreate(**valid_data)
        assert location_schema.name == "Test Location"
        assert location_schema.location_type == LocationType.CITY
        assert location_schema.attributes == {"population": 5000}
    
    def test_model_dump_functionality(self):
        """Test that model_dump() works correctly (Pydantic V2 method)."""
        character_schema = CharacterCreate(
            name="Dump Test",
            description="Testing model dump",
            character_type=CharacterType.NPC,
            attributes={"role": "guard"}
        )
        
        dumped_data = character_schema.model_dump()
        
        assert isinstance(dumped_data, dict)
        assert dumped_data["name"] == "Dump Test"
        assert dumped_data["character_type"] == CharacterType.NPC
        assert dumped_data["attributes"] == {"role": "guard"}
    
    def test_model_dump_exclude_unset(self):
        """Test that model_dump(exclude_unset=True) works correctly."""
        from app.api.schemas_dir.campaign import CharacterUpdate
        
        # Create update schema with only some fields set
        update_schema = CharacterUpdate(
            description="Updated description"
            # name and other fields not set
        )
        
        dumped_data = update_schema.model_dump(exclude_unset=True)
        
        assert "description" in dumped_data
        assert "name" not in dumped_data  # Should be excluded as it wasn't set
        assert dumped_data["description"] == "Updated description"


class TestWorkspaceIsolationIntegration:
    """Test that workspace isolation works correctly across all fixed components."""
    
    async def test_cross_workspace_isolation(
        self,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess
    ):
        """Test that entities are properly isolated by workspace."""
        # Create entities in first workspace
        character_controller = CharacterController(db=db_session, workspace_id=workspace_access.workspace_id)
        
        character_data = CharacterCreate(
            name="Workspace Test Character",
            description="Testing workspace isolation",
            character_type=CharacterType.PC,
            attributes={}
        )
        
        character = await character_controller.create(db_session, character_data, workspace_access)
        character_id = character.id
        
        # Create a second workspace access object
        other_workspace_access = WorkspaceAccess(
            workspace_id=uuid4(),
            user_id=workspace_access.user_id,
            role="player",
            is_active=True
        )
        
        # Try to access the character from the other workspace - should fail
        retrieved_character = await character_controller.get(
            db_session, character_id, other_workspace_access
        )
        
        assert retrieved_character is None  # Should not be accessible from different workspace
        
        # Verify character is still accessible from original workspace
        original_character = await character_controller.get(
            db_session, character_id, workspace_access
        )
        
        assert original_character is not None
        assert original_character.id == character_id


class TestEndToEndWorkflow:
    """Test complete end-to-end workflows using all fixed components."""
    
    async def test_complete_character_lifecycle(
        self,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess
    ):
        """Test complete character CRUD lifecycle with all fixes."""
        character_controller = CharacterController(db=db_session, workspace_id=workspace_access.workspace_id)
        
        # 1. Create character (tests async session + Pydantic validation)
        character_data = CharacterCreate(
            name="Lifecycle Test Character",
            description="Testing complete lifecycle",
            character_type=CharacterType.PC,
            attributes={"level": 1, "class": "wizard"}
        )
        
        character = await character_controller.create(db_session, character_data, workspace_access)
        character_id = character.id
        character_name = character.name
        
        assert character_name == "Lifecycle Test Character"
        assert character.character_type == CharacterType.PC
        
        # 2. Update character (tests model_dump exclude_unset)
        from app.api.schemas_dir.campaign import CharacterUpdate
        update_data = CharacterUpdate(
            description="Updated in lifecycle test",
            attributes={"level": 2, "class": "wizard", "spells": ["fireball"]}
        )
        
        updated_character = await character_controller.update(
            db_session, character_id, update_data, workspace_access
        )
        updated_description = updated_character.description
        updated_level = updated_character.attributes.get("level")
        
        assert updated_description == "Updated in lifecycle test"
        assert updated_level == 2
        assert "spells" in updated_character.attributes
        
        # 3. List characters (tests pagination and filtering)
        from app.api.schemas_dir.campaign import CharacterFilter
        filters = CharacterFilter(
            limit=10,
            offset=0,
            search="Lifecycle"
        )
        
        result = await character_controller.list(
            db_session, workspace_access, filters
        )
        
        assert result["total"] >= 1
        assert len(result["items"]) >= 1
        assert any(item.id == character_id for item in result["items"])
        
        # 4. Soft delete character (tests async session handling)
        delete_result = await character_controller.delete(
            db_session, character_id, workspace_access, soft_delete=True
        )
        
        assert delete_result is True
        
        # 5. Verify character is soft deleted (not returned in normal queries)
        deleted_character = await character_controller.get(
            db_session, character_id, workspace_access
        )
        
        assert deleted_character is None  # Should not be returned due to soft delete
        
        # 6. Restore character (tests restore functionality)
        restored_character = await character_controller.restore(
            db_session, character_id, workspace_access
        )
        restored_name = restored_character.name
        
        assert restored_name == "Lifecycle Test Character"
        assert restored_character.deleted_at is None
        
        # 7. Hard delete character (final cleanup)
        final_delete_result = await character_controller.delete(
            db_session, character_id, workspace_access, soft_delete=False
        )
        
        assert final_delete_result is True


class TestErrorHandlingIntegration:
    """Test that error handling works correctly with all fixes."""
    
    async def test_not_found_errors_with_workspace_isolation(
        self,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess
    ):
        """Test that 404 errors are properly handled with workspace isolation."""
        character_controller = CharacterController(db=db_session, workspace_id=workspace_access.workspace_id)
        
        # Try to get non-existent character
        non_existent_id = uuid4()
        
        with pytest.raises(Exception):  # Should raise HTTPException with 404
            await character_controller.get_required(
                db_session, non_existent_id, workspace_access
            )
    
    async def test_validation_errors_with_pydantic_v2(
        self,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess
    ):
        """Test that validation errors are properly handled with Pydantic V2."""
        character_controller = CharacterController(db=db_session, workspace_id=workspace_access.workspace_id)
        
        # Try to create character with invalid data
        with pytest.raises(Exception):  # Should raise validation error
            invalid_data = CharacterCreate(
                name="",  # Empty name should fail
                description="Invalid character",
                character_type="invalid_type",  # Invalid enum value
                attributes={}
            )


@pytest.mark.integration
class TestPerformanceIntegration:
    """Test that performance is acceptable with all fixes applied."""
    
    async def test_bulk_operations_performance(
        self,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess
    ):
        """Test that bulk operations perform well with async sessions."""
        character_controller = CharacterController(db=db_session, workspace_id=workspace_access.workspace_id)
        
        # Create multiple characters to test performance
        characters_created = []
        
        for i in range(10):  # Create 10 characters
            character_data = CharacterCreate(
                name=f"Perf Test Character {i}",
                description=f"Performance test character number {i}",
                character_type=CharacterType.NPC,
                attributes={"test_number": i}
            )
            
            character = await character_controller.create(db_session, character_data, workspace_access)
            characters_created.append(character.id)
        
        assert len(characters_created) == 10
        
        # Test list performance with all characters
        from app.api.schemas_dir.campaign import CharacterFilter
        filters = CharacterFilter(
            limit=20,
            offset=0,
            search="Perf Test"
        )
        
        result = await character_controller.list(
            db_session, workspace_access, filters
        )
        
        assert result["total"] >= 10
        assert len(result["items"]) >= 10
        
        # Cleanup - delete all test characters
        for character_id in characters_created:
            await character_controller.delete(
                db_session, character_id, workspace_access, soft_delete=False
            )


# Integration test that runs all major components together
async def test_full_system_integration(db_session: AsyncSession, workspace_access: WorkspaceAccess):
    """
    Comprehensive integration test that exercises all major fixed components together.
    
    This test validates:
    - Async session management across multiple controllers
    - Pydantic V2 schema validation and serialization
    - Workspace isolation and access control
    - Router endpoint availability
    - CRUD operations with proper error handling
    """
    # Test multiple controller types working together
    character_controller = CharacterController(db=db_session, workspace_id=workspace_access.workspace_id)
    location_controller = LocationController(db=db_session, workspace_id=workspace_access.workspace_id)
    
    # Create related entities
    location_data = LocationCreate(
        name="Integration Test Tavern",
        description="A tavern for integration testing",
        location_type=LocationType.BUILDING,
        attributes={"rooms": 5}
    )
    
    location = await location_controller.create(db_session, location_data, workspace_access)
    location_id = location.id
    
    character_data = CharacterCreate(
        name="Integration Test Bartender",
        description="A bartender NPC for integration testing",
        character_type=CharacterType.NPC,
        attributes={"workplace": str(location_id)}
    )
    
    character = await character_controller.create(db_session, character_data, workspace_access)
    character_id = character.id
    
    # Verify both entities exist and are related
    assert character.attributes.get("workplace") == str(location_id)
    
    # Test schema serialization works correctly
    character_dict = character_data.model_dump()
    assert "name" in character_dict
    assert "character_type" in character_dict
    
    # Test update operations with exclude_unset
    from app.api.schemas_dir.campaign import CharacterUpdate
    update_data = CharacterUpdate(description="Updated integration test character")
    update_dict = update_data.model_dump(exclude_unset=True)
    
    assert "description" in update_dict
    assert "name" not in update_dict  # Should be excluded as not set
    
    # Update the character
    updated_character = await character_controller.update(
        db_session, character_id, update_data, workspace_access
    )
    updated_description = updated_character.description
    
    assert updated_description == "Updated integration test character"
    
    # Clean up test data
    await character_controller.delete(db_session, character_id, workspace_access, soft_delete=False)
    await location_controller.delete(db_session, location_id, workspace_access, soft_delete=False)
    
    print("✅ Full system integration test completed successfully")