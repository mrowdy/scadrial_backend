"""
Comprehensive tests for Character entity CRUD operations and relationships.
Tests the CharacterController with both legacy and new EntityController patterns.
"""
import pytest
from uuid import uuid4, UUID
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException
from datetime import datetime, timezone

from app.models.user import User
from app.models.workspace import Workspace
from app.models.campaign import Character, CharacterType, EntityRelationship, EntityType
from app.api.controllers.campaign import CharacterController
from app.api.schemas_dir.campaign import (
    CharacterCreate, 
    CharacterUpdate, 
    CharacterFilter,
    EntityRelationshipCreate
)
from app.core.dependencies import WorkspaceAccess


@pytest.fixture
async def test_user(db_session: AsyncSession):
    """Create a test user."""
    user = User(
        email="test@example.com",
        password_hash="$2b$12$test.hash.here",
        is_verified=True,
        is_active=True
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
async def test_workspace(db_session: AsyncSession, test_user: User):
    """Create a test workspace."""
    workspace = Workspace(
        name="Test Campaign",
        description="A test campaign workspace",
        owner_id=test_user.id,
        settings={"theme": "dark"}
    )
    db_session.add(workspace)
    await db_session.commit()
    await db_session.refresh(workspace)
    return workspace


@pytest.fixture
async def workspace_access(workspace_access_factory, test_workspace: Workspace):
    """Create a workspace access object."""
    return workspace_access_factory(test_workspace, "owner")


@pytest.fixture
def character_controller(db_session: AsyncSession, test_workspace: Workspace):
    """Create a character controller."""
    return CharacterController(db_session, test_workspace.id)


class TestCharacterControllerCRUD:
    """Test Character CRUD operations using both legacy and new patterns."""
    
    async def test_create_character_legacy_method(self, db_session: AsyncSession, character_controller: CharacterController, workspace_access):
        """Test character creation using legacy create method."""
        character_data = CharacterCreate(
            name="Test NPC",
            description="A test non-player character",
            character_type=CharacterType.NPC,
            attributes={"level": 5, "class": "guard"}
        )
        
        character = await character_controller.create(db_session, character_data, workspace_access)
        
        assert character.name == "Test NPC"
        assert character.description == "A test non-player character"
        assert character.character_type == CharacterType.NPC
        assert character.attributes == {"level": 5, "class": "guard"}
        assert character.workspace_id == character_controller.workspace_id
        assert character.created_at is not None
        assert character.updated_at is not None
        assert character.deleted_at is None
    
    async def test_create_character_with_workspace_access(
        self, 
        db_session: AsyncSession, 
        character_controller: CharacterController,
        workspace_access: WorkspaceAccess
    ):
        """Test character creation using new EntityController pattern."""
        character_data = CharacterCreate(
            name="Test PC", 
            description="A test player character",
            character_type=CharacterType.PC,
            attributes={"level": 1, "class": "fighter"}
        )
        
        character = await character_controller.create(
            db_session, character_data, workspace_access
        )
        
        assert character.name == "Test PC"
        assert character.character_type == CharacterType.PC
        assert character.workspace_id == workspace_access.workspace_id
    
    async def test_get_character_by_id(
        self, 
        db_session: AsyncSession,
        character_controller: CharacterController,
        workspace_access: WorkspaceAccess
    ):
        """Test retrieving character by ID."""
        # Create a character first
        character_data = CharacterCreate(
            name="Gandalf",
            description="A wise wizard",
            character_type=CharacterType.NPC,
            attributes={"class": "wizard", "level": 20}
        )
        
        created_character = await character_controller.create(
            db_session, character_data, workspace_access
        )
        
        # Retrieve the character
        retrieved_character = await character_controller.get(
            db_session, created_character.id, workspace_access
        )
        
        assert retrieved_character is not None
        assert retrieved_character.id == created_character.id
        assert retrieved_character.name == "Gandalf"
        assert retrieved_character.character_type == CharacterType.NPC
    
    async def test_get_nonexistent_character(
        self,
        db_session: AsyncSession,
        character_controller: CharacterController,
        workspace_access: WorkspaceAccess
    ):
        """Test retrieving nonexistent character returns None."""
        nonexistent_id = uuid4()
        character = await character_controller.get(
            db_session, nonexistent_id, workspace_access
        )
        assert character is None
    
    async def test_get_required_character_not_found(
        self,
        db_session: AsyncSession,
        character_controller: CharacterController,
        workspace_access: WorkspaceAccess
    ):
        """Test get_required raises HTTPException for nonexistent character."""
        nonexistent_id = uuid4()
        
        with pytest.raises(HTTPException) as exc_info:
            await character_controller.get_required(
                db_session, nonexistent_id, workspace_access
            )
        
        assert exc_info.value.status_code == 404
        assert "not found" in exc_info.value.detail.lower()
    
    async def test_update_character(
        self,
        db_session: AsyncSession,
        character_controller: CharacterController,
        workspace_access: WorkspaceAccess
    ):
        """Test updating character."""
        # Create character
        character_data = CharacterCreate(
            name="Original Name",
            description="Original description",
            character_type=CharacterType.NPC,
            attributes={"level": 1}
        )
        
        character = await character_controller.create(
            db_session, character_data, workspace_access
        )
        original_updated_at = character.updated_at
        
        # Update character
        update_data = CharacterUpdate(
            name="Updated Name",
            description="Updated description",
            attributes={"level": 5, "class": "warrior"}
        )
        
        updated_character = await character_controller.update(
            db_session, character.id, update_data, workspace_access
        )
        
        assert updated_character.name == "Updated Name"
        assert updated_character.description == "Updated description"
        assert updated_character.attributes == {"level": 5, "class": "warrior"}
        assert updated_character.character_type == CharacterType.NPC  # Unchanged
        assert updated_character.updated_at > original_updated_at
    
    async def test_soft_delete_character(
        self,
        db_session: AsyncSession,
        character_controller: CharacterController,
        workspace_access: WorkspaceAccess
    ):
        """Test soft deleting character."""
        # Create character
        character_data = CharacterCreate(
            name="To Be Deleted",
            character_type=CharacterType.MONSTER,
            attributes={}
        )
        
        character = await character_controller.create(
            db_session, character_data, workspace_access
        )
        
        # Store ID before delete operation
        character_id = character.id
        
        # Soft delete
        result = await character_controller.delete(
            db_session, character_id, workspace_access, soft_delete=True
        )
        
        assert result is True
        
        # Verify character is soft deleted (not retrievable normally)
        retrieved = await character_controller.get(
            db_session, character_id, workspace_access
        )
        assert retrieved is None
    
    async def test_hard_delete_character(
        self,
        db_session: AsyncSession,
        character_controller: CharacterController,
        workspace_access: WorkspaceAccess
    ):
        """Test hard deleting character."""
        # Create character
        character_data = CharacterCreate(
            name="To Be Hard Deleted",
            character_type=CharacterType.NPC,
            attributes={}
        )
        
        character = await character_controller.create(
            db_session, character_data, workspace_access
        )
        
        # Hard delete
        result = await character_controller.delete(
            db_session, character.id, workspace_access, soft_delete=False
        )
        
        assert result is True
        
        # Verify character is completely gone
        retrieved = await character_controller.get(
            db_session, character.id, workspace_access
        )
        assert retrieved is None


class TestCharacterFiltering:
    """Test character filtering and type-specific functionality."""
    
    async def test_list_characters_with_pagination(
        self,
        db_session: AsyncSession,
        character_controller: CharacterController,
        workspace_access: WorkspaceAccess
    ):
        """Test listing characters with pagination."""
        # Create multiple characters
        characters_data = [
            CharacterCreate(name=f"Character {i}", character_type=CharacterType.NPC, attributes={})
            for i in range(5)
        ]
        
        for char_data in characters_data:
            await character_controller.create(db_session, char_data, workspace_access)
        
        # Test pagination
        filter_obj = CharacterFilter(limit=3, offset=0)
        result = await character_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert len(result["items"]) == 3
        assert result["total"] == 5
        assert result["has_more"] is True
        assert result["limit"] == 3
        assert result["offset"] == 0
    
    async def test_filter_by_character_type(
        self,
        db_session: AsyncSession,
        character_controller: CharacterController,
        workspace_access: WorkspaceAccess
    ):
        """Test filtering characters by type."""
        # Create characters of different types
        npc_data = CharacterCreate(name="NPC 1", character_type=CharacterType.NPC, attributes={})
        pc_data = CharacterCreate(name="PC 1", character_type=CharacterType.PC, attributes={})
        monster_data = CharacterCreate(name="Monster 1", character_type=CharacterType.MONSTER, attributes={})
        
        await character_controller.create(db_session, npc_data, workspace_access)
        await character_controller.create(db_session, pc_data, workspace_access)
        await character_controller.create(db_session, monster_data, workspace_access)
        
        # Filter by NPC type
        filter_obj = CharacterFilter(character_type=CharacterType.NPC)
        result = await character_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert len(result["items"]) == 1
        assert result["items"][0].character_type == CharacterType.NPC
        assert result["items"][0].name == "NPC 1"
    
    async def test_search_characters(
        self,
        db_session: AsyncSession,
        character_controller: CharacterController,
        workspace_access: WorkspaceAccess
    ):
        """Test searching characters by name and description."""
        # Create characters with different names and descriptions
        char1_data = CharacterCreate(
            name="Gandalf the Grey", 
            description="A wise wizard", 
            character_type=CharacterType.NPC,
            attributes={}
        )
        char2_data = CharacterCreate(
            name="Aragorn", 
            description="A skilled ranger", 
            character_type=CharacterType.PC,
            attributes={}
        )
        char3_data = CharacterCreate(
            name="Dragon", 
            description="A powerful wizard-hunter", 
            character_type=CharacterType.MONSTER,
            attributes={}
        )
        
        await character_controller.create(db_session, char1_data, workspace_access)
        await character_controller.create(db_session, char2_data, workspace_access)
        await character_controller.create(db_session, char3_data, workspace_access)
        
        # Search for "wizard" (should match name and description)
        filter_obj = CharacterFilter(search="wizard")
        result = await character_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert len(result["items"]) == 2  # Gandalf and Dragon
        names = [char.name for char in result["items"]]
        assert "Gandalf the Grey" in names
        assert "Dragon" in names
    
    async def test_get_by_type_method(self, db_session: AsyncSession, character_controller: CharacterController, workspace_access):
        """Test legacy get_by_type method."""
        # Create characters of different types
        npc_data = CharacterCreate(name="Guard", character_type=CharacterType.NPC, attributes={})
        pc_data = CharacterCreate(name="Hero", character_type=CharacterType.PC, attributes={})
        
        await character_controller.create(db_session, npc_data, workspace_access)
        await character_controller.create(db_session, pc_data, workspace_access)
        
        # Get NPCs only
        npcs = await character_controller.get_by_type(CharacterType.NPC.value)
        assert len(npcs) == 1
        assert npcs[0].name == "Guard"
        assert npcs[0].character_type == CharacterType.NPC
    
    async def test_character_ordering(
        self,
        db_session: AsyncSession,
        character_controller: CharacterController,
        workspace_access: WorkspaceAccess
    ):
        """Test character ordering options."""
        # Create characters with different names and creation times
        char1_data = CharacterCreate(name="Zebra", character_type=CharacterType.NPC, attributes={})
        char2_data = CharacterCreate(name="Alpha", character_type=CharacterType.NPC, attributes={})
        
        char1 = await character_controller.create(db_session, char1_data, workspace_access)
        char2 = await character_controller.create(db_session, char2_data, workspace_access)
        
        # Test alphabetical ordering
        filter_obj = CharacterFilter(order_by="name", order_dir="asc")
        result = await character_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert len(result["items"]) == 2
        assert result["items"][0].name == "Alpha"
        assert result["items"][1].name == "Zebra"


class TestCharacterValidation:
    """Test character validation rules."""
    
    async def test_duplicate_name_same_type_rejected(self, db_session: AsyncSession, character_controller: CharacterController, workspace_access):
        """Test that duplicate names of same type are rejected."""
        character_data = CharacterCreate(
            name="Duplicate Name",
            character_type=CharacterType.NPC,
            attributes={}
        )
        
        # Create first character
        await character_controller.create(db_session, character_data, workspace_access)
        
        # Attempt to create duplicate - should fail
        with pytest.raises(HTTPException) as exc_info:
            await character_controller.create(db_session, character_data, workspace_access)
        
        assert exc_info.value.status_code == 400
        assert "already exists" in exc_info.value.detail
    
    async def test_same_name_different_type_allowed(self, db_session: AsyncSession, character_controller: CharacterController, workspace_access):
        """Test that same name is allowed for different character types."""
        name = "Same Name"
        
        npc_data = CharacterCreate(name=name, character_type=CharacterType.NPC, attributes={})
        pc_data = CharacterCreate(name=name, character_type=CharacterType.PC, attributes={})
        monster_data = CharacterCreate(name=name, character_type=CharacterType.MONSTER, attributes={})
        
        # All should succeed
        npc = await character_controller.create(db_session, npc_data, workspace_access)
        npc_id = npc.id
        npc_name = npc.name
        
        pc = await character_controller.create(db_session, pc_data, workspace_access)
        pc_id = pc.id
        pc_name = pc.name
        
        monster = await character_controller.create(db_session, monster_data, workspace_access)
        monster_id = monster.id
        monster_name = monster.name
        
        assert npc_name == name
        assert pc_name == name 
        assert monster_name == name
        assert npc_id != pc_id != monster_id
    
    async def test_character_name_validation(self):
        """Test character name validation in model."""
        # Test valid names
        valid_data = CharacterCreate(
            name="Valid Name",
            character_type=CharacterType.NPC,
            attributes={}
        )
        assert valid_data.name == "Valid Name"
        
        # Test name length validation via Pydantic
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            CharacterCreate(
                name="",  # Empty name should fail
                character_type=CharacterType.NPC,
                attributes={}
            )
    
    async def test_character_attributes_flexibility(self, character_controller: CharacterController):
        """Test that character attributes support flexible JSON data."""
        complex_attributes = {
            "stats": {"strength": 18, "dexterity": 14, "constitution": 16},
            "skills": ["Stealth", "Perception", "Athletics"],
            "equipment": {
                "weapon": "Longsword +1",
                "armor": "Chain Mail",
                "misc": ["Health Potion", "Rope"]
            },
            "backstory": "A mysterious figure from the north",
            "level": 5,
            "hit_points": 42
        }
        
        character_data = CharacterCreate(
            name="Complex Character",
            description="A character with complex attributes",
            character_type=CharacterType.PC,
            attributes=complex_attributes
        )
        
        character = await character_controller.create(db_session, character_data, workspace_access)
        
        assert character.attributes == complex_attributes
        assert character.attributes["stats"]["strength"] == 18
        assert "Stealth" in character.attributes["skills"]
        assert character.attributes["equipment"]["weapon"] == "Longsword +1"


class TestCharacterRelationships:
    """Test character relationships with other entities."""
    
    async def test_character_workspace_isolation(
        self,
        db_session: AsyncSession,
        test_user: User
    ):
        """Test that characters are isolated by workspace."""
        # Create two workspaces
        workspace1 = Workspace(name="Workspace 1", owner_id=test_user.id, settings={})
        workspace2 = Workspace(name="Workspace 2", owner_id=test_user.id, settings={})
        
        db_session.add(workspace1)
        db_session.add(workspace2)
        await db_session.commit()
        await db_session.refresh(workspace1)
        await db_session.refresh(workspace2) 
        
        # Create controllers for each workspace
        controller1 = CharacterController(db_session, workspace1.id)
        controller2 = CharacterController(db_session, workspace2.id)
        
        # Create workspace access objects
        access1 = WorkspaceAccess(workspace=workspace1, user=test_user, role="owner")
        access2 = WorkspaceAccess(workspace=workspace2, user=test_user, role="owner")
        
        # Create character in workspace 1
        char_data = CharacterCreate(name="Isolated Character", character_type=CharacterType.NPC, attributes={})
        char1 = await controller1.create(db_session, char_data, access1)
        
        # Try to access from workspace 2 - should not find it
        retrieved = await controller2.get(db_session, char1.id, access2)
        assert retrieved is None
    
    async def test_count_characters(
        self,
        db_session: AsyncSession,
        character_controller: CharacterController,
        workspace_access: WorkspaceAccess
    ):
        """Test counting characters in workspace."""
        # Initially no characters
        count = await character_controller.count(db_session, workspace_access)
        assert count == 0
        
        # Create some characters
        for i in range(3):
            char_data = CharacterCreate(
                name=f"Character {i}", 
                character_type=CharacterType.NPC, 
                attributes={}
            )
            await character_controller.create(db_session, char_data, workspace_access)
        
        # Count should be 3
        count = await character_controller.count(db_session, workspace_access)
        assert count == 3
        
        # Soft delete one character
        char_data = CharacterCreate(name="To Delete", character_type=CharacterType.PC, attributes={})
        char_to_delete = await character_controller.create(db_session, char_data, workspace_access)
        await character_controller.delete(db_session, char_to_delete.id, workspace_access, soft_delete=True)
        
        # Count should still be 3 (excluding deleted)
        count = await character_controller.count(db_session, workspace_access)
        assert count == 3
        
        # Count with deleted included should be 4
        count_with_deleted = await character_controller.count(db_session, workspace_access, include_deleted=True)
        assert count_with_deleted == 4
    
    async def test_character_exists(
        self,
        db_session: AsyncSession,
        character_controller: CharacterController,
        workspace_access: WorkspaceAccess
    ):
        """Test checking if character exists."""
        # Create character
        char_data = CharacterCreate(name="Existing Character", character_type=CharacterType.NPC, attributes={})
        character = await character_controller.create(db_session, char_data, workspace_access)
        
        # Should exist
        exists = await character_controller.exists(db_session, character.id, workspace_access)
        assert exists is True
        
        # Non-existent ID should not exist
        fake_id = uuid4()
        exists = await character_controller.exists(db_session, fake_id, workspace_access)
        assert exists is False
    
    async def test_restore_soft_deleted_character(
        self,
        db_session: AsyncSession,
        character_controller: CharacterController,
        workspace_access: WorkspaceAccess
    ):
        """Test restoring a soft-deleted character."""
        # Create and soft delete character
        char_data = CharacterCreate(name="To Restore", character_type=CharacterType.PC, attributes={})
        character = await character_controller.create(db_session, char_data, workspace_access)
        
        await character_controller.delete(db_session, character.id, workspace_access, soft_delete=True)
        
        # Verify it's deleted
        retrieved = await character_controller.get(db_session, character.id, workspace_access)
        assert retrieved is None
        
        # Restore it
        restored = await character_controller.restore(db_session, character.id, workspace_access)
        assert restored.name == "To Restore"
        assert restored.deleted_at is None
        
        # Should be retrievable again
        retrieved_after_restore = await character_controller.get(db_session, character.id, workspace_access)
        assert retrieved_after_restore is not None
        assert retrieved_after_restore.name == "To Restore"


class TestCharacterTypeSpecificFeatures:
    """Test character type-specific features and validation."""
    
    async def test_all_character_types_supported(self, character_controller: CharacterController):
        """Test that all character types can be created."""
        for char_type in CharacterType:
            char_data = CharacterCreate(
                name=f"Test {char_type.value}",
                character_type=char_type,
                attributes={"type_test": True}
            )
            
            character = await character_controller.create(db_session, char_data, workspace_access)
            assert character.character_type == char_type
            assert character.attributes["type_test"] is True
    
    async def test_character_type_enum_values(self):
        """Test that character type enum has expected values."""
        assert CharacterType.NPC.value == "npc"
        assert CharacterType.PC.value == "pc"
        assert CharacterType.MONSTER.value == "monster"
        
        # Test all types are strings
        for char_type in CharacterType:
            assert isinstance(char_type.value, str)
            assert len(char_type.value) > 0
    
    async def test_invalid_character_type_handling(self, character_controller: CharacterController):
        """Test handling of invalid character type in get_by_type."""
        with pytest.raises(HTTPException) as exc_info:
            await character_controller.get_by_type("invalid_type")
        
        assert exc_info.value.status_code == 400
        assert "Invalid character type" in exc_info.value.detail
    
    async def test_character_attributes_by_type(self, character_controller: CharacterController):
        """Test that different character types can have type-appropriate attributes."""
        # NPC attributes
        npc_data = CharacterCreate(
            name="Town Guard",
            character_type=CharacterType.NPC,
            attributes={
                "role": "guard",
                "location": "city_gates",
                "attitude": "friendly",
                "knows_info": ["town_rumor_1", "guard_schedule"]
            }
        )
        
        # PC attributes 
        pc_data = CharacterCreate(
            name="Player Hero",
            character_type=CharacterType.PC,
            attributes={
                "player_name": "John Doe",
                "class": "fighter",
                "level": 3,
                "experience": 950,
                "equipment": ["sword", "shield", "potion"]
            }
        )
        
        # Monster attributes
        monster_data = CharacterCreate(
            name="Red Dragon",
            character_type=CharacterType.MONSTER,
            attributes={
                "challenge_rating": 17,
                "hit_points": 256,
                "armor_class": 19,
                "abilities": ["fire_breath", "frightful_presence"],
                "treasure": "hoard_type_h"
            }
        )
        
        npc = await character_controller.create(db_session, npc_data, workspace_access)
        pc = await character_controller.create(db_session, pc_data, workspace_access)
        monster = await character_controller.create(db_session, monster_data, workspace_access)
        
        assert npc.attributes["role"] == "guard"
        assert pc.attributes["player_name"] == "John Doe"
        assert monster.attributes["challenge_rating"] == 17