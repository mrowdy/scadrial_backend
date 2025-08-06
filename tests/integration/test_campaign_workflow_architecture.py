"""
Week 4: Integration Test Architecture - Campaign Workflow Testing

This module establishes the foundation for Phase 2 integration testing by implementing 
proven patterns from entity tests for multi-entity RPG campaign workflows.

Follows the REALISTIC_TEST_STRATEGY.md Week 4 approach:
- Test Application Architecture patterns
- Multi-entity relationship management  
- End-to-end campaign creation workflows
"""
import pytest
from uuid import uuid4, UUID
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timezone, date
from typing import Dict, List, Optional

from app.models.user import User
from app.models.workspace import Workspace, WorkspaceRole
from app.models.campaign import (
    Character, Location, Session, JournalEntry, Item, Information,
    CharacterType, LocationType, SessionStatus, ItemType, ItemRarity, InformationType
)
from app.api.controllers.campaign import (
    CharacterController, LocationController, SessionController,
    JournalController, ItemController, InformationController
)
from app.api.schemas_dir.campaign import (
    CharacterCreate, LocationCreate, SessionCreate, JournalEntryCreate,
    ItemCreate, InformationCreate
)
from app.core.dependencies import WorkspaceAccess


@pytest.fixture
async def campaign_foundation(db_session: AsyncSession):
    """Create the basic campaign foundation: user, workspace, and controllers."""
    # Create user
    user = User(
        email="gm@campaign.com",
        password_hash="$2b$12$test.hash.here",
        is_verified=True,
        is_active=True
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Store user ID to avoid lazy loading
    user_id = user.id

    # Create workspace
    workspace = Workspace(
        name="Epic Fantasy Campaign",
        description="A grand adventure awaits",
        owner_id=user_id,
        settings={"theme": "fantasy", "system": "D&D 5e"}
    )
    db_session.add(workspace)
    await db_session.commit() 
    await db_session.refresh(workspace)

    # Store workspace data to avoid lazy loading
    workspace_id = workspace.id
    workspace_name = workspace.name

    # Create workspace access
    workspace_access = WorkspaceAccess(workspace=workspace, role=WorkspaceRole.OWNER)

    # Create all entity controllers using proven pattern
    controllers = {
        "character": CharacterController(db_session, workspace_id),
        "location": LocationController(db_session, workspace_id), 
        "session": SessionController(db_session, workspace_id),
        "journal": JournalController(db_session, workspace_id),
        "item": ItemController(db_session, workspace_id),
        "information": InformationController(db_session, workspace_id)
    }

    return {
        "user": user,
        "workspace": workspace,
        "workspace_access": workspace_access,
        "controllers": controllers,
        "db_session": db_session
    }


class TestCampaignWorkflowArchitecture:
    """Test the foundational patterns for campaign workflow testing."""

    async def test_campaign_foundation_setup_moved(self, campaign_foundation):
        """Test that campaign foundation is properly established."""
        foundation = campaign_foundation
        
        # Verify user creation
        assert foundation["user"].email == "gm@campaign.com"
        assert foundation["user"].is_active is True
        
        # Verify workspace creation
        assert foundation["workspace"].name == "Epic Fantasy Campaign"
        assert foundation["workspace"].owner_id == foundation["user"].id
        
        # Verify workspace access
        assert foundation["workspace_access"].workspace_id == foundation["workspace"].id
        assert foundation["workspace_access"].role == WorkspaceRole.OWNER
        
        # Verify all controllers are available
        expected_controllers = ["character", "location", "session", "journal", "item", "information"]
        for controller_name in expected_controllers:
            assert controller_name in foundation["controllers"]
            controller = foundation["controllers"][controller_name]
            assert controller.workspace_id == foundation["workspace"].id


    async def test_basic_entity_creation_workflow(self, campaign_foundation):
        """Test creating one entity of each type using proven patterns."""
        foundation = campaign_foundation
        controllers = foundation["controllers"]
        workspace_access = foundation["workspace_access"]
        db_session = foundation["db_session"]

        created_entities = {}

        # Create Character using proven pattern
        character_data = CharacterCreate(
            name="Aragorn",
            character_type=CharacterType.PC,
            description="A ranger and future king",
            attributes={"level": 10, "class": "Ranger"}
        )
        character = await controllers["character"].create(db_session, character_data, workspace_access)
        created_entities["character"] = character
        assert character.name == "Aragorn"
        assert character.character_type == CharacterType.PC

        # Create Location using proven pattern
        location_data = LocationCreate(
            name="Rivendell",
            location_type=LocationType.CITY,
            description="The elven refuge",
            attributes={"population": 500, "ruler": "Elrond"}
        )
        location = await controllers["location"].create(db_session, location_data, workspace_access)
        created_entities["location"] = location
        assert location.name == "Rivendell"
        assert location.location_type == LocationType.CITY

        # Create Session using proven pattern
        session_data = SessionCreate(
            title="The Council of Elrond",
            summary="Important decisions are made",
            session_date=date.today(),
            status=SessionStatus.PLANNED
        )
        session = await controllers["session"].create(db_session, session_data, workspace_access)
        created_entities["session"] = session
        assert session.title == "The Council of Elrond"
        assert session.status == SessionStatus.PLANNED

        # Create Journal Entry using proven pattern
        journal_data = JournalEntryCreate(
            title="Campaign Begins",
            content="The fellowship forms at the council",
            entry_date=date.today(),
            is_major_event=True
        )
        journal = await controllers["journal"].create(db_session, journal_data, workspace_access)
        created_entities["journal"] = journal
        assert journal.title == "Campaign Begins"
        assert journal.is_major_event is True

        # Create Item using proven pattern  
        item_data = ItemCreate(
            name="Sting",
            description="A glowing elvish blade",
            item_type=ItemType.WEAPON,
            rarity=ItemRarity.RARE,
            properties={"damage": "1d6+2", "glows": True}
        )
        item = await controllers["item"].create(db_session, item_data, workspace_access)
        created_entities["item"] = item
        assert item.name == "Sting"
        assert item.rarity == ItemRarity.RARE

        # Create Information using proven pattern
        info_data = InformationCreate(
            title="The One Ring's History",
            content="Forged by the Dark Lord in Mount Doom",
            info_type=InformationType.SECRET,
            is_player_visible=False,
            importance_level=5
        )
        information = await controllers["information"].create(db_session, info_data, workspace_access)
        created_entities["information"] = information
        assert information.title == "The One Ring's History"
        assert information.is_player_visible is False

        # Verify all entities are in the same workspace
        for entity_name, entity in created_entities.items():
            assert entity.workspace_id == workspace_access.workspace_id
            assert entity.id is not None

        return created_entities


@pytest.fixture
async def populated_campaign(campaign_foundation):
    """Create a campaign with multiple entities for workflow testing."""
    foundation = campaign_foundation
    controllers = foundation["controllers"]
    workspace_access = foundation["workspace_access"]
    db_session = foundation["db_session"]

    entities = {}

    # Create multiple characters
    character_data_list = [
        ("Aragorn", CharacterType.PC, {"level": 10, "class": "Ranger"}),
        ("Gandalf", CharacterType.NPC, {"level": 20, "class": "Wizard"}),
        ("Boromir", CharacterType.PC, {"level": 8, "class": "Fighter"})
    ]

    entities["characters"] = []
    for name, char_type, attributes in character_data_list:
        char_data = CharacterCreate(
            name=name,
            character_type=char_type,
            description=f"A {char_type.value} in the fellowship",
            attributes=attributes
        )
        char = await controllers["character"].create(db_session, char_data, workspace_access)
        entities["characters"].append(char)

    # Create multiple locations with hierarchy
    location_data_list = [
        ("Middle Earth", LocationType.REGION, None, {"type": "continent"}),
        ("Rivendell", LocationType.CITY, None, {"population": 500}),
        ("Moria", LocationType.DUNGEON, None, {"danger_level": "high"})
    ]

    entities["locations"] = []
    for name, loc_type, parent_id, attributes in location_data_list:
        loc_data = LocationCreate(
            name=name,
            location_type=loc_type,
            parent_id=parent_id,
            description=f"A {loc_type.value} in the campaign",
            attributes=attributes
        )
        loc = await controllers["location"].create(db_session, loc_data, workspace_access)
        entities["locations"].append(loc)

    # Create multiple sessions
    session_data_list = [
        ("The Council of Elrond", SessionStatus.COMPLETED, True),
        ("Through Moria", SessionStatus.COMPLETED, True), 
        ("The Breaking of the Fellowship", SessionStatus.PLANNED, False)
    ]

    entities["sessions"] = []
    for title, status, has_date in session_data_list:
        session_data = SessionCreate(
            title=title,
            summary=f"Session: {title}",
            status=status,
            session_date=date.today() if has_date else None
        )
        session = await controllers["session"].create(db_session, session_data, workspace_access)
        entities["sessions"].append(session)

    foundation["entities"] = entities
    return foundation


class TestMultiEntityWorkflows:
    """Test workflows that span multiple entities."""

    async def test_populated_campaign_fixture_verification(self, populated_campaign):
        """Verify the populated campaign fixture works correctly."""
        campaign = populated_campaign
        entities = campaign["entities"]

        # Verify all entity types were created
        assert len(entities["characters"]) == 3
        assert len(entities["locations"]) == 3
        assert len(entities["sessions"]) == 3

    async def test_campaign_creation_complete_workflow(self, populated_campaign):
        """Test the complete campaign creation workflow."""
        campaign = populated_campaign
        entities = campaign["entities"]

        # Verify all entity types were created
        assert len(entities["characters"]) == 3
        assert len(entities["locations"]) == 3
        assert len(entities["sessions"]) == 3

        # Verify workspace consistency
        workspace_id = campaign["workspace_access"].workspace_id
        
        for char in entities["characters"]:
            assert char.workspace_id == workspace_id
        
        for loc in entities["locations"]:
            assert loc.workspace_id == workspace_id
            
        for session in entities["sessions"]:
            assert session.workspace_id == workspace_id

        # Verify character types are correct
        character_names = [char.name for char in entities["characters"]]
        assert "Aragorn" in character_names
        assert "Gandalf" in character_names
        assert "Boromir" in character_names

        # Verify session statuses
        session_statuses = [session.status for session in entities["sessions"]]
        assert SessionStatus.COMPLETED in session_statuses
        assert SessionStatus.PLANNED in session_statuses

    async def test_cross_entity_data_consistency(self, populated_campaign):
        """Test that data remains consistent across different entity controllers."""
        campaign = populated_campaign
        controllers = campaign["controllers"]
        workspace_access = campaign["workspace_access"]
        db_session = campaign["db_session"]

        # Get counts from each controller
        char_count = await controllers["character"].count(db_session, workspace_access)
        loc_count = await controllers["location"].count(db_session, workspace_access)
        session_count = await controllers["session"].count(db_session, workspace_access)

        # Verify counts match our created entities
        assert char_count == 3
        assert loc_count == 3
        assert session_count == 3

        # Test retrieval of specific entities
        characters = campaign["entities"]["characters"]
        first_char = characters[0]
        
        # Retrieve through controller and verify consistency
        retrieved_char = await controllers["character"].get(db_session, first_char.id, workspace_access)
        assert retrieved_char is not None
        assert retrieved_char.id == first_char.id
        assert retrieved_char.name == first_char.name
        assert retrieved_char.workspace_id == workspace_access.workspace_id


class TestWorkspaceIsolationIntegration:
    """Test workspace isolation across multiple entities."""

    async def test_multi_workspace_entity_isolation(self, db_session: AsyncSession):
        """Test that entities from different workspaces remain isolated."""
        
        # Create first user and workspace
        user1 = User(
            email="user1@test.com",
            password_hash="$2b$12$test.hash.here",
            is_verified=True,
            is_active=True
        )
        db_session.add(user1)
        await db_session.commit()
        await db_session.refresh(user1)

        workspace1 = Workspace(
            name="Campaign 1",
            description="First campaign",
            owner_id=user1.id
        )
        db_session.add(workspace1)
        await db_session.commit()
        await db_session.refresh(workspace1)

        workspace1_access = WorkspaceAccess(workspace=workspace1, role=WorkspaceRole.OWNER)

        # Create second user and workspace
        user2 = User(
            email="user2@test.com", 
            password_hash="$2b$12$test.hash.here",
            is_verified=True,
            is_active=True
        )
        db_session.add(user2)
        await db_session.commit()
        await db_session.refresh(user2)

        workspace2 = Workspace(
            name="Campaign 2",
            description="Second campaign",
            owner_id=user2.id
        )
        db_session.add(workspace2)
        await db_session.commit()
        await db_session.refresh(workspace2)

        workspace2_access = WorkspaceAccess(workspace=workspace2, role=WorkspaceRole.OWNER)

        # Create controllers for both workspaces
        controllers1 = {
            "character": CharacterController(db_session, workspace1.id),
            "location": LocationController(db_session, workspace1.id)
        }

        controllers2 = {
            "character": CharacterController(db_session, workspace2.id),
            "location": LocationController(db_session, workspace2.id)
        }

        # Create entities in workspace 1
        char1_data = CharacterCreate(
            name="Hero 1",
            character_type=CharacterType.PC
        )
        char1 = await controllers1["character"].create(db_session, char1_data, workspace1_access)

        loc1_data = LocationCreate(
            name="City 1",
            location_type=LocationType.CITY
        )
        loc1 = await controllers1["location"].create(db_session, loc1_data, workspace1_access)

        # Create entities in workspace 2
        char2_data = CharacterCreate(
            name="Hero 2", 
            character_type=CharacterType.PC
        )
        char2 = await controllers2["character"].create(db_session, char2_data, workspace2_access)

        loc2_data = LocationCreate(
            name="City 2",
            location_type=LocationType.CITY
        )
        loc2 = await controllers2["location"].create(db_session, loc2_data, workspace2_access)

        # Verify workspace isolation
        
        # Controllers 1 should only see workspace 1 entities
        char1_count = await controllers1["character"].count(db_session, workspace1_access)
        loc1_count = await controllers1["location"].count(db_session, workspace1_access)
        
        assert char1_count == 1
        assert loc1_count == 1

        # Controllers 2 should only see workspace 2 entities
        char2_count = await controllers2["character"].count(db_session, workspace2_access)
        loc2_count = await controllers2["location"].count(db_session, workspace2_access)
        
        assert char2_count == 1
        assert loc2_count == 1

        # Cross-workspace access should return None
        char1_from_ws2 = await controllers2["character"].get(db_session, char1.id, workspace2_access)
        assert char1_from_ws2 is None

        char2_from_ws1 = await controllers1["character"].get(db_session, char2.id, workspace1_access)
        assert char2_from_ws1 is None


class TestIntegrationTestFoundation:
    """Test the foundational patterns for integration testing."""

    async def test_integration_test_fixture_consistency(self, db_session: AsyncSession):
        """Test that integration test fixtures maintain consistency across operations."""
        
        # This test verifies that the patterns we're using for integration testing
        # are reliable and consistent with our proven entity test patterns
        
        user = User(
            email="integration@test.com",
            password_hash="$2b$12$test.hash.here",
            is_verified=True,
            is_active=True
        )
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)

        workspace = Workspace(
            name="Integration Test Workspace",
            description="For testing integration patterns",
            owner_id=user.id,
            settings={"test_mode": True}
        )
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)

        workspace_access = WorkspaceAccess(workspace=workspace, role=WorkspaceRole.OWNER)

        # Create all controller types
        controllers = [
            CharacterController(db_session, workspace.id),
            LocationController(db_session, workspace.id),
            SessionController(db_session, workspace.id),
            JournalController(db_session, workspace.id),
            ItemController(db_session, workspace.id),
            InformationController(db_session, workspace.id)
        ]

        # Verify all controllers have correct workspace_id
        for controller in controllers:
            assert controller.workspace_id == workspace.id

        # Verify workspace access is properly formed
        assert workspace_access.workspace_id == workspace.id
        assert workspace_access.role == WorkspaceRole.OWNER

        # Verify database session is functional
        assert db_session.is_active
        
        # This confirms our integration test foundation is solid
        # and ready for complex workflow testing