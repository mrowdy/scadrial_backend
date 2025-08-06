"""
Core functionality test to demonstrate Task 2 implementation working correctly.
This test verifies the key components implemented for Task 2: Core API Infrastructure.
"""
import pytest
from uuid import uuid4
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.controllers.entity import EntityController
from app.api.schemas_dir.campaign import CharacterCreate, CharacterUpdate, CharacterFilter
from app.models.campaign import Character, CharacterType
from app.models.user import User
from app.models.workspace import Workspace, WorkspaceRole
from app.core.dependencies import WorkspaceAccess


class TestCoreInfrastructure:
    """Test that core API infrastructure is working correctly."""

    async def test_complete_crud_workflow(self, db_session: AsyncSession):
        """Test complete CRUD workflow with workspace isolation."""
        
        # Setup: Create user and workspace
        user = User(
            email="test@example.com",
            password_hash="$2b$12$test.hash.here",
            is_verified=True,
            is_active=True
        )
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        workspace = Workspace(
            name="Test Campaign",
            description="A test RPG campaign",
            owner_id=user.id,
            settings={"theme": "dark", "system": "D&D 5e"}
        )
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        
        # Create workspace access (demonstrates workspace dependency)
        workspace_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        
        # Initialize entity controller (demonstrates generic controller)
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # 1. CREATE: Test entity creation with workspace scoping
        character_data = CharacterCreate(
            name="Aragorn",
            description="A ranger of Gondor, rightful king",
            character_type=CharacterType.PC,
            attributes={
                "level": 5,
                "class": "Ranger", 
                "race": "Human",
                "strength": 16,
                "dexterity": 15,
                "constitution": 14
            }
        )
        
        created_character = await controller.create(db_session, character_data, workspace_access)
        
        # Verify creation
        assert created_character.id is not None
        assert created_character.name == "Aragorn"
        assert created_character.character_type == CharacterType.PC
        assert created_character.workspace_id == workspace_access.workspace_id
        assert created_character.attributes["level"] == 5
        assert created_character.deleted_at is None
        
        character_id = created_character.id
        
        # 2. READ: Test entity retrieval with workspace scoping
        retrieved_character = await controller.get(db_session, character_id, workspace_access)
        
        assert retrieved_character is not None
        assert retrieved_character.id == character_id
        assert retrieved_character.name == "Aragorn"
        assert retrieved_character.workspace_id == workspace_access.workspace_id
        
        # 3. UPDATE: Test entity updates
        update_data = CharacterUpdate(
            name="Aragorn, Son of Arathorn",
            attributes={
                "level": 6,
                "class": "Ranger",
                "race": "Human", 
                "title": "King of Gondor",
                "strength": 16,
                "dexterity": 15,
                "constitution": 14
            }
        )
        
        updated_character = await controller.update(db_session, character_id, update_data, workspace_access)
        
        assert updated_character.name == "Aragorn, Son of Arathorn"
        assert updated_character.attributes["level"] == 6
        assert updated_character.attributes["title"] == "King of Gondor"
        assert updated_character.updated_at >= created_character.updated_at
        
        # 4. LIST: Test entity listing with filters
        filters = CharacterFilter(limit=10, offset=0)
        list_result = await controller.list(db_session, workspace_access, filters)
        
        assert list_result["total"] == 1
        assert len(list_result["items"]) == 1
        assert list_result["items"][0].id == character_id
        assert list_result["has_more"] is False
        
        # 5. COUNT: Test entity counting
        count = await controller.count(db_session, workspace_access)
        assert count == 1
        
        # 6. EXISTS: Test entity existence check
        exists = await controller.exists(db_session, character_id, workspace_access)
        assert exists is True
        
        non_existent_id = uuid4()
        exists_false = await controller.exists(db_session, non_existent_id, workspace_access)
        assert exists_false is False
        
        # 7. SOFT DELETE: Test soft deletion
        delete_result = await controller.delete(db_session, character_id, workspace_access, soft_delete=True)
        assert delete_result is True
        
        # Verify soft deletion - entity should not be visible in normal queries
        retrieved_after_delete = await controller.get(db_session, character_id, workspace_access)
        assert retrieved_after_delete is None
        
        count_after_delete = await controller.count(db_session, workspace_access)
        assert count_after_delete == 0
        
        # But should be included when explicitly including deleted
        count_with_deleted = await controller.count(db_session, workspace_access, include_deleted=True)
        assert count_with_deleted == 1
        
        # 8. RESTORE: Test entity restoration
        restored_character = await controller.restore(db_session, character_id, workspace_access)
        
        assert restored_character.id == character_id
        assert restored_character.name == "Aragorn, Son of Arathorn"
        assert restored_character.deleted_at is None
        
        # Verify restoration - entity should be visible again
        retrieved_after_restore = await controller.get(db_session, character_id, workspace_access)
        assert retrieved_after_restore is not None
        
        count_after_restore = await controller.count(db_session, workspace_access)
        assert count_after_restore == 1

    async def test_workspace_access_permissions(self, db_session: AsyncSession):
        """Test workspace access control and permission levels."""
        
        # Create user and workspace
        user = User(email="test@example.com", password_hash="hash", is_verified=True, is_active=True)
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        workspace = Workspace(name="Test Workspace", owner_id=user.id, settings={})
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        
        # Test different permission levels
        owner_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        gm_access = WorkspaceAccess(workspace, WorkspaceRole.GM)
        player_access = WorkspaceAccess(workspace, WorkspaceRole.PLAYER)
        
        # Owner permissions
        assert owner_access.can_read() is True
        assert owner_access.can_write() is True
        assert owner_access.can_manage() is True
        
        # GM permissions
        assert gm_access.can_read() is True
        assert gm_access.can_write() is True
        assert gm_access.can_manage() is False
        
        # Player permissions
        assert player_access.can_read() is True
        assert player_access.can_write() is False
        assert player_access.can_manage() is False
        
        # Test workspace ID is properly stored
        assert owner_access.workspace_id == workspace.id
        assert gm_access.workspace_id == workspace.id
        assert player_access.workspace_id == workspace.id

    async def test_pydantic_schema_validation(self, db_session: AsyncSession):
        """Test Pydantic schema validation works correctly."""
        
        # Test valid character creation
        valid_character = CharacterCreate(
            name="Legolas",
            description="An elven archer",
            character_type=CharacterType.PC,
            attributes={"class": "Ranger", "race": "Elf"}
        )
        
        assert valid_character.name == "Legolas"
        assert valid_character.character_type == CharacterType.PC
        assert valid_character.attributes["class"] == "Ranger"
        
        # Test character update schema
        update_data = CharacterUpdate(
            name="Legolas Greenleaf",
            attributes={"class": "Ranger", "race": "Elf", "level": 5}
        )
        
        # Verify only provided fields are included
        update_dict = update_data.model_dump(exclude_unset=True)
        assert "name" in update_dict
        assert "attributes" in update_dict
        assert "description" not in update_dict  # Not provided
        assert "character_type" not in update_dict  # Not provided
        
        # Test filtering schema
        filters = CharacterFilter(
            search="Legolas",
            character_type=CharacterType.PC,
            limit=20,
            offset=0,
            order_by="name",
            order_dir="asc"
        )
        
        assert filters.search == "Legolas"
        assert filters.character_type == CharacterType.PC
        assert filters.limit == 20
        assert filters.order_by == "name"
        assert filters.order_dir == "asc"

    async def test_async_patterns(self, db_session: AsyncSession):
        """Test that async patterns are working correctly."""
        
        # Setup
        user = User(email="async@example.com", password_hash="hash", is_verified=True, is_active=True)
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        workspace = Workspace(name="Async Test", owner_id=user.id, settings={})
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        
        workspace_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Test async entity creation
        characters = []
        for i in range(3):
            char_data = CharacterCreate(
                name=f"Character {i}",
                character_type=CharacterType.PC if i % 2 == 0 else CharacterType.NPC
            )
            character = await controller.create(db_session, char_data, workspace_access)
            characters.append(character)
        
        # Test async listing
        filters = CharacterFilter(limit=10, offset=0)
        result = await controller.list(db_session, workspace_access, filters)
        
        assert result["total"] == 3
        assert len(result["items"]) == 3
        
        # Test async search
        search_filters = CharacterFilter(search="Character 1", limit=10, offset=0)
        search_result = await controller.list(db_session, workspace_access, search_filters)
        
        assert search_result["total"] == 1
        assert search_result["items"][0].name == "Character 1"

    def test_type_safety(self):
        """Test that type annotations are working correctly."""
        
        # This test verifies that our generic type system is properly set up
        # The EntityController should be properly typed for the Character model
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Verify the controller has the correct model
        assert controller.model == Character
        
        # Test schema validation at the type level
        character_data = CharacterCreate(
            name="Type Test",
            character_type=CharacterType.PC
        )
        
        # This should work without type issues
        assert isinstance(character_data, CharacterCreate)
        assert character_data.character_type == CharacterType.PC