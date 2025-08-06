import pytest
from uuid import uuid4, UUID
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.models.user import User
from app.models.workspace import Workspace, WorkspaceMember, WorkspaceRole
from app.models.campaign import Character, CharacterType
from app.core.dependencies import get_workspace_access
from app.core.security import security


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
async def workspace(db_session: AsyncSession, user: User) -> Workspace:
    """Create a test workspace."""
    workspace_data = {
        "name": "Test Workspace",
        "description": "A test workspace for API testing",
        "owner_id": user.id,
        "settings": {"theme": "dark", "timezone": "UTC"},
    }
    workspace = Workspace(**workspace_data)
    db_session.add(workspace)
    await db_session.commit()
    await db_session.refresh(workspace)
    return workspace


@pytest.fixture
def auth_token(user: User) -> str:
    """Create an authentication token for the user."""
    return security.create_access_token(data={"sub": str(user.id)})


class TestWorkspaceDependencyIntegration:
    """Test workspace dependency integration with actual FastAPI routes."""

    async def test_workspace_access_dependency(self, db_session: AsyncSession, user: User, workspace: Workspace):
        """Test that workspace access dependency works correctly."""
        # Test with valid workspace access
        access = await get_workspace_access(workspace.id, user, db_session)
        
        assert access.workspace.id == workspace.id
        assert access.role == WorkspaceRole.OWNER
        assert access.can_read() is True
        assert access.can_write() is True
        assert access.can_manage() is True

    async def test_workspace_access_denied(self, db_session: AsyncSession, user: User):
        """Test that workspace access is denied for non-existent workspace."""
        non_existent_workspace_id = uuid4()
        
        with pytest.raises(HTTPException) as exc_info:
            await get_workspace_access(non_existent_workspace_id, user, db_session)
        
        assert exc_info.value.status_code == 403
        assert "Access denied to this workspace" in exc_info.value.detail

    async def test_workspace_member_access(self, db_session: AsyncSession, user: User):
        """Test workspace access for members vs owners."""
        # Create another user who will own the workspace
        owner_data = {
            "email": "owner@example.com",
            "password_hash": "$2b$12$test.hash.here", 
            "is_verified": True,
            "is_active": True,
        }
        owner = User(**owner_data)
        db_session.add(owner)
        await db_session.commit()
        await db_session.refresh(owner)
        
        # Create workspace owned by the other user
        workspace_data = {
            "name": "Member Workspace",
            "description": "Workspace for testing member access",
            "owner_id": owner.id,
            "settings": {},
        }
        workspace = Workspace(**workspace_data)
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        
        # Add our test user as a GM member
        member_data = {
            "workspace_id": workspace.id,
            "user_id": user.id,
            "role": WorkspaceRole.GM,
            "is_active": True
        }
        member = WorkspaceMember(**member_data)
        db_session.add(member)
        await db_session.commit()
        
        # Test access as member
        access = await get_workspace_access(workspace.id, user, db_session)
        assert access.workspace.id == workspace.id
        assert access.role == WorkspaceRole.GM
        assert access.can_read() is True
        assert access.can_write() is True
        assert access.can_manage() is False


class TestEntityWorkspaceIsolation:
    """Test that entities are properly isolated by workspace."""

    async def test_entity_isolation_across_workspaces(self, db_session: AsyncSession):
        """Test that entities in different workspaces are isolated."""
        # Create two users
        user1_data = {
            "email": "user1@example.com",
            "password_hash": "$2b$12$test.hash.here",
            "is_verified": True,
            "is_active": True,
        }
        user1 = User(**user1_data)
        db_session.add(user1)
        
        user2_data = {
            "email": "user2@example.com", 
            "password_hash": "$2b$12$test.hash.here",
            "is_verified": True,
            "is_active": True,
        }
        user2 = User(**user2_data)
        db_session.add(user2)
        
        await db_session.commit()
        await db_session.refresh(user1)
        await db_session.refresh(user2)
        
        # Create two workspaces
        workspace1_data = {
            "name": "Workspace 1",
            "owner_id": user1.id,
            "settings": {}
        }
        workspace1 = Workspace(**workspace1_data)
        db_session.add(workspace1)
        
        workspace2_data = {
            "name": "Workspace 2",
            "owner_id": user2.id, 
            "settings": {}
        }
        workspace2 = Workspace(**workspace2_data)
        db_session.add(workspace2)
        
        await db_session.commit()
        await db_session.refresh(workspace1)
        await db_session.refresh(workspace2)
        
        # Create characters in each workspace
        character1_data = {
            "workspace_id": workspace1.id,
            "name": "Character 1",
            "character_type": CharacterType.PC,
            "attributes": {}
        }
        character1 = Character(**character1_data)
        db_session.add(character1)
        
        character2_data = {
            "workspace_id": workspace2.id,
            "name": "Character 2", 
            "character_type": CharacterType.NPC,
            "attributes": {}
        }
        character2 = Character(**character2_data)
        db_session.add(character2)
        
        await db_session.commit()
        await db_session.refresh(character1)
        await db_session.refresh(character2)
        
        # Verify workspace 1 user can only see workspace 1 characters
        workspace1_chars = await db_session.execute(
            select(Character).where(Character.workspace_id == workspace1.id)
        )
        workspace1_results = workspace1_chars.scalars().all()
        assert len(workspace1_results) == 1
        assert workspace1_results[0].name == "Character 1"
        
        # Verify workspace 2 user can only see workspace 2 characters
        workspace2_chars = await db_session.execute(
            select(Character).where(Character.workspace_id == workspace2.id)
        )
        workspace2_results = workspace2_chars.scalars().all()
        assert len(workspace2_results) == 1
        assert workspace2_results[0].name == "Character 2"
        
        # Verify user1 cannot access workspace2
        with pytest.raises(HTTPException):
            await get_workspace_access(workspace2.id, user1, db_session)
        
        # Verify user2 cannot access workspace1
        with pytest.raises(HTTPException):
            await get_workspace_access(workspace1.id, user2, db_session)


