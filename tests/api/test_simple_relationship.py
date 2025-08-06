import pytest
from uuid import uuid4
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timezone

from app.models.user import User
from app.models.workspace import Workspace
from app.models.campaign import Character, CharacterType, Location, LocationType, EntityRelationship, EntityType
from app.api.controllers.campaign import RelationshipController
from app.api.schemas_dir.campaign import EntityRelationshipCreate
from app.core.dependencies import WorkspaceAccess, WorkspaceRole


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
    """Create a test workspace with explicit ID."""
    workspace_id = uuid4()
    workspace = Workspace(
        id=workspace_id,
        name="Test Campaign",
        description="A test campaign workspace",
        owner_id=test_user.id,
        settings={"theme": "dark"}
    )
    db_session.add(workspace)
    await db_session.commit()
    await db_session.refresh(workspace)
    return workspace


async def test_create_simple_relationship(db_session: AsyncSession, test_user: User):
    """Test creating a simple relationship without complex fixtures."""
    # Create workspace directly
    workspace_id = uuid4()
    workspace = Workspace(
        id=workspace_id,
        name="Test Campaign",
        description="A test campaign workspace",
        owner_id=test_user.id,
        settings={"theme": "dark"}
    )
    db_session.add(workspace)
    await db_session.commit()
    await db_session.refresh(workspace)
    
    # Create character with explicit ID
    character_id = uuid4()
    character = Character(
        id=character_id,
        workspace_id=workspace_id,
        name="Gandalf",
        description="A wise wizard",
        character_type=CharacterType.NPC,
        attributes={"level": 20, "class": "wizard"},
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    db_session.add(character)
    await db_session.commit()
    await db_session.refresh(character)
    
    # Create location with explicit ID
    location_id = uuid4()
    location = Location(
        id=location_id,
        workspace_id=workspace_id,
        name="Rivendell",
        description="An elven sanctuary",
        location_type=LocationType.CITY,
        attributes={"population": 500, "ruler": "Elrond"},
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    db_session.add(location)
    await db_session.commit()
    await db_session.refresh(location)
    
    # Create controller and workspace access
    controller = RelationshipController(db_session, workspace_id)
    workspace_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
    
    # Create relationship using explicit IDs
    relationship_data = EntityRelationshipCreate(
        from_entity_type=EntityType.CHARACTER,
        from_entity_id=character_id,
        to_entity_type=EntityType.LOCATION,
        to_entity_id=location_id,
        relationship_type="lives_in"
    )
    
    relationship = await controller.create_relationship(
        db_session, relationship_data, workspace_access
    )
    
    # Assertions
    assert relationship.from_entity_type == EntityType.CHARACTER
    assert relationship.from_entity_id == character_id
    assert relationship.to_entity_type == EntityType.LOCATION
    assert relationship.to_entity_id == location_id
    assert relationship.relationship_type == "lives_in"
    assert relationship.workspace_id == workspace_id