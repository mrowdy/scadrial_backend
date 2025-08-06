import pytest
from uuid import uuid4, UUID
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException

from app.api.controllers.entity import EntityController
from app.api.schemas_dir.campaign import (
    CharacterCreate, CharacterUpdate, CharacterFilter
)
from app.models.campaign import Character, CharacterType
from app.models.user import User
from app.models.workspace import Workspace, WorkspaceRole
from app.core.dependencies import WorkspaceAccess


class TestEntityControllerSimple:
    """Simple tests for the EntityController class."""

    async def test_create_character_basic(self, db_session: AsyncSession):
        """Test creating a character entity with basic setup."""
        # Create user directly
        user = User(
            email="test@example.com",
            password_hash="$2b$12$test.hash.here",
            is_verified=True,
            is_active=True
        )
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        # Create workspace directly
        workspace = Workspace(
            name="Test Workspace",
            description="A test workspace",
            owner_id=user.id,
            settings={"theme": "dark"}
        )
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        
        # Store workspace ID to avoid lazy loading
        workspace_id = workspace.id
        
        # Create workspace access
        workspace_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        
        # Create controller and test entity creation
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        character_data = CharacterCreate(
            name="Test Character",
            description="A test character",
            character_type=CharacterType.PC,
            attributes={"strength": 16, "level": 1}
        )
        
        character = await controller.create(db_session, character_data, workspace_access)
        
        # Verify character was created correctly
        assert character.id is not None
        assert character.name == "Test Character"
        assert character.description == "A test character"
        assert character.character_type == CharacterType.PC
        assert character.attributes == {"strength": 16, "level": 1}
        assert character.workspace_id == workspace_id
        assert character.created_at is not None
        assert character.updated_at is not None
        assert character.deleted_at is None

    async def test_get_character_basic(self, db_session: AsyncSession):
        """Test getting a character by ID."""
        # Setup user and workspace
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
            name="Test Workspace",
            owner_id=user.id,
            settings={}
        )
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        
        # Pre-load workspace ID to avoid lazy loading issues
        workspace_id = workspace.id
        workspace_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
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

    async def test_workspace_isolation(self, db_session: AsyncSession):
        """Test that entities are isolated between workspaces."""
        # Create two users and workspaces
        user1 = User(email="user1@example.com", password_hash="hash1", is_verified=True, is_active=True)
        user2 = User(email="user2@example.com", password_hash="hash2", is_verified=True, is_active=True)
        db_session.add(user1)
        db_session.add(user2)
        await db_session.commit()
        await db_session.refresh(user1)
        await db_session.refresh(user2)
        
        # Store user IDs to avoid lazy loading issues
        user1_id = user1.id
        user2_id = user2.id
        
        workspace1 = Workspace(name="Workspace 1", owner_id=user1_id, settings={})
        workspace2 = Workspace(name="Workspace 2", owner_id=user2_id, settings={})
        db_session.add(workspace1)
        db_session.add(workspace2)
        await db_session.commit()
        await db_session.refresh(workspace1)
        await db_session.refresh(workspace2)
        
        # Create workspace access objects
        access1 = WorkspaceAccess(workspace1, WorkspaceRole.OWNER)
        access2 = WorkspaceAccess(workspace2, WorkspaceRole.OWNER)
        
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Create characters in each workspace
        char1_data = CharacterCreate(name="Character 1", character_type=CharacterType.PC)
        char2_data = CharacterCreate(name="Character 2", character_type=CharacterType.NPC)
        
        char1 = await controller.create(db_session, char1_data, access1)
        # Store ID immediately after creation while in async context
        char1_id = char1.id
        
        char2 = await controller.create(db_session, char2_data, access2)  
        # Store ID immediately after creation while in async context
        char2_id = char2.id
        
        # Verify each workspace only sees its own characters
        char1_from_workspace1 = await controller.get(db_session, char1_id, access1)
        char1_from_workspace2 = await controller.get(db_session, char1_id, access2)
        
        assert char1_from_workspace1 is not None
        assert char1_from_workspace2 is None  # Should not be accessible from different workspace
        
        char2_from_workspace1 = await controller.get(db_session, char2_id, access1)
        char2_from_workspace2 = await controller.get(db_session, char2_id, access2)
        
        assert char2_from_workspace1 is None  # Should not be accessible from different workspace
        assert char2_from_workspace2 is not None

    async def test_update_character_basic(self, db_session: AsyncSession):
        """Test updating a character."""
        # Setup
        user = User(email="test@example.com", password_hash="hash", is_verified=True, is_active=True)
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        workspace = Workspace(name="Test Workspace", owner_id=user.id, settings={})
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        
        workspace_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Create a character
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

    async def test_soft_delete_character(self, db_session: AsyncSession):
        """Test soft deleting a character."""
        # Setup
        user = User(email="test@example.com", password_hash="hash", is_verified=True, is_active=True)
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        workspace = Workspace(name="Test Workspace", owner_id=user.id, settings={})
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        
        workspace_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Create a character
        character_data = CharacterCreate(name="To Be Deleted", character_type=CharacterType.NPC)
        created_character = await controller.create(db_session, character_data, workspace_access)
        
        # Store ID to avoid lazy loading issues
        character_id = created_character.id
        
        # Delete it (soft delete by default)
        result = await controller.delete(db_session, character_id, workspace_access, soft_delete=True)
        assert result is True
        
        # Verify it's soft deleted (not accessible via normal get)
        retrieved_character = await controller.get(db_session, character_id, workspace_access)
        assert retrieved_character is None

    async def test_list_characters_basic(self, db_session: AsyncSession):
        """Test listing characters with pagination."""
        # Setup
        user = User(email="test@example.com", password_hash="hash", is_verified=True, is_active=True)
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        workspace = Workspace(name="Test Workspace", owner_id=user.id, settings={})
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        
        workspace_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Create multiple characters
        for i in range(3):
            character_data = CharacterCreate(
                name=f"Character {i}",
                character_type=CharacterType.PC if i % 2 == 0 else CharacterType.NPC
            )
            await controller.create(db_session, character_data, workspace_access)
        
        # Test basic listing
        filters = CharacterFilter(limit=10, offset=0)
        result = await controller.list(db_session, workspace_access, filters)
        
        assert result["total"] == 3
        assert len(result["items"]) == 3
        assert result["limit"] == 10
        assert result["offset"] == 0
        assert result["has_more"] is False

    async def test_get_required_not_found(self, db_session: AsyncSession):
        """Test get_required raises 404 when entity not found."""
        # Setup
        user = User(email="test@example.com", password_hash="hash", is_verified=True, is_active=True)
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        workspace = Workspace(name="Test Workspace", owner_id=user.id, settings={})
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        
        workspace_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        non_existent_id = uuid4()
        
        with pytest.raises(HTTPException) as exc_info:
            await controller.get_required(db_session, non_existent_id, workspace_access)
        
        assert exc_info.value.status_code == 404
        assert "Character not found" in exc_info.value.detail