class TestPermissionLevels:
    """Test different permission levels work correctly."""

    async def test_owner_permissions(self, db_session: AsyncSession):
        """Test workspace owner has all permissions."""
        # Create user and workspace
        user_data = {
            "email": "owner@example.com",
            "password_hash": "$2b$12$test.hash.here",
            "is_verified": True,
            "is_active": True,
        }
        user = User(**user_data)
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        workspace_data = {
            "name": "Owner Workspace",
            "owner_id": user.id,
            "settings": {}
        }
        workspace = Workspace(**workspace_data)
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        
        # Get access and verify permissions
        access = await get_workspace_access(workspace.id, user, db_session)
        assert access.role == WorkspaceRole.OWNER
        assert access.can_read() is True
        assert access.can_write() is True
        assert access.can_manage() is True

    async def test_gm_permissions(self, db_session: AsyncSession):
        """Test GM has read/write but not manage permissions."""
        # Create owner user
        owner_data = {
            "email": "owner@example.com",
            "password_hash": "$2b$12$test.hash.here",
            "is_verified": True,
            "is_active": True,
        }
        owner = User(**owner_data)
        db_session.add(owner)
        
        # Create GM user
        gm_data = {
            "email": "gm@example.com",
            "password_hash": "$2b$12$test.hash.here",
            "is_verified": True,
            "is_active": True,
        }
        gm = User(**gm_data)
        db_session.add(gm)
        
        await db_session.commit()
        await db_session.refresh(owner)
        await db_session.refresh(gm)
        
        # Create workspace
        workspace_data = {
            "name": "GM Workspace",
            "owner_id": owner.id,
            "settings": {}
        }
        workspace = Workspace(**workspace_data)
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        
        # Add GM as member
        member_data = {
            "workspace_id": workspace.id,
            "user_id": gm.id,
            "role": WorkspaceRole.GM,
            "is_active": True
        }
        member = WorkspaceMember(**member_data)
        db_session.add(member)
        await db_session.commit()
        
        # Get access and verify permissions
        access = await get_workspace_access(workspace.id, gm, db_session)
        assert access.role == WorkspaceRole.GM
        assert access.can_read() is True
        assert access.can_write() is True
        assert access.can_manage() is False

    async def test_player_permissions(self, db_session: AsyncSession):
        """Test player has only read permissions."""
        # Create owner user
        owner_data = {
            "email": "owner@example.com",
            "password_hash": "$2b$12$test.hash.here",
            "is_verified": True,
            "is_active": True,
        }
        owner = User(**owner_data)
        db_session.add(owner)
        
        # Create player user
        player_data = {
            "email": "player@example.com",
            "password_hash": "$2b$12$test.hash.here",
            "is_verified": True,
            "is_active": True,
        }
        player = User(**player_data)
        db_session.add(player)
        
        await db_session.commit()
        await db_session.refresh(owner)
        await db_session.refresh(player)
        
        # Create workspace
        workspace_data = {
            "name": "Player Workspace",
            "owner_id": owner.id,
            "settings": {}
        }
        workspace = Workspace(**workspace_data)
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        
        # Add player as member
        member_data = {
            "workspace_id": workspace.id,
            "user_id": player.id,
            "role": WorkspaceRole.PLAYER,
            "is_active": True
        }
        member = WorkspaceMember(**member_data)
        db_session.add(member)
        await db_session.commit()
        
        # Get access and verify permissions
        access = await get_workspace_access(workspace.id, player, db_session)
        assert access.role == WorkspaceRole.PLAYER
        assert access.can_read() is True
        assert access.can_write() is False
        assert access.can_manage() is False


