import pytest
from uuid import uuid4, UUID
from unittest.mock import AsyncMock, MagicMock

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.core.dependencies import (
    get_workspace_access, get_workspace_write_access, WorkspaceAccess
)
from app.models.user import User
from app.models.workspace import Workspace, WorkspaceMember, WorkspaceRole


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
    # Access ID immediately to ensure it's loaded
    _ = user.id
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
    # Access ID immediately to ensure it's loaded
    _ = user.id
    return user


@pytest.fixture
async def workspace_owner(db_session: AsyncSession, user: User) -> Workspace:
    """Create a workspace owned by user."""
    # Store user ID to avoid lazy loading issues
    user_id = user.id
    workspace_data = {
        "name": "Owner Workspace",
        "description": "A workspace owned by the test user",
        "owner_id": user_id,
        "settings": {"theme": "dark", "timezone": "UTC"},
    }
    workspace = Workspace(**workspace_data)
    db_session.add(workspace)
    await db_session.commit()
    await db_session.refresh(workspace)
    return workspace


@pytest.fixture
async def workspace_member(db_session: AsyncSession) -> dict:
    """Create a workspace where user is a member."""
    # Create users within this fixture to avoid async context issues
    user_data = {
        "email": "test@example.com",
        "password_hash": "$2b$12$test.hash.here",
        "is_verified": True,
        "is_active": True,
    }
    user = User(**user_data)
    
    other_user_data = {
        "email": "other@example.com",
        "password_hash": "$2b$12$test.hash.here",
        "is_verified": True,
        "is_active": True,
    }
    other_user = User(**other_user_data)
    
    db_session.add_all([user, other_user])
    await db_session.commit()
    await db_session.refresh(user)
    await db_session.refresh(other_user)
    
    # Store user IDs immediately to avoid lazy loading issues
    other_user_id = other_user.id
    user_id = user.id
    
    # Create workspace owned by other_user
    workspace_data = {
        "name": "Member Workspace", 
        "description": "A workspace where user is a member",
        "owner_id": other_user_id,
        "settings": {"theme": "light", "timezone": "UTC"},
    }
    workspace = Workspace(**workspace_data)
    db_session.add(workspace)
    await db_session.commit()
    await db_session.refresh(workspace)
    
    # Store workspace ID to avoid lazy loading issues
    workspace_id = workspace.id
    
    # Add user as a member
    member_data = {
        "workspace_id": workspace_id,
        "user_id": user_id,
        "role": WorkspaceRole.GM,
        "is_active": True
    }
    member = WorkspaceMember(**member_data)
    db_session.add(member)
    await db_session.commit()
    await db_session.refresh(member)
    
    # Store member ID to avoid lazy loading issues
    member_id = member.id
    
    return {
        "workspace": workspace,
        "workspace_id": workspace_id,
        "member": member,
        "member_id": member_id,
        "user": user,
        "user_id": user_id,
        "other_user": other_user,
        "other_user_id": other_user_id
    }


@pytest.fixture
async def workspace_player(db_session: AsyncSession, other_user: User, user: User) -> tuple[Workspace, WorkspaceMember]:
    """Create a workspace where user is a player member."""
    # Store user IDs to avoid lazy loading issues
    other_user_id = other_user.id
    user_id = user.id
    
    # Create workspace owned by other_user
    workspace_data = {
        "name": "Player Workspace",
        "description": "A workspace where user is a player",
        "owner_id": other_user_id,
        "settings": {"theme": "light", "timezone": "UTC"},
    }
    workspace = Workspace(**workspace_data)
    db_session.add(workspace)
    await db_session.commit()
    await db_session.refresh(workspace)
    
    # Store workspace ID to avoid lazy loading issues
    workspace_id = workspace.id
    
    # Add user as a player member
    member_data = {
        "workspace_id": workspace_id,
        "user_id": user_id,
        "role": WorkspaceRole.PLAYER,
        "is_active": True
    }
    member = WorkspaceMember(**member_data)
    db_session.add(member)
    await db_session.commit()
    await db_session.refresh(member)
    
    return workspace, member


