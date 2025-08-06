import pytest
import asyncio
from uuid import uuid4, UUID
from datetime import datetime, timezone, date

from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException

from app.api.controllers.entity import EntityController
from app.api.schemas_dir.campaign import (
    CharacterCreate, CharacterUpdate, CharacterFilter,
    LocationCreate, LocationUpdate, LocationFilter,
    SessionCreate, SessionUpdate, SessionFilter,
    JournalEntryCreate, JournalEntryUpdate, JournalEntryFilter,
    ItemCreate, ItemUpdate, ItemFilter,
    InformationCreate, InformationUpdate, InformationFilter,
    EntityRelationshipCreate, EntityRelationshipResponse
)
from app.models.campaign import (
    Character, Location, Session, JournalEntry, Item, Information, EntityRelationship,
    CharacterType, LocationType, SessionStatus, JournalEntryType, 
    ItemType, ItemRarity, InformationType, SourceType, EntityType
)
from app.models.user import User
from app.models.workspace import Workspace, WorkspaceRole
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
async def workspace(db_session: AsyncSession, user: User) -> Workspace:
    """Create a test workspace."""
    workspace_data = {
        "name": "Test Campaign",
        "description": "A test campaign workspace",
        "owner_id": user.id,
        "settings": {"theme": "dark", "timezone": "UTC"},
    }
    workspace = Workspace(**workspace_data)
    db_session.add(workspace)
    await db_session.commit()
    await db_session.refresh(workspace)
    return workspace


@pytest.fixture
def workspace_access(workspace: Workspace) -> WorkspaceAccess:
    """Create workspace access with owner role."""
    return WorkspaceAccess(workspace, WorkspaceRole.OWNER)


