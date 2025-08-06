import pytest
from uuid import uuid4
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException

from app.models.user import User
from app.models.workspace import Workspace
from app.models.campaign import Character, CharacterType
from app.api.controllers.campaign import CharacterController
from app.api.schemas_dir.campaign import CharacterCreate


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
def character_controller(db_session: AsyncSession, test_workspace: Workspace):
    """Create a character controller."""
    return CharacterController(db_session, test_workspace.id)


class TestCharacterValidation:
    """Test character validation and filtering."""
    
    async def test_character_type_validation_success(self, character_controller: CharacterController):
        """Test successful character creation with valid type."""
        character_data = CharacterCreate(
            name="Test NPC",
            description="A test non-player character",
            character_type=CharacterType.NPC,
            attributes={"level": 5}
        )
        
        # This should not raise an exception
        await character_controller.validate_character_data(character_data)
    
    async def test_duplicate_character_name_validation(self, character_controller: CharacterController):
        """Test that duplicate character names are rejected."""
        # Create first character
        character_data = CharacterCreate(
            name="Gandalf",
            description="A wise wizard",
            character_type=CharacterType.NPC,
            attributes={"class": "wizard"}
        )
        
        character = await character_controller.create(character_data)
        assert character.name == "Gandalf"
        
        # Try to create duplicate - should fail
        duplicate_data = CharacterCreate(
            name="Gandalf",
            description="Another wizard with the same name",
            character_type=CharacterType.NPC,
            attributes={"class": "sorcerer"}
        )
        
        with pytest.raises(HTTPException) as exc_info:
            await character_controller.create(duplicate_data)
        
        assert exc_info.value.status_code == 400
        assert "already exists" in exc_info.value.detail
    
    async def test_different_character_types_same_name_allowed(self, character_controller: CharacterController):
        """Test that same name is allowed for different character types."""
        # Create NPC
        npc_data = CharacterCreate(
            name="Aragorn",
            description="A ranger",
            character_type=CharacterType.NPC,
            attributes={"class": "ranger"}
        )
        
        npc = await character_controller.create(npc_data)
        assert npc.name == "Aragorn"
        npc_id = npc.id  # Cache the ID before next async operation
        
        # Create PC with same name - should succeed
        pc_data = CharacterCreate(
            name="Aragorn", 
            description="A player character",
            character_type=CharacterType.PC,
            attributes={"class": "ranger"}
        )
        
        pc = await character_controller.create(pc_data)
        assert pc.name == "Aragorn"
        pc_id = pc.id  # Cache the ID
        assert pc_id != npc_id
    
    async def test_get_by_type_valid_type(self, character_controller: CharacterController):
        """Test getting characters by valid type."""
        # Create some test characters
        npc_data = CharacterCreate(
            name="Villager",
            character_type=CharacterType.NPC,
            attributes={}
        )
        pc_data = CharacterCreate(
            name="Hero",
            character_type=CharacterType.PC,
            attributes={}
        )
        
        await character_controller.create(npc_data)
        await character_controller.create(pc_data)
        
        # Get NPCs only
        npcs = await character_controller.get_by_type(CharacterType.NPC.value)
        assert len(npcs) == 1
        assert npcs[0].name == "Villager"
        assert npcs[0].character_type == CharacterType.NPC
    
    async def test_get_by_type_invalid_type(self, character_controller: CharacterController):
        """Test getting characters by invalid type raises exception."""
        with pytest.raises(HTTPException) as exc_info:
            await character_controller.get_by_type("INVALID_TYPE")
        
        assert exc_info.value.status_code == 400
        assert "Invalid character type" in exc_info.value.detail


class TestCharacterTypeEndpoint:
    """Test character type API endpoint functionality."""
    
    def test_character_types_available(self):
        """Test that all character types are available."""
        from app.models.campaign import CharacterType
        
        available_types = [char_type.value for char_type in CharacterType]
        
        # Verify expected types exist (values are lowercase)
        expected_types = ["pc", "npc", "monster"]
        for expected_type in expected_types:
            assert expected_type in available_types
    
    def test_character_type_values_are_strings(self):
        """Test that character type values are strings."""
        from app.models.campaign import CharacterType
        
        for char_type in CharacterType:
            assert isinstance(char_type.value, str)
            assert len(char_type.value) > 0