@pytest.fixture
async def workspace_no_access(db_session: AsyncSession, other_user: User) -> Workspace:
    """Create a workspace where user has no access."""
    # Store user ID to avoid lazy loading issues
    other_user_id = other_user.id
    workspace_data = {
        "name": "No Access Workspace",
        "description": "A workspace where user has no access",
        "owner_id": other_user_id,
        "settings": {"theme": "light", "timezone": "UTC"},
    }
    workspace = Workspace(**workspace_data)
    db_session.add(workspace)
    await db_session.commit()
    await db_session.refresh(workspace)
    return workspace


class TestWorkspaceAccess:
    """Test WorkspaceAccess permission logic."""

    def test_owner_permissions(self):
        """Test owner has all permissions."""
        workspace = Workspace(id=uuid4(), name="Test", owner_id=uuid4(), settings={})
        access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        
        assert access.can_read() is True
        assert access.can_write() is True
        assert access.can_manage() is True

    def test_gm_permissions(self):
        """Test GM has read and write but not manage permissions."""
        workspace = Workspace(id=uuid4(), name="Test", owner_id=uuid4(), settings={})
        access = WorkspaceAccess(workspace, WorkspaceRole.GM)
        
        assert access.can_read() is True
        assert access.can_write() is True
        assert access.can_manage() is False

    def test_player_permissions(self):
        """Test player has only read permissions."""
        workspace = Workspace(id=uuid4(), name="Test", owner_id=uuid4(), settings={})
        access = WorkspaceAccess(workspace, WorkspaceRole.PLAYER)
        
        assert access.can_read() is True
        assert access.can_write() is False
        assert access.can_manage() is False


class TestGetWorkspaceAccess:
    """Test the get_workspace_access dependency function."""

    async def test_workspace_owner_access(self, db_session: AsyncSession, user: User, workspace_owner: Workspace):
        """Test workspace owner gets owner access."""
        access = await get_workspace_access(workspace_owner.id, user, db_session)
        
        assert access.workspace.id == workspace_owner.id
        assert access.role == WorkspaceRole.OWNER
        assert access.can_read() is True
        assert access.can_write() is True
        assert access.can_manage() is True

    async def test_workspace_member_access(self, db_session: AsyncSession):
        """Test workspace member gets appropriate access."""
        # Create users within this test to avoid async context issues
        user_data = {
            "email": "test@example.com",
            "password_hash": "$2b$12$test.hash.here",
            "is_verified": True,
            "is_active": True,
        }
        user = User(**user_data)
        
        other_user_data = {
            "email": "other@example.com",
            "password_hash": "$2b$12$test.hash.here",
            "is_verified": True,
            "is_active": True,
        }
        other_user = User(**other_user_data)
        
        db_session.add_all([user, other_user])
        await db_session.commit()
        await db_session.refresh(user)
        await db_session.refresh(other_user)
        
        # Store user IDs immediately to avoid lazy loading issues
        other_user_id = other_user.id
        user_id = user.id
        
        # Create workspace owned by other_user
        workspace_data = {
            "name": "Member Workspace", 
            "description": "A workspace where user is a member",
            "owner_id": other_user_id,
            "settings": {"theme": "light", "timezone": "UTC"},
        }
        workspace = Workspace(**workspace_data)
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        
        # Store workspace ID to avoid lazy loading issues
        workspace_id = workspace.id
        
        # Add user as a member
        member_data = {
            "workspace_id": workspace_id,
            "user_id": user_id,
            "role": WorkspaceRole.GM,
            "is_active": True
        }
        member = WorkspaceMember(**member_data)
        db_session.add(member)
        await db_session.commit()
        await db_session.refresh(member)
        
        # Test workspace access within the same async context
        access = await get_workspace_access(workspace_id, user, db_session)
        
        assert access.workspace.id == workspace_id
        assert access.role == WorkspaceRole.GM
        assert access.can_read() is True
        assert access.can_write() is True
        assert access.can_manage() is False

    async def test_workspace_player_access(self, db_session: AsyncSession, user: User, workspace_player: tuple[Workspace, WorkspaceMember]):
        """Test workspace player gets player access."""
        workspace, member = workspace_player
        access = await get_workspace_access(workspace.id, user, db_session)
        
        assert access.workspace.id == workspace.id
        assert access.role == WorkspaceRole.PLAYER
        assert access.can_read() is True
        assert access.can_write() is False
        assert access.can_manage() is False

    async def test_workspace_no_access_denied(self, db_session: AsyncSession, user: User, workspace_no_access: Workspace):
        """Test user with no workspace access gets 403."""
        with pytest.raises(HTTPException) as exc_info:
            await get_workspace_access(workspace_no_access.id, user, db_session)
        
        assert exc_info.value.status_code == 403
        assert "Access denied to this workspace" in exc_info.value.detail

    async def test_workspace_not_found(self, db_session: AsyncSession, user: User):
        """Test non-existent workspace raises 403."""
        non_existent_id = uuid4()
        
        with pytest.raises(HTTPException) as exc_info:
            await get_workspace_access(non_existent_id, user, db_session)
        
        assert exc_info.value.status_code == 403
        assert "Access denied to this workspace" in exc_info.value.detail

    async def test_inactive_member_denied(self, db_session: AsyncSession, user: User, workspace_member: tuple[Workspace, WorkspaceMember]):
        """Test inactive workspace member gets denied access."""
        workspace, member = workspace_member
        
        # Deactivate the member
        member.is_active = False
        db_session.add(member)
        await db_session.commit()
        
        with pytest.raises(HTTPException) as exc_info:
            await get_workspace_access(workspace.id, user, db_session)
        
        assert exc_info.value.status_code == 403
        assert "Access denied to this workspace" in exc_info.value.detail


