import pytest
from uuid import uuid4, UUID
from datetime import datetime, timezone
from typing import Optional, Dict, Any

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import SQLModel, select

from app.api.controllers.entity import EntityController
from app.api.schemas_dir.campaign import (
    CharacterCreate, CharacterUpdate, CharacterResponse, CharacterFilter,
    LocationCreate, LocationUpdate, LocationResponse, LocationFilter,
    SessionCreate, SessionUpdate, SessionResponse, SessionFilter,
    JournalEntryCreate, JournalEntryUpdate, JournalEntryResponse, JournalEntryFilter,
    ItemCreate, ItemUpdate, ItemResponse, ItemFilter,
    InformationCreate, InformationUpdate, InformationResponse, InformationFilter
)
from app.models.campaign import (
    Character, Location, Session, JournalEntry, Item, Information,
    CharacterType, LocationType, SessionStatus, JournalEntryType, 
    ItemType, ItemRarity, InformationType, SourceType
)
from app.models.user import User, UserProfile
from app.models.workspace import Workspace, WorkspaceMember, WorkspaceRole
from app.core.dependencies import WorkspaceAccess


@pytest.fixture
async def user(db_session: AsyncSession) -> User:
    """Create a test user."""
    user_data = {
        "email": "test@example.com",
        "password_hash": "$2b$12$test.hash.here",
        "is_verified": True,
        "is_active": True,
    }
    user = User(**user_data)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
async def other_user(db_session: AsyncSession) -> User:
    """Create another test user."""
    user_data = {
        "email": "other@example.com",
        "password_hash": "$2b$12$test.hash.here",
        "is_verified": True,
        "is_active": True,
    }
    user = User(**user_data)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
async def workspace(db_session: AsyncSession, user: User) -> Workspace:
    """Create a test workspace."""
    workspace_data = {
        "name": "Test Workspace",
        "description": "A test workspace for RPG campaigns",
        "owner_id": user.id,
        "settings": {"theme": "dark", "timezone": "UTC"},
    }
    workspace = Workspace(**workspace_data)
    db_session.add(workspace)
    await db_session.commit()
    await db_session.refresh(workspace)
    return workspace


@pytest.fixture
async def other_workspace(db_session: AsyncSession, other_user: User) -> Workspace:
    """Create another test workspace."""
    workspace_data = {
        "name": "Other Workspace",
        "description": "Another test workspace",
        "owner_id": other_user.id,
        "settings": {"theme": "light", "timezone": "UTC"},
    }
    workspace = Workspace(**workspace_data)
    db_session.add(workspace)
    await db_session.commit()
    await db_session.refresh(workspace)
    return workspace


@pytest.fixture
async def workspace_access(workspace: Workspace) -> WorkspaceAccess:
    """Create workspace access with owner role."""
    # Store workspace ID to avoid lazy loading issues
    workspace_id = workspace.id
    return WorkspaceAccess(workspace, WorkspaceRole.OWNER)


@pytest.fixture
async def workspace_member_access(workspace: Workspace) -> WorkspaceAccess:
    """Create workspace access with member role."""
    return WorkspaceAccess(workspace, WorkspaceRole.PLAYER)