class TestInactiveMembers:
    """Test handling of inactive workspace members."""

    async def test_inactive_member_denied_access(self, db_session: AsyncSession):
        """Test that inactive members are denied access."""
        # Create owner user
        owner_data = {
            "email": "owner@example.com",
            "password_hash": "$2b$12$test.hash.here",
            "is_verified": True,
            "is_active": True,
        }
        owner = User(**owner_data)
        db_session.add(owner)
        
        # Create member user
        member_user_data = {
            "email": "member@example.com",
            "password_hash": "$2b$12$test.hash.here",
            "is_verified": True,
            "is_active": True,
        }
        member_user = User(**member_user_data)
        db_session.add(member_user)
        
        await db_session.commit()
        await db_session.refresh(owner)
        await db_session.refresh(member_user)
        
        # Create workspace
        workspace_data = {
            "name": "Inactive Member Workspace",
            "owner_id": owner.id,
            "settings": {}
        }
        workspace = Workspace(**workspace_data)
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        
        # Add inactive member
        member_data = {
            "workspace_id": workspace.id,
            "user_id": member_user.id,
            "role": WorkspaceRole.GM,
            "is_active": False  # Inactive member
        }
        member = WorkspaceMember(**member_data)
        db_session.add(member)
        await db_session.commit()
        
        # Verify access is denied for inactive member
        with pytest.raises(HTTPException) as exc_info:
            await get_workspace_access(workspace.id, member_user, db_session)
        
        assert exc_info.value.status_code == 403
        assert "Access denied to this workspace" in exc_info.value.detail


class TestEntityQueries:
    """Test entity queries respect workspace boundaries."""

    async def test_character_queries_respect_workspace(self, db_session: AsyncSession):
        """Test that character queries properly filter by workspace."""
        # Create two users and workspaces
        user1_data = {
            "email": "user1@example.com",
            "password_hash": "$2b$12$test.hash.here",
            "is_verified": True,
            "is_active": True,
        }
        user1 = User(**user1_data)
        db_session.add(user1)
        
        user2_data = {
            "email": "user2@example.com",
            "password_hash": "$2b$12$test.hash.here",
            "is_verified": True,
            "is_active": True,
        }
        user2 = User(**user2_data)
        db_session.add(user2)
        
        await db_session.commit()
        await db_session.refresh(user1)
        await db_session.refresh(user2)
        
        workspace1_data = {
            "name": "Campaign 1",
            "owner_id": user1.id,
            "settings": {}
        }
        workspace1 = Workspace(**workspace1_data)
        db_session.add(workspace1)
        
        workspace2_data = {
            "name": "Campaign 2",
            "owner_id": user2.id,
            "settings": {}
        }
        workspace2 = Workspace(**workspace2_data)
        db_session.add(workspace2)
        
        await db_session.commit()
        await db_session.refresh(workspace1)
        await db_session.refresh(workspace2)
        
        # Create characters in each workspace
        for i in range(3):
            char1_data = {
                "workspace_id": workspace1.id,
                "name": f"Campaign1_Char{i}",
                "character_type": CharacterType.PC,
                "attributes": {}
            }
            char1 = Character(**char1_data)
            db_session.add(char1)
            
            char2_data = {
                "workspace_id": workspace2.id,
                "name": f"Campaign2_Char{i}",
                "character_type": CharacterType.NPC,
                "attributes": {}
            }
            char2 = Character(**char2_data)
            db_session.add(char2)
        
        await db_session.commit()
        
        # Query characters for each workspace
        workspace1_query = select(Character).where(
            Character.workspace_id == workspace1.id
        )
        workspace1_results = await db_session.execute(workspace1_query)
        workspace1_chars = workspace1_results.scalars().all()
        
        workspace2_query = select(Character).where(
            Character.workspace_id == workspace2.id
        )
        workspace2_results = await db_session.execute(workspace2_query)
        workspace2_chars = workspace2_results.scalars().all()
        
        # Verify isolation
        assert len(workspace1_chars) == 3
        assert len(workspace2_chars) == 3
        
        # Verify no cross-contamination
        workspace1_names = {char.name for char in workspace1_chars}
        workspace2_names = {char.name for char in workspace2_chars}
        
        assert workspace1_names.isdisjoint(workspace2_names)
        
        # Verify proper character types
        for char in workspace1_chars:
            assert char.character_type == CharacterType.PC
            assert "Campaign1_" in char.name
        
        for char in workspace2_chars:
            assert char.character_type == CharacterType.NPC
            assert "Campaign2_" in char.name