class TestGetWorkspaceWriteAccess:
    """Test the get_workspace_write_access dependency function."""

    async def test_owner_write_access_granted(self, db_session: AsyncSession, user: User, workspace_owner: Workspace):
        """Test workspace owner gets write access."""
        access = await get_workspace_write_access(workspace_owner.id, user, db_session)
        
        assert access.workspace.id == workspace_owner.id
        assert access.role == WorkspaceRole.OWNER
        assert access.can_write() is True

    async def test_gm_write_access_granted(self, db_session: AsyncSession, user: User, workspace_member: tuple[Workspace, WorkspaceMember]):
        """Test GM gets write access."""
        workspace, member = workspace_member
        access = await get_workspace_write_access(workspace.id, user, db_session)
        
        assert access.workspace.id == workspace.id
        assert access.role == WorkspaceRole.GM
        assert access.can_write() is True

    async def test_player_write_access_denied(self, db_session: AsyncSession, user: User, workspace_player: tuple[Workspace, WorkspaceMember]):
        """Test player is denied write access."""
        workspace, member = workspace_player
        
        with pytest.raises(HTTPException) as exc_info:
            await get_workspace_write_access(workspace.id, user, db_session)
        
        assert exc_info.value.status_code == 403
        assert "Write access denied to this workspace" in exc_info.value.detail

    async def test_no_access_write_denied(self, db_session: AsyncSession, user: User, workspace_no_access: Workspace):
        """Test user with no access is denied write access."""
        with pytest.raises(HTTPException) as exc_info:
            await get_workspace_write_access(workspace_no_access.id, user, db_session)
        
        assert exc_info.value.status_code == 403
        assert "Access denied to this workspace" in exc_info.value.detail