class TestEntityController:
    """Test the base EntityController class."""

    async def test_create_character(self, db_session: AsyncSession, workspace: Workspace, workspace_access: WorkspaceAccess):
        """Test creating a character entity."""
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        character_data = CharacterCreate(
            name="Test Character",
            description="A test character",
            character_type=CharacterType.PC,
            attributes={"strength": 16, "level": 1}
        )
        
        character = await controller.create(db_session, character_data, workspace_access)
        
        assert character.id is not None
        assert character.name == "Test Character"
        assert character.description == "A test character"
        assert character.character_type == CharacterType.PC
        assert character.attributes == {"strength": 16, "level": 1}
        assert character.workspace_id == workspace.id
        assert character.created_at is not None
        assert character.updated_at is not None
        assert character.deleted_at is None

    async def test_get_character(self, db_session: AsyncSession, workspace: Workspace, workspace_access: WorkspaceAccess):
        """Test getting a character by ID."""
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Create a character first
        character_data = CharacterCreate(
            name="Test Character",
            character_type=CharacterType.NPC
        )
        created_character = await controller.create(db_session, character_data, workspace_access)
        
        # Retrieve it
        retrieved_character = await controller.get(db_session, created_character.id, workspace_access)
        
        assert retrieved_character is not None
        assert retrieved_character.id == created_character.id
        assert retrieved_character.name == "Test Character"
        assert retrieved_character.character_type == CharacterType.NPC
        assert retrieved_character.workspace_id == workspace.id

    async def test_get_character_from_different_workspace(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test that users cannot access entities from different workspaces."""
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Create a character in one workspace
        character_data = CharacterCreate(
            name="Test Character",
            character_type=CharacterType.NPC
        )
        created_character = await controller.create(db_session, character_data, workspace_access)
        
        # Try to retrieve it with a different workspace
        other_workspace = Workspace(
            id=uuid4(),
            name="Other Workspace",
            owner_id=uuid4(),
            settings={}
        )
        other_access = WorkspaceAccess(other_workspace, WorkspaceRole.OWNER)
        
        retrieved_character = await controller.get(db_session, created_character.id, other_access)
        assert retrieved_character is None

    async def test_get_required_not_found(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test get_required raises 404 when entity not found."""
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        non_existent_id = uuid4()
        
        with pytest.raises(HTTPException) as exc_info:
            await controller.get_required(db_session, non_existent_id, workspace_access)
        
        assert exc_info.value.status_code == 404
        assert "Character not found" in exc_info.value.detail

    async def test_update_character(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test updating a character."""
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Create a character first
        character_data = CharacterCreate(
            name="Original Name",
            character_type=CharacterType.PC,
            attributes={"level": 1}
        )
        created_character = await controller.create(db_session, character_data, workspace_access)
        original_updated_at = created_character.updated_at
        
        # Update it
        update_data = CharacterUpdate(
            name="Updated Name",
            attributes={"level": 2, "experience": 1000}
        )
        updated_character = await controller.update(db_session, created_character.id, update_data, workspace_access)
        
        assert updated_character.id == created_character.id
        assert updated_character.name == "Updated Name"
        assert updated_character.character_type == CharacterType.PC  # Unchanged
        assert updated_character.attributes == {"level": 2, "experience": 1000}
        assert updated_character.updated_at > original_updated_at

    async def test_soft_delete_character(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test soft deleting a character."""
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Create a character first
        character_data = CharacterCreate(
            name="To Be Deleted",
            character_type=CharacterType.NPC
        )
        created_character = await controller.create(db_session, character_data, workspace_access)
        
        # Delete it (soft delete by default)
        result = await controller.delete(db_session, created_character.id, workspace_access, soft_delete=True)
        assert result is True
        
        # Verify it's soft deleted
        retrieved_character = await controller.get(db_session, created_character.id, workspace_access)
        assert retrieved_character is None
        
        # Verify it still exists in database but with deleted_at set
        query = select(Character).where(Character.id == created_character.id)
        result = await db_session.execute(query)
        db_character = result.scalar_one()
        assert db_character.deleted_at is not None

    async def test_hard_delete_character(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test hard deleting a character."""
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Create a character first
        character_data = CharacterCreate(
            name="To Be Hard Deleted",
            character_type=CharacterType.NPC
        )
        created_character = await controller.create(db_session, character_data, workspace_access)
        character_id = created_character.id
        
        # Delete it (hard delete)
        result = await controller.delete(db_session, character_id, workspace_access, soft_delete=False)
        assert result is True
        
        # Verify it's completely gone
        query = select(Character).where(Character.id == character_id)
        result = await db_session.execute(query)
        db_character = result.scalar_one_or_none()
        assert db_character is None

    async def test_restore_character(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test restoring a soft-deleted character."""
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Create and soft delete a character
        character_data = CharacterCreate(
            name="To Be Restored",
            character_type=CharacterType.NPC
        )
        created_character = await controller.create(db_session, character_data, workspace_access)
        await controller.delete(db_session, created_character.id, workspace_access, soft_delete=True)
        
        # Restore it
        restored_character = await controller.restore(db_session, created_character.id, workspace_access)
        
        assert restored_character.id == created_character.id
        assert restored_character.name == "To Be Restored"
        assert restored_character.deleted_at is None
        
        # Verify it's accessible again
        retrieved_character = await controller.get(db_session, created_character.id, workspace_access)
        assert retrieved_character is not None

    async def test_list_characters_with_pagination(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test listing characters with pagination and filtering."""
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Create multiple characters
        for i in range(5):
            character_data = CharacterCreate(
                name=f"Character {i}",
                character_type=CharacterType.PC if i % 2 == 0 else CharacterType.NPC,
                description=f"Description for character {i}"
            )
            await controller.create(db_session, character_data, workspace_access)
        
        # Test basic listing
        filters = CharacterFilter(limit=3, offset=0)
        result = await controller.list(db_session, workspace_access, filters)
        
        assert result["total"] == 5
        assert len(result["items"]) == 3
        assert result["limit"] == 3
        assert result["offset"] == 0
        assert result["has_more"] is True
        
        # Test pagination
        filters = CharacterFilter(limit=3, offset=3)
        result = await controller.list(db_session, workspace_access, filters)
        
        assert result["total"] == 5
        assert len(result["items"]) == 2
        assert result["has_more"] is False

    async def test_list_characters_with_search(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test listing characters with search functionality."""
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Create characters with specific names
        characters_data = [
            ("Aragorn the Ranger", "A human ranger"),
            ("Legolas Greenleaf", "An elven archer"),
            ("Gimli son of Gloin", "A dwarven warrior"),
            ("Gandalf the Grey", "A wise wizard")
        ]
        
        for name, description in characters_data:
            character_data = CharacterCreate(
                name=name,
                character_type=CharacterType.PC,
                description=description
            )
            await controller.create(db_session, character_data, workspace_access)
        
        # Search by name
        filters = CharacterFilter(search="Legolas", limit=10, offset=0)
        result = await controller.list(db_session, workspace_access, filters)
        
        assert result["total"] == 1
        assert len(result["items"]) == 1
        assert result["items"][0].name == "Legolas Greenleaf"
        
        # Search by description
        filters = CharacterFilter(search="archer", limit=10, offset=0)
        result = await controller.list(db_session, workspace_access, filters)
        
        assert result["total"] == 1
        assert result["items"][0].name == "Legolas Greenleaf"

    async def test_count_entities(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test counting entities in workspace."""
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Initially should be 0
        count = await controller.count(db_session, workspace_access)
        assert count == 0
        
        # Create some characters
        for i in range(3):
            character_data = CharacterCreate(
                name=f"Character {i}",
                character_type=CharacterType.PC
            )
            await controller.create(db_session, character_data, workspace_access)
        
        # Count should be 3
        count = await controller.count(db_session, workspace_access)
        assert count == 3
        
        # Soft delete one
        characters = await controller.list(db_session, workspace_access, CharacterFilter())
        first_character_id = characters["items"][0].id
        await controller.delete(db_session, first_character_id, workspace_access, soft_delete=True)
        
        # Count should be 2 (excluding deleted)
        count = await controller.count(db_session, workspace_access)
        assert count == 2
        
        # Count including deleted should be 3
        count_with_deleted = await controller.count(db_session, workspace_access, include_deleted=True)
        assert count_with_deleted == 3

    async def test_exists_check(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test entity existence check."""
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Non-existent entity
        non_existent_id = uuid4()
        exists = await controller.exists(db_session, non_existent_id, workspace_access)
        assert exists is False
        
        # Create an entity
        character_data = CharacterCreate(
            name="Test Character",
            character_type=CharacterType.PC
        )
        created_character = await controller.create(db_session, character_data, workspace_access)
        
        # Should exist
        exists = await controller.exists(db_session, created_character.id, workspace_access)
        assert exists is True
        
        # Soft delete it
        await controller.delete(db_session, created_character.id, workspace_access, soft_delete=True)
        
        # Should not exist (soft deleted)
        exists = await controller.exists(db_session, created_character.id, workspace_access)
        assert exists is False


class TestMultipleEntityTypes:
    """Test the controller works with different entity types."""

    async def test_location_controller(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test controller with Location model."""
        controller = EntityController[Location, LocationCreate, LocationUpdate, LocationFilter](Location)
        
        location_data = LocationCreate(
            name="Test City",
            description="A bustling metropolis",
            location_type=LocationType.CITY,
            attributes={"population": 100000, "government": "democracy"}
        )
        
        location = await controller.create(db_session, location_data, workspace_access)
        
        assert location.name == "Test City"
        assert location.location_type == LocationType.CITY
        assert location.attributes == {"population": 100000, "government": "democracy"}
        assert location.workspace_id == workspace_access.workspace.id

    async def test_session_controller(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test controller with Session model."""
        controller = EntityController[Session, SessionCreate, SessionUpdate, SessionFilter](Session)
        
        session_data = SessionCreate(
            title="The Adventure Begins",
            description="Our heroes meet in a tavern",
            status=SessionStatus.PLANNED,
            agenda="Introductions and first quest hook"
        )
        
        session = await controller.create(db_session, session_data, workspace_access)
        
        assert session.title == "The Adventure Begins"
        assert session.status == SessionStatus.PLANNED
        assert session.agenda == "Introductions and first quest hook"
        assert session.workspace_id == workspace_access.workspace.id

    async def test_journal_entry_controller(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test controller with JournalEntry model."""
        controller = EntityController[JournalEntry, JournalEntryCreate, JournalEntryUpdate, JournalEntryFilter](JournalEntry)
        
        journal_data = JournalEntryCreate(
            title="The Party Forms",
            content="The adventurers met at the Prancing Pony and decided to work together.",
            entry_type=JournalEntryType.CAMPAIGN_NOTE,
            is_major_event=True
        )
        
        journal = await controller.create(db_session, journal_data, workspace_access)
        
        assert journal.title == "The Party Forms"
        assert journal.entry_type == JournalEntryType.CAMPAIGN_NOTE
        assert journal.is_major_event is True
        assert journal.workspace_id == workspace_access.workspace.id

    async def test_item_controller(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test controller with Item model."""
        controller = EntityController[Item, ItemCreate, ItemUpdate, ItemFilter](Item)
        
        item_data = ItemCreate(
            name="Vorpal Sword",
            description="A magical blade that goes snicker-snack",
            item_type=ItemType.WEAPON,
            rarity=ItemRarity.LEGENDARY,
            properties={"damage": "1d8+5", "special": "vorpal"},
            value_gp=50000,
            weight_lbs=3.0
        )
        
        item = await controller.create(db_session, item_data, workspace_access)
        
        assert item.name == "Vorpal Sword"
        assert item.item_type == ItemType.WEAPON
        assert item.rarity == ItemRarity.LEGENDARY
        assert item.value_gp == 50000
        assert item.workspace_id == workspace_access.workspace.id

    async def test_information_controller(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test controller with Information model."""
        controller = EntityController[Information, InformationCreate, InformationUpdate, InformationFilter](Information)
        
        info_data = InformationCreate(
            title="The Dark Lord's Plan",
            content="Sources suggest the Dark Lord is gathering armies in the east.",
            info_type=InformationType.SECRET,
            source_type=SourceType.NPC,
            is_player_visible=False,
            importance_level=5,
            discovery_method="Overhear conversation in tavern"
        )
        
        info = await controller.create(db_session, info_data, workspace_access)
        
        assert info.title == "The Dark Lord's Plan"
        assert info.info_type == InformationType.SECRET
        assert info.source_type == SourceType.NPC
        assert info.is_player_visible is False
        assert info.importance_level == 5
        assert info.workspace_id == workspace_access.workspace.id


class TestWorkspaceAccessControl:
    """Test workspace access control and multi-tenancy."""

    async def test_workspace_isolation(self, db_session: AsyncSession, workspace_access: WorkspaceAccess, 
                                      other_workspace: Workspace):
        """Test that entities are isolated between workspaces."""
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Create character in first workspace
        character_data = CharacterCreate(
            name="Workspace 1 Character",
            character_type=CharacterType.PC
        )
        char1 = await controller.create(db_session, character_data, workspace_access)
        
        # Create character in second workspace
        other_access = WorkspaceAccess(other_workspace, WorkspaceRole.OWNER)
        character_data2 = CharacterCreate(
            name="Workspace 2 Character", 
            character_type=CharacterType.NPC
        )
        char2 = await controller.create(db_session, character_data2, other_access)
        
        # Verify each workspace only sees its own characters
        filters = CharacterFilter()
        
        workspace1_chars = await controller.list(db_session, workspace_access, filters)
        assert workspace1_chars["total"] == 1
        assert workspace1_chars["items"][0].name == "Workspace 1 Character"
        
        workspace2_chars = await controller.list(db_session, other_access, filters)
        assert workspace2_chars["total"] == 1
        assert workspace2_chars["items"][0].name == "Workspace 2 Character"
        
        # Verify cross-workspace access is denied
        char1_from_workspace2 = await controller.get(db_session, char1.id, other_access)
        assert char1_from_workspace2 is None
        
        char2_from_workspace1 = await controller.get(db_session, char2.id, workspace_access)
        assert char2_from_workspace1 is None

    async def test_permission_levels(self, db_session: AsyncSession, workspace: Workspace):
        """Test different permission levels work correctly."""
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Owner access
        owner_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        assert owner_access.can_read() is True
        assert owner_access.can_write() is True
        assert owner_access.can_manage() is True
        
        # GM access
        gm_access = WorkspaceAccess(workspace, WorkspaceRole.GM)
        assert gm_access.can_read() is True
        assert gm_access.can_write() is True
        assert gm_access.can_manage() is False
        
        # Player access
        player_access = WorkspaceAccess(workspace, WorkspaceRole.PLAYER)
        assert player_access.can_read() is True
        assert player_access.can_write() is False
        assert player_access.can_manage() is False
        
        # Create character with owner permissions
        character_data = CharacterCreate(
            name="Test Character",
            character_type=CharacterType.PC
        )
        character = await controller.create(db_session, character_data, owner_access)
        
        # All roles can read
        owner_char = await controller.get(db_session, character.id, owner_access)
        gm_char = await controller.get(db_session, character.id, gm_access) 
        player_char = await controller.get(db_session, character.id, player_access)
        
        assert owner_char is not None
        assert gm_char is not None
        assert player_char is not None
        
        # Test write permissions would be handled at the router level
        # The controller itself doesn't enforce write permissions