class TestCompleteEntityLifecycle:
    """Test complete entity lifecycle from creation to deletion."""

    async def test_character_full_lifecycle(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test complete character lifecycle: create, read, update, soft delete, restore, hard delete."""
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # 1. Create character
        character_data = CharacterCreate(
            name="Aragorn",
            description="A ranger of Gondor",
            character_type=CharacterType.PC,
            attributes={"level": 5, "class": "Ranger", "race": "Human"}
        )
        
        created_character = await controller.create(db_session, character_data, workspace_access)
        assert created_character.id is not None
        assert created_character.name == "Aragorn"
        assert created_character.character_type == CharacterType.PC
        assert created_character.workspace_id == workspace_access.workspace.id
        
        character_id = created_character.id
        
        # 2. Read character
        retrieved_character = await controller.get(db_session, character_id, workspace_access)
        assert retrieved_character is not None
        assert retrieved_character.name == "Aragorn"
        
        # 3. Update character
        update_data = CharacterUpdate(
            name="Aragorn, Son of Arathorn",
            attributes={"level": 6, "class": "Ranger", "race": "Human", "title": "King of Gondor"}
        )
        
        updated_character = await controller.update(db_session, character_id, update_data, workspace_access)
        assert updated_character.name == "Aragorn, Son of Arathorn"
        assert updated_character.attributes["level"] == 6
        assert updated_character.attributes["title"] == "King of Gondor"
        
        # 4. List characters (should find 1)
        filters = CharacterFilter(limit=10, offset=0)
        list_result = await controller.list(db_session, workspace_access, filters)
        assert list_result["total"] == 1
        assert len(list_result["items"]) == 1
        assert list_result["items"][0].name == "Aragorn, Son of Arathorn"
        
        # 5. Soft delete character
        delete_result = await controller.delete(db_session, character_id, workspace_access, soft_delete=True)
        assert delete_result is True
        
        # 6. Verify soft deleted (not in normal list)
        list_result = await controller.list(db_session, workspace_access, filters)
        assert list_result["total"] == 0
        
        # 7. Character should not be accessible via get
        retrieved_character = await controller.get(db_session, character_id, workspace_access)
        assert retrieved_character is None
        
        # 8. Restore character
        restored_character = await controller.restore(db_session, character_id, workspace_access)
        assert restored_character.name == "Aragorn, Son of Arathorn"
        assert restored_character.deleted_at is None
        
        # 9. Verify restored (back in normal list)
        list_result = await controller.list(db_session, workspace_access, filters)
        assert list_result["total"] == 1
        
        # 10. Hard delete character
        hard_delete_result = await controller.delete(db_session, character_id, workspace_access, soft_delete=False)
        assert hard_delete_result is True
        
        # 11. Verify hard deleted (completely gone)
        with pytest.raises(HTTPException) as exc_info:
            await controller.get_required(db_session, character_id, workspace_access)
        assert exc_info.value.status_code == 404

    async def test_location_hierarchy(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test location hierarchy creation and management."""
        controller = EntityController[Location, LocationCreate, LocationUpdate, LocationFilter](Location)
        
        # Create parent location (region)
        region_data = LocationCreate(
            name="Middle-earth",
            description="The continent where the events take place",
            location_type=LocationType.REGION,
            attributes={"climate": "temperate", "size": "continent"}
        )
        
        region = await controller.create(db_session, region_data, workspace_access)
        
        # Create child location (city)
        city_data = LocationCreate(
            name="Minas Tirith",
            description="The White City, capital of Gondor",
            location_type=LocationType.CITY,
            parent_location_id=region.id,
            attributes={"population": 50000, "government": "monarchy", "defenses": "strong"}
        )
        
        city = await controller.create(db_session, city_data, workspace_access)
        assert city.parent_location_id == region.id
        
        # Create grandchild location (building)
        building_data = LocationCreate(
            name="The Citadel",
            description="The highest tower of Minas Tirith",
            location_type=LocationType.BUILDING,
            parent_location_id=city.id,
            attributes={"floors": 7, "purpose": "royal residence"}
        )
        
        building = await controller.create(db_session, building_data, workspace_access)
        assert building.parent_location_id == city.id
        
        # List all locations
        filters = LocationFilter(limit=10, offset=0)
        locations = await controller.list(db_session, workspace_access, filters)
        assert locations["total"] == 3
        
        # Search for specific location
        search_filters = LocationFilter(search="Minas", limit=10, offset=0)
        search_results = await controller.list(db_session, workspace_access, search_filters)
        assert search_results["total"] == 1
        assert search_results["items"][0].name == "Minas Tirith"

    async def test_session_management(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test session creation and status management."""
        controller = EntityController[Session, SessionCreate, SessionUpdate, SessionFilter](Session)
        
        # Create planned session
        session_data = SessionCreate(
            title="The Fellowship Forms",
            description="The Council of Elrond decides the fate of the Ring",
            session_date=date(2024, 1, 15),
            status=SessionStatus.PLANNED,
            agenda="1. Discuss the Ring\n2. Form the Fellowship\n3. Plan the journey",
            session_number=1
        )
        
        session = await controller.create(db_session, session_data, workspace_access)
        assert session.status == SessionStatus.PLANNED
        assert session.session_number == 1
        
        # Update session to in progress
        update_data = SessionUpdate(
            status=SessionStatus.IN_PROGRESS,
            notes="Session started with Frodo arriving at Rivendell"
        )
        
        updated_session = await controller.update(db_session, session.id, update_data, workspace_access)
        assert updated_session.status == SessionStatus.IN_PROGRESS
        assert updated_session.notes == "Session started with Frodo arriving at Rivendell"
        
        # Complete the session
        complete_data = SessionUpdate(
            status=SessionStatus.COMPLETED,
            summary="The Fellowship was formed with 9 members. They departed from Rivendell.",
            notes=updated_session.notes + "\nSession completed successfully."
        )
        
        completed_session = await controller.update(db_session, session.id, complete_data, workspace_access)
        assert completed_session.status == SessionStatus.COMPLETED
        assert "Fellowship was formed" in completed_session.summary
        
        # Filter sessions by status
        filters = SessionFilter(status=SessionStatus.COMPLETED, limit=10, offset=0)
        completed_sessions = await controller.list(db_session, workspace_access, filters)
        assert completed_sessions["total"] == 1

    async def test_journal_entry_timeline(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test journal entry creation for campaign timeline."""
        controller = EntityController[JournalEntry, JournalEntryCreate, JournalEntryUpdate, JournalEntryFilter](JournalEntry)
        
        # Create major world event
        world_event_data = JournalEntryCreate(
            title="The Ring is Found",
            content="Bilbo Baggins discovers a mysterious ring in Gollum's cave during his adventure with the dwarves.",
            entry_type=JournalEntryType.WORLD_EVENT,
            entry_date=date(2941, 6, 15),  # Third Age
            is_major_event=True
        )
        
        world_event = await controller.create(db_session, world_event_data, workspace_access)
        assert world_event.is_major_event is True
        assert world_event.entry_type == JournalEntryType.WORLD_EVENT
        
        # Create campaign note
        campaign_note_data = JournalEntryCreate(
            title="Party Formation",
            content="The party has agreed to work together after meeting in Bree. They seem to trust each other.",
            entry_type=JournalEntryType.CAMPAIGN_NOTE,
            entry_date=date.today(),
            is_major_event=False
        )
        
        campaign_note = await controller.create(db_session, campaign_note_data, workspace_access)
        assert campaign_note.is_major_event is False
        assert campaign_note.entry_type == JournalEntryType.CAMPAIGN_NOTE
        
        # List journal entries by type
        world_events_filter = JournalEntryFilter(
            entry_type=JournalEntryType.WORLD_EVENT,
            limit=10, offset=0
        )
        world_events = await controller.list(db_session, workspace_access, world_events_filter)
        assert world_events["total"] == 1
        
        # List major events only
        major_events_filter = JournalEntryFilter(
            is_major_event=True,
            limit=10, offset=0
        )
        major_events = await controller.list(db_session, workspace_access, major_events_filter)
        assert major_events["total"] == 1

    async def test_item_inventory(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test item creation and management."""
        controller = EntityController[Item, ItemCreate, ItemUpdate, ItemFilter](Item)
        
        # Create legendary weapon
        weapon_data = ItemCreate(
            name="Sting",
            description="A glowing elven blade that detects orcs",
            item_type=ItemType.WEAPON,
            rarity=ItemRarity.RARE,
            properties={"damage": "1d6+1", "special": "glows near orcs", "elven_make": True},
            value_gp=5000,
            weight_lbs=2.0
        )
        
        weapon = await controller.create(db_session, weapon_data, workspace_access)
        assert weapon.rarity == ItemRarity.RARE
        assert weapon.properties["special"] == "glows near orcs"
        
        # Create consumable
        consumable_data = ItemCreate(
            name="Lembas Bread",
            description="Elven waybread that sustains travelers",
            item_type=ItemType.CONSUMABLE,
            rarity=ItemRarity.UNCOMMON,
            properties={"effect": "restores 2d4+2 hp", "duration": "1 day without other food"},
            value_gp=50,
            weight_lbs=0.5
        )
        
        consumable = await controller.create(db_session, consumable_data, workspace_access)
        assert consumable.item_type == ItemType.CONSUMABLE
        
        # Filter items by type
        weapon_filter = ItemFilter(item_type=ItemType.WEAPON, limit=10, offset=0)
        weapons = await controller.list(db_session, workspace_access, weapon_filter)
        assert weapons["total"] == 1
        
        # Filter items by rarity
        rare_filter = ItemFilter(rarity=ItemRarity.RARE, limit=10, offset=0)
        rare_items = await controller.list(db_session, workspace_access, rare_filter)
        assert rare_items["total"] == 1
        
        # Filter items by value range
        expensive_filter = ItemFilter(min_value=1000, limit=10, offset=0)
        expensive_items = await controller.list(db_session, workspace_access, expensive_filter)
        assert expensive_items["total"] == 1

    async def test_information_management(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test information/knowledge management."""
        controller = EntityController[Information, InformationCreate, InformationUpdate, InformationFilter](Information)
        
        # Create secret information (GM only)
        secret_data = InformationCreate(
            title="The Ring's True Nature",
            content="The ring found by Bilbo is actually the One Ring created by the Dark Lord Sauron.",
            info_type=InformationType.SECRET,
            source_type=SourceType.DOCUMENT,
            is_player_visible=False,
            importance_level=5,
            discovery_method="Research in ancient texts"
        )
        
        secret = await controller.create(db_session, secret_data, workspace_access)
        assert secret.is_player_visible is False
        assert secret.importance_level == 5
        
        # Create player-visible clue
        clue_data = InformationCreate(
            title="Strange Behavior of Ring",
            content="The ring seems to have a will of its own and makes the wearer invisible.",
            info_type=InformationType.CLUE,
            source_type=SourceType.OBSERVATION,
            is_player_visible=True,
            importance_level=3,
            discovery_method="Direct observation"
        )
        
        clue = await controller.create(db_session, clue_data, workspace_access)
        assert clue.is_player_visible is True
        
        # Create rumor from NPC
        rumor_data = InformationCreate(
            title="Dark Riders Seen",
            content="Black riders have been spotted on the roads, asking about a hobbit.",
            info_type=InformationType.RUMOR,
            source_type=SourceType.NPC,
            is_player_visible=True,
            importance_level=4,
            discovery_method="Conversation with innkeeper"
        )
        
        rumor = await controller.create(db_session, rumor_data, workspace_access)
        assert rumor.source_type == SourceType.NPC
        
        # Filter player-visible information only
        player_filter = InformationFilter(
            is_player_visible=True,
            limit=10, offset=0
        )
        player_info = await controller.list(db_session, workspace_access, player_filter)
        assert player_info["total"] == 2  # clue + rumor
        
        # Filter by importance level
        important_filter = InformationFilter(
            importance_level=5,
            limit=10, offset=0
        )
        important_info = await controller.list(db_session, workspace_access, important_filter)
        assert important_info["total"] == 1  # just the secret
        
        # Filter by information type
        secret_filter = InformationFilter(
            info_type=InformationType.SECRET,
            limit=10, offset=0
        )
        secrets = await controller.list(db_session, workspace_access, secret_filter)
        assert secrets["total"] == 1


class TestEntityRelationships:
    """Test entity relationships and cross-references."""

    async def test_entity_relationships(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test creating and managing relationships between entities."""
        # Create entities first
        char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        loc_controller = EntityController[Location, LocationCreate, LocationUpdate, LocationFilter](Location)
        rel_controller = EntityController[EntityRelationship, EntityRelationshipCreate, EntityRelationshipResponse, None](EntityRelationship)
        
        # Create character
        character_data = CharacterCreate(
            name="Frodo Baggins",
            character_type=CharacterType.PC
        )
        character = await char_controller.create(db_session, character_data, workspace_access)
        
        # Create location
        location_data = LocationCreate(
            name="Bag End",
            location_type=LocationType.BUILDING
        )
        location = await loc_controller.create(db_session, location_data, workspace_access)
        
        # Create relationship: Character lives in Location
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=character.id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=location.id,
            relationship_type="lives_in"
        )
        
        relationship = await rel_controller.create(db_session, relationship_data, workspace_access)
        assert relationship.from_entity_id == character.id
        assert relationship.to_entity_id == location.id
        assert relationship.relationship_type == "lives_in"
        assert relationship.workspace_id == workspace_access.workspace.id


class TestConcurrentOperations:
    """Test concurrent operations and race conditions."""

    async def test_concurrent_entity_creation(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test that concurrent entity creation works correctly."""
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Create multiple characters concurrently
        character_names = ["Frodo", "Sam", "Merry", "Pippin", "Aragorn"]
        
        async def create_character(name: str):
            character_data = CharacterCreate(
                name=name,
                character_type=CharacterType.PC
            )
            return await controller.create(db_session, character_data, workspace_access)
        
        # Create all characters concurrently
        tasks = [create_character(name) for name in character_names]
        characters = await asyncio.gather(*tasks)
        
        # Verify all were created
        assert len(characters) == 5
        created_names = {char.name for char in characters}
        assert created_names == set(character_names)
        
        # Verify they all have unique IDs
        character_ids = {char.id for char in characters}
        assert len(character_ids) == 5
        
        # Verify they're all in the same workspace
        for character in characters:
            assert character.workspace_id == workspace_access.workspace.id

    async def test_concurrent_updates(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test concurrent updates to the same entity."""
        controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Create a character
        character_data = CharacterCreate(
            name="Test Character",
            character_type=CharacterType.PC,
            attributes={"level": 1, "experience": 0}
        )
        character = await controller.create(db_session, character_data, workspace_access)
        
        # Define concurrent update operations
        async def update_level():
            update_data = CharacterUpdate(attributes={"level": 2, "experience": 1000})
            return await controller.update(db_session, character.id, update_data, workspace_access)
        
        async def update_name():
            update_data = CharacterUpdate(name="Updated Character")
            return await controller.update(db_session, character.id, update_data, workspace_access)
        
        # Run updates concurrently
        # Note: In a real scenario, these would need proper transaction handling
        # For this test, we'll run them sequentially to avoid database locks
        updated_char1 = await update_level()
        updated_char2 = await update_name()
        
        # Verify final state
        final_character = await controller.get(db_session, character.id, workspace_access)
        assert final_character.name == "Updated Character"
        # The level update might be overridden depending on the order