class TestWorkspaceMultiTenancy:
    """Test workspace multi-tenancy scenarios."""

    async def test_multiple_workspaces_isolation(self, db_session: AsyncSession, user: User, other_user: User):
        """Test that workspaces are properly isolated from each other."""
        # Store user IDs to avoid lazy loading issues
        user_id = user.id
        other_user_id = other_user.id
        
        # Create two workspaces
        workspace1_data = {
            "name": "Workspace 1",
            "owner_id": user_id,
            "settings": {}
        }
        workspace1 = Workspace(**workspace1_data)
        db_session.add(workspace1)
        
        workspace2_data = {
            "name": "Workspace 2", 
            "owner_id": other_user_id,
            "settings": {}
        }
        workspace2 = Workspace(**workspace2_data)
        db_session.add(workspace2)
        
        await db_session.commit()
        await db_session.refresh(workspace1)
        await db_session.refresh(workspace2)
        
        # Store workspace IDs to avoid lazy loading issues
        workspace1_id = workspace1.id
        workspace2_id = workspace2.id
        
        # User should have access to workspace1 as owner
        access1 = await get_workspace_access(workspace1_id, user, db_session)
        assert access1.workspace.id == workspace1_id
        assert access1.role == WorkspaceRole.OWNER
        
        # User should NOT have access to workspace2
        with pytest.raises(HTTPException) as exc_info:
            await get_workspace_access(workspace2_id, user, db_session)
        assert exc_info.value.status_code == 403
        
        # Other user should have access to workspace2 as owner
        access2 = await get_workspace_access(workspace2_id, other_user, db_session)
        assert access2.workspace.id == workspace2_id
        assert access2.role == WorkspaceRole.OWNER
        
        # Other user should NOT have access to workspace1
        with pytest.raises(HTTPException) as exc_info:
            await get_workspace_access(workspace1_id, other_user, db_session)
        assert exc_info.value.status_code == 403

    async def test_workspace_member_role_changes(self, db_session: AsyncSession, user: User, other_user: User):
        """Test that workspace member role changes are reflected in access."""
        # Store user IDs to avoid lazy loading issues
        other_user_id = other_user.id
        user_id = user.id
        
        # Create workspace owned by other_user
        workspace_data = {
            "name": "Test Workspace",
            "owner_id": other_user_id,
            "settings": {}
        }
        workspace = Workspace(**workspace_data)
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        
        # Store workspace ID to avoid lazy loading issues
        workspace_id = workspace.id
        
        # Add user as GM member
        member_data = {
            "workspace_id": workspace_id,
            "user_id": user_id,
            "role": WorkspaceRole.GM,
            "is_active": True
        }
        member = WorkspaceMember(**member_data)
        db_session.add(member)
        await db_session.commit()
        
        # Check GM access
        access = await get_workspace_access(workspace_id, user, db_session)
        assert access.role == WorkspaceRole.GM
        assert access.can_write() is True
        
        # Change role to PLAYER
        member.role = WorkspaceRole.PLAYER
        db_session.add(member)
        await db_session.commit()
        
        # Check player access (write denied)
        access = await get_workspace_access(workspace_id, user, db_session)
        assert access.role == WorkspaceRole.PLAYER
        assert access.can_write() is False
        
        with pytest.raises(HTTPException) as exc_info:
            await get_workspace_write_access(workspace_id, user, db_session)
        assert exc_info.value.status_code == 403

    async def test_workspace_member_deactivation(self, db_session: AsyncSession, user: User, other_user: User):
        """Test that deactivated workspace members lose access."""
        # Store user IDs to avoid lazy loading issues
        other_user_id = other_user.id
        user_id = user.id
        
        # Create workspace and member
        workspace_data = {
            "name": "Test Workspace",
            "owner_id": other_user_id,
            "settings": {}
        }
        workspace = Workspace(**workspace_data)
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        
        # Store workspace ID to avoid lazy loading issues
        workspace_id = workspace.id
        
        member_data = {
            "workspace_id": workspace_id,
            "user_id": user_id,
            "role": WorkspaceRole.GM,
            "is_active": True
        }
        member = WorkspaceMember(**member_data)
        db_session.add(member)
        await db_session.commit()
        await db_session.refresh(member)
        
        # Confirm access works initially
        access = await get_workspace_access(workspace_id, user, db_session)
        assert access.role == WorkspaceRole.GM
        
        # Deactivate member
        member.is_active = False
        db_session.add(member)
        await db_session.commit()
        
        # Access should now be denied
        with pytest.raises(HTTPException) as exc_info:
            await get_workspace_access(workspace_id, user, db_session)
        assert exc_info.value.status_code == 403
        assert "Access denied to this workspace" in exc_info.value.detail