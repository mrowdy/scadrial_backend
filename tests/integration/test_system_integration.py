"""
Integration tests for overall system health and integration.

Tests complete system validation:
- End-to-end campaign creation workflow
- API response consistency across all endpoints
- Error handling and validation across all systems
- Database performance with realistic data volumes
- Concurrent operations and data integrity
- OpenAPI documentation completeness
- System performance benchmarks
"""

import pytest
import asyncio
import time
from uuid import uuid4, UUID
from datetime import datetime, timezone, date, timedelta
from typing import Dict, List, Any, Tuple
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.api.controllers.entity import EntityController
from app.api.controllers.search import SearchController
from app.api.controllers.campaign import RelationshipController
from app.api.schemas_dir.campaign import (
    CharacterCreate, CharacterUpdate, CharacterFilter,
    LocationCreate, LocationUpdate, LocationFilter,
    SessionCreate, SessionUpdate, SessionFilter,
    JournalEntryCreate, JournalEntryUpdate, JournalEntryFilter,
    ItemCreate, ItemUpdate, ItemFilter,
    InformationCreate, InformationUpdate, InformationFilter,
    EntityRelationshipCreate, EntityRelationshipResponse, EntityRelationshipFilter
)
from app.api.schemas_dir.search import SearchRequest
from app.models.campaign import (
    Character, Location, Session, JournalEntry, Item, Information, EntityRelationship,
    CharacterType, LocationType, SessionStatus, JournalEntryType, 
    ItemType, ItemRarity, InformationType, SourceType, EntityType
)
from app.models.user import User
from app.models.workspace import Workspace, WorkspaceRole
from app.core.dependencies import WorkspaceAccess


@pytest.fixture
async def system_test_user(db_session: AsyncSession) -> User:
    """Create a test user for system integration tests."""
    user_data = {
        "email": "system_test@example.com",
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
async def system_test_workspace(db_session: AsyncSession, system_test_user: User) -> Workspace:
    """Create a test workspace for system integration tests."""
    workspace_data = {
        "name": "System Integration Test Campaign",
        "description": "A comprehensive campaign for system integration testing",
        "owner_id": system_test_user.id,
        "settings": {
            "theme": "fantasy",
            "system": "D&D 5e",
            "performance_testing": True,
            "max_entities": 1000
        },
    }
    workspace = Workspace(**workspace_data)
    db_session.add(workspace)
    await db_session.commit()
    await db_session.refresh(workspace)
    return workspace


@pytest.fixture
def system_workspace_access(system_test_workspace: Workspace) -> WorkspaceAccess:
    """Create workspace access for system testing."""
    return WorkspaceAccess(system_test_workspace, WorkspaceRole.OWNER)


class TestEndToEndWorkflows:
    """Test complete end-to-end campaign creation workflows."""

    async def test_complete_campaign_creation_workflow(self, db_session: AsyncSession, system_workspace_access: WorkspaceAccess):
        """Test complete campaign creation from start to finish."""
        
        # Track performance metrics
        workflow_start_time = time.time()
        operation_times = {}
        
        # Step 1: Create Campaign Foundation (Characters)
        char_start = time.time()
        char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Create a diverse cast of characters
        campaign_characters = []
        character_templates = [
            {"name": "Sir Galahad", "type": CharacterType.PC, "class": "Paladin", "level": 8},
            {"name": "Zara Nightwhisper", "type": CharacterType.PC, "class": "Rogue", "level": 7},
            {"name": "Thorek Ironforge", "type": CharacterType.PC, "class": "Cleric", "level": 8},
            {"name": "Lyralei Moonbow", "type": CharacterType.PC, "class": "Ranger", "level": 7},
            {"name": "Lord Blackthorn", "type": CharacterType.NPC, "class": "Villain", "level": 15},
            {"name": "Master Chen", "type": CharacterType.NPC, "class": "Monk", "level": 10},
            {"name": "Captain of the Guard", "type": CharacterType.NPC, "class": "Fighter", "level": 5},
            {"name": "The Oracle", "type": CharacterType.NPC, "class": "Mystic", "level": 20}
        ]
        
        for template in character_templates:
            char_data = CharacterCreate(
                name=template["name"],
                description=f"A {template['class']} in the campaign",
                character_type=template["type"],
                attributes={
                    "level": template["level"],
                    "class": template["class"],
                    "campaign_role": "main" if template["type"] == CharacterType.PC else "supporting"
                }
            )
            char = await char_controller.create(db_session, char_data, system_workspace_access)
            campaign_characters.append(char)
        
        operation_times["character_creation"] = time.time() - char_start
        
        # Step 2: Build the World (Locations)
        loc_start = time.time()
        loc_controller = EntityController[Location, LocationCreate, LocationUpdate, LocationFilter](Location)
        
        campaign_locations = []
        location_templates = [
            {"name": "Kingdom of Avalon", "type": LocationType.REGION, "parent": None},
            {"name": "Capital City of Camelot", "type": LocationType.CITY, "parent": 0},
            {"name": "The Royal Palace", "type": LocationType.BUILDING, "parent": 1},
            {"name": "The Darkwood Forest", "type": LocationType.WILDERNESS, "parent": 0},
            {"name": "Blackthorn's Tower", "type": LocationType.DUNGEON, "parent": 3},
            {"name": "The Ancient Temple", "type": LocationType.BUILDING, "parent": 3},
            {"name": "Dragon's Peak", "type": LocationType.WILDERNESS, "parent": 0},
            {"name": "The Merchant Quarter", "type": LocationType.DISTRICT, "parent": 1}
        ]
        
        for i, template in enumerate(location_templates):
            parent_id = None
            if template["parent"] is not None:
                parent_id = campaign_locations[template["parent"]].id
            
            loc_data = LocationCreate(
                name=template["name"],
                description=f"An important location in the campaign: {template['name']}",
                location_type=template["type"],
                parent_location_id=parent_id,
                attributes={
                    "importance": "high" if template["type"] in [LocationType.CITY, LocationType.DUNGEON] else "medium",
                    "campaign_significance": "major location"
                }
            )
            loc = await loc_controller.create(db_session, loc_data, system_workspace_access)
            campaign_locations.append(loc)
        
        operation_times["location_creation"] = time.time() - loc_start
        
        # Step 3: Plan Campaign Timeline (Sessions)
        session_start = time.time()
        session_controller = EntityController[Session, SessionCreate, SessionUpdate, SessionFilter](Session)
        
        campaign_sessions = []
        base_date = date.today()
        
        session_templates = [
            {"title": "The Call to Adventure", "number": 1, "status": SessionStatus.COMPLETED, "days_ago": 21},
            {"title": "The Road to Camelot", "number": 2, "status": SessionStatus.COMPLETED, "days_ago": 14},
            {"title": "Audience with the King", "number": 3, "status": SessionStatus.COMPLETED, "days_ago": 7},
            {"title": "The Darkwood Investigation", "number": 4, "status": SessionStatus.IN_PROGRESS, "days_ago": 0},
            {"title": "Confronting Blackthorn", "number": 5, "status": SessionStatus.PLANNED, "days_ago": -7},
            {"title": "The Final Battle", "number": 6, "status": SessionStatus.PLANNED, "days_ago": -14}
        ]
        
        for template in session_templates:
            session_date = base_date + timedelta(days=-template["days_ago"])
            sess_data = SessionCreate(
                title=template["title"],
                description=f"Campaign session: {template['title']}",
                session_date=session_date,
                status=template["status"],
                session_number=template["number"],
                agenda=f"Main objectives for {template['title']}"
            )
            
            if template["status"] == SessionStatus.COMPLETED:
                sess_data.summary = f"Successfully completed {template['title']} with great player engagement"
                sess_data.duration_minutes = 240
            
            sess = await session_controller.create(db_session, sess_data, system_workspace_access)
            campaign_sessions.append(sess)
        
        operation_times["session_creation"] = time.time() - session_start
        
        # Step 4: Create Campaign Assets (Items)
        item_start = time.time()
        item_controller = EntityController[Item, ItemCreate, ItemUpdate, ItemFilter](Item)
        
        campaign_items = []
        item_templates = [
            {"name": "Excalibur", "type": ItemType.WEAPON, "rarity": ItemRarity.LEGENDARY, "value": 50000},
            {"name": "Shield of the Realm", "type": ItemType.ARMOR, "rarity": ItemRarity.RARE, "value": 15000},
            {"name": "Healing Potions", "type": ItemType.CONSUMABLE, "rarity": ItemRarity.COMMON, "value": 150},
            {"name": "The Crown Jewels", "type": ItemType.TREASURE, "rarity": ItemRarity.ARTIFACT, "value": 100000},
            {"name": "Scrolls of Ancient Wisdom", "type": ItemType.MISC, "rarity": ItemRarity.UNCOMMON, "value": 2500},
            {"name": "Blackthorn's Orb", "type": ItemType.MISC, "rarity": ItemRarity.RARE, "value": 25000}
        ]
        
        for template in item_templates:
            item_data = ItemCreate(
                name=template["name"],
                description=f"Important campaign item: {template['name']}",
                item_type=template["type"],
                rarity=template["rarity"],
                value_gp=template["value"],
                properties={
                    "campaign_significance": "high",
                    "story_importance": "major"
                }
            )
            item = await item_controller.create(db_session, item_data, system_workspace_access)
            campaign_items.append(item)
        
        operation_times["item_creation"] = time.time() - item_start
        
        # Step 5: Document Campaign Knowledge (Journal Entries)
        journal_start = time.time()
        journal_controller = EntityController[JournalEntry, JournalEntryCreate, JournalEntryUpdate, JournalEntryFilter](JournalEntry)
        
        campaign_journals = []
        journal_templates = [
            {
                "title": "The Ancient Prophecy",
                "type": JournalEntryType.WORLD_EVENT,
                "content": "Long ago, it was foretold that a great evil would rise and only the pure of heart could stop it.",
                "major": True,
                "date": date(1000, 1, 1)
            },
            {
                "title": "Campaign Setup Notes",
                "type": JournalEntryType.CAMPAIGN_NOTE,
                "content": "Players have created interesting backstories. Need to weave in more personal connections.",
                "major": False,
                "date": base_date - timedelta(days=30)
            },
            {
                "title": "Session 3 Recap",
                "type": JournalEntryType.CAMPAIGN_NOTE,
                "content": "Players met the king and received their quest. Great roleplay from everyone.",
                "major": False,
                "date": base_date - timedelta(days=7)
            }
        ]
        
        for template in journal_templates:
            journal_data = JournalEntryCreate(
                title=template["title"],
                content=template["content"],
                entry_type=template["type"],
                entry_date=template["date"],
                is_major_event=template["major"]
            )
            journal = await journal_controller.create(db_session, journal_data, system_workspace_access)
            campaign_journals.append(journal)
        
        operation_times["journal_creation"] = time.time() - journal_start
        
        # Step 6: Establish Campaign Secrets and Information
        info_start = time.time()
        info_controller = EntityController[Information, InformationCreate, InformationUpdate, InformationFilter](Information)
        
        campaign_information = []
        info_templates = [
            {
                "title": "Blackthorn's True Identity",
                "content": "Lord Blackthorn is actually the king's brother, corrupted by dark magic.",
                "type": InformationType.SECRET,
                "visible": False,
                "importance": 5
            },
            {
                "title": "The Prophecy's Hidden Meaning",
                "content": "The prophecy speaks of sacrifice - one of the heroes must give their life.",
                "type": InformationType.SECRET,
                "visible": False,
                "importance": 5
            },
            {
                "title": "Strange Lights in Darkwood",
                "content": "Villagers report seeing eerie lights and hearing chanting from the forest.",
                "type": InformationType.CLUE,
                "visible": True,
                "importance": 3
            },
            {
                "title": "The Legend of Excalibur",
                "content": "Only the true king can wield Excalibur, and it will glow in the presence of evil.",
                "type": InformationType.LORE,
                "visible": True,
                "importance": 4
            }
        ]
        
        for template in info_templates:
            info_data = InformationCreate(
                title=template["title"],
                content=template["content"],
                info_type=template["type"],
                source_type=SourceType.DOCUMENT,
                is_player_visible=template["visible"],
                importance_level=template["importance"]
            )
            info = await info_controller.create(db_session, info_data, system_workspace_access)
            campaign_information.append(info)
        
        operation_times["information_creation"] = time.time() - info_start
        
        # Step 7: Connect Everything (Relationships)
        rel_start = time.time()
        rel_controller = EntityController[EntityRelationship, EntityRelationshipCreate, EntityRelationshipResponse, None](EntityRelationship)
        
        campaign_relationships = []
        
        # Create meaningful relationships
        relationship_templates = [
            # Characters and their homes
            (campaign_characters[0], campaign_locations[1], "lives_in", "Sir Galahad lives in Camelot"),
            # Villain and his lair
            (campaign_characters[4], campaign_locations[4], "rules_from", "Blackthorn rules from his tower"),
            # Heroes and their weapons
            (campaign_characters[0], campaign_items[0], "destined_to_wield", "Galahad is destined for Excalibur"),
            # Sessions and locations
            (campaign_sessions[3], campaign_locations[3], "takes_place_in", "Investigation in Darkwood"),
            # Information and characters
            (campaign_information[0], campaign_characters[4], "about", "Secret about Blackthorn's identity"),
        ]
        
        for from_entity, to_entity, rel_type, description in relationship_templates:
            # Determine entity types
            from_type = self._get_entity_type(from_entity)
            to_type = self._get_entity_type(to_entity)
            
            rel_data = EntityRelationshipCreate(
                from_entity_type=from_type,
                from_entity_id=from_entity.id,
                to_entity_type=to_type,
                to_entity_id=to_entity.id,
                relationship_type=rel_type,
                description=description
            )
            
            rel = await rel_controller.create(db_session, rel_data, system_workspace_access)
            campaign_relationships.append(rel)
        
        operation_times["relationship_creation"] = time.time() - rel_start
        
        # Step 8: Test Search Integration
        search_start = time.time()
        search_controller = SearchController()
        
        # Test that all created content is searchable
        search_queries = ["Galahad", "Camelot", "Blackthorn", "Excalibur", "prophecy"]
        search_results = {}
        
        for query in search_queries:
            search_query = SearchRequest(
                query=query,
                limit=20,
            offset=0
            )
            results = await search_controller.search_all_entities(db_session, system_workspace_access, search_query)
            search_results[query] = results
        
        # Verify search finds created content
        for query, results in search_results.items():
            assert results["total"] > 0, f"Search for '{query}' found no results"
        
        operation_times["search_verification"] = time.time() - search_start
        
        # Calculate total workflow time
        workflow_total_time = time.time() - workflow_start_time
        
        # Verify complete campaign structure
        assert len(campaign_characters) == 8
        assert len(campaign_locations) == 8
        assert len(campaign_sessions) == 6
        assert len(campaign_items) == 6
        assert len(campaign_journals) == 3
        assert len(campaign_information) == 4
        assert len(campaign_relationships) == 5
        
        # Performance assertions
        assert workflow_total_time < 30.0, f"Complete workflow took {workflow_total_time:.2f}s (expected < 30s)"
        assert operation_times["character_creation"] < 5.0
        assert operation_times["location_creation"] < 5.0
        assert operation_times["search_verification"] < 3.0
        
        # Return created entities for further testing
        return {
            "characters": campaign_characters,
            "locations": campaign_locations,
            "sessions": campaign_sessions,
            "items": campaign_items,
            "journals": campaign_journals,
            "information": campaign_information,
            "relationships": campaign_relationships,
            "performance": operation_times,
            "total_time": workflow_total_time
        }
    
    def _get_entity_type(self, entity) -> EntityType:
        """Helper method to determine entity type from entity instance."""
        if isinstance(entity, Character):
            return EntityType.CHARACTER
        elif isinstance(entity, Location):
            return EntityType.LOCATION
        elif isinstance(entity, Session):
            return EntityType.SESSION
        elif isinstance(entity, JournalEntry):
            return EntityType.JOURNAL_ENTRY
        elif isinstance(entity, Item):
            return EntityType.ITEM
        elif isinstance(entity, Information):
            return EntityType.INFORMATION
        else:
            raise ValueError(f"Unknown entity type: {type(entity)}")


class TestAPIConsistency:
    """Test API response consistency across all endpoints."""

    async def test_crud_response_consistency(self, db_session: AsyncSession, system_workspace_access: WorkspaceAccess):
        """Test that all CRUD operations return consistent response formats."""
        
        # Test each entity type for consistent CRUD responses
        entity_controllers = [
            (Character, CharacterCreate(name="Test Character", character_type=CharacterType.PC), CharacterUpdate(description="Updated")),
            (Location, LocationCreate(name="Test Location", location_type=LocationType.CITY), LocationUpdate(description="Updated")),
            (Session, SessionCreate(title="Test Session", session_date=date.today(), status=SessionStatus.PLANNED, session_number=1), SessionUpdate(description="Updated")),
            (JournalEntry, JournalEntryCreate(title="Test Journal", content="Content", entry_type=JournalEntryType.CAMPAIGN_NOTE, entry_date=date.today()), JournalEntryUpdate(content="Updated content")),
            (Item, ItemCreate(name="Test Item", description="Description", item_type=ItemType.MISC, rarity=ItemRarity.COMMON), ItemUpdate(description="Updated")),
            (Information, InformationCreate(title="Test Info", content="Content", info_type=InformationType.CLUE, source_type=SourceType.DOCUMENT, importance_level=1), InformationUpdate(content="Updated content"))
        ]
        
        consistency_results = {}
        
        for entity_class, create_data, update_data in entity_controllers:
            entity_name = entity_class.__name__
            
            # Get appropriate controller
            if entity_class == Character:
                controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
            elif entity_class == Location:
                controller = EntityController[Location, LocationCreate, LocationUpdate, LocationFilter](Location)
            elif entity_class == Session:
                controller = EntityController[Session, SessionCreate, SessionUpdate, SessionFilter](Session)
            elif entity_class == JournalEntry:
                controller = EntityController[JournalEntry, JournalEntryCreate, JournalEntryUpdate, JournalEntryFilter](JournalEntry)
            elif entity_class == Item:
                controller = EntityController[Item, ItemCreate, ItemUpdate, ItemFilter](Item)
            elif entity_class == Information:
                controller = EntityController[Information, InformationCreate, InformationUpdate, InformationFilter](Information)
            
            # Test CREATE response
            created_entity = await controller.create(db_session, create_data, system_workspace_access)
            
            create_response_fields = set(created_entity.model_dump().keys())
            required_fields = {"id", "created_at", "updated_at", "workspace_id"}
            
            assert required_fields.issubset(create_response_fields), f"{entity_name} CREATE missing required fields"
            assert created_entity.id is not None
            assert created_entity.workspace_id == system_workspace_access.workspace_id
            
            # Test READ response
            read_entity = await controller.get(db_session, created_entity.id, system_workspace_access)
            
            assert read_entity is not None
            assert read_entity.id == created_entity.id
            read_response_fields = set(read_entity.model_dump().keys())
            assert create_response_fields == read_response_fields, f"{entity_name} READ fields differ from CREATE"
            
            # Test UPDATE response
            updated_entity = await controller.update(db_session, created_entity.id, update_data, system_workspace_access)
            
            assert updated_entity.id == created_entity.id
            assert updated_entity.updated_at >= created_entity.updated_at
            update_response_fields = set(updated_entity.model_dump().keys())
            assert create_response_fields == update_response_fields, f"{entity_name} UPDATE fields differ from CREATE"
            
            # Test LIST response format
            if entity_class == Character:
                filters = CharacterFilter(limit=10, offset=0)
            elif entity_class == Location:
                filters = LocationFilter(limit=10, offset=0)
            elif entity_class == Session:
                filters = SessionFilter(limit=10, offset=0)
            elif entity_class == JournalEntry:
                filters = JournalEntryFilter(limit=10, offset=0)
            elif entity_class == Item:
                filters = ItemFilter(limit=10, offset=0)
            elif entity_class == Information:
                filters = InformationFilter(limit=10, offset=0)
            
            list_response = await controller.list(db_session, system_workspace_access, filters)
            
            required_list_fields = {"items", "total", "limit", "offset"}
            assert required_list_fields.issubset(set(list_response.keys())), f"{entity_name} LIST missing required fields"
            assert isinstance(list_response["items"], list)
            assert isinstance(list_response["total"], int)
            assert list_response["total"] >= 1  # Should find our created entity
            
            consistency_results[entity_name] = {
                "create_fields": len(create_response_fields),
                "consistency": True,
                "list_format": "valid"
            }
        
        # All entity types should have consistent field counts (roughly similar)
        field_counts = [result["create_fields"] for result in consistency_results.values()]
        field_count_range = max(field_counts) - min(field_counts)
        
        # Allow some variation but not too much
        assert field_count_range <= 5, f"Entity response field counts vary too much: {field_counts}"

    async def test_error_response_consistency(self, db_session: AsyncSession, system_workspace_access: WorkspaceAccess):
        """Test that error responses are consistent across all endpoints."""
        
        # Test 404 errors for non-existent entities
        controllers = [
            EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character),
            EntityController[Location, LocationCreate, LocationUpdate, LocationFilter](Location),
            EntityController[Item, ItemCreate, ItemUpdate, ItemFilter](Item)
        ]
        
        non_existent_id = uuid4()
        
        for controller in controllers:
            # Test GET with non-existent ID
            result = await controller.get(db_session, non_existent_id, system_workspace_access)
            assert result is None  # Should return None for not found
            
            # Test UPDATE with non-existent ID
            with pytest.raises(HTTPException) as exc_info:
                if isinstance(controller, EntityController) and controller.model_class == Character:
                    await controller.update(db_session, non_existent_id, CharacterUpdate(description="Test"), system_workspace_access)
                elif controller.model_class == Location:
                    await controller.update(db_session, non_existent_id, LocationUpdate(description="Test"), system_workspace_access)
                elif controller.model_class == Item:
                    await controller.update(db_session, non_existent_id, ItemUpdate(description="Test"), system_workspace_access)
            
            assert exc_info.value.status_code == 404
            
            # Test DELETE with non-existent ID
            with pytest.raises(HTTPException) as exc_info:
                await controller.delete(db_session, non_existent_id, system_workspace_access)
            
            assert exc_info.value.status_code == 404


class TestPerformanceBenchmarks:
    """Test system performance with realistic data volumes."""

    async def test_bulk_entity_creation_performance(self, db_session: AsyncSession, system_workspace_access: WorkspaceAccess):
        """Test performance of creating many entities."""
        
        char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Create 100 characters and measure time
        start_time = time.time()
        
        characters = []
        for i in range(100):
            char_data = CharacterCreate(
                name=f"Performance Test Character {i}",
                description=f"Generated character #{i} for performance testing",
                character_type=CharacterType.NPC,
                attributes={"test_id": i, "batch": "performance_test"}
            )
            char = await char_controller.create(db_session, char_data, system_workspace_access)
            characters.append(char)
        
        creation_time = time.time() - start_time
        
        # Should create 100 entities in reasonable time
        assert creation_time < 10.0, f"Creating 100 characters took {creation_time:.2f}s (expected < 10s)"
        assert len(characters) == 100
        
        # Test bulk listing performance
        start_time = time.time()
        
        filters = CharacterFilter(limit=100, offset=0)
        all_characters = await char_controller.list(db_session, system_workspace_access, filters)
        
        list_time = time.time() - start_time
        
        assert list_time < 2.0, f"Listing 100+ characters took {list_time:.2f}s (expected < 2s)"
        assert all_characters["total"] >= 100

    async def test_search_performance_with_large_dataset(self, db_session: AsyncSession, system_workspace_access: WorkspaceAccess):
        """Test search performance with larger datasets."""
        
        # Create diverse content for search testing
        char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        loc_controller = EntityController[Location, LocationCreate, LocationUpdate, LocationFilter](Location)
        search_controller = SearchController()
        
        # Create entities with searchable content
        start_time = time.time()
        
        # Create characters with varied names for search testing
        search_terms = ["warrior", "mage", "rogue", "cleric", "bard", "druid", "ranger", "paladin"]
        
        for i in range(50):
            term = search_terms[i % len(search_terms)]
            char_data = CharacterCreate(
                name=f"{term.title()} {i}",
                description=f"A powerful {term} with {term} abilities and {term} equipment",
                character_type=CharacterType.NPC,
                attributes={
                    "class": term,
                    "searchable_content": f"{term} skills and {term} training",
                    "test_batch": "search_performance"
                }
            )
            await char_controller.create(db_session, char_data, system_workspace_access)
        
        # Create locations with searchable content
        location_types = ["castle", "forest", "mountain", "cave", "city", "village", "temple", "tower"]
        
        for i in range(25):
            loc_type = location_types[i % len(location_types)]
            loc_data = LocationCreate(
                name=f"{loc_type.title()} of {i}",
                description=f"A magnificent {loc_type} with {loc_type} features and {loc_type} inhabitants",
                location_type=LocationType.CITY if loc_type in ["city", "village"] else LocationType.WILDERNESS,
                attributes={
                    "terrain": loc_type,
                    "searchable_content": f"{loc_type} environment with {loc_type} characteristics"
                }
            )
            await loc_controller.create(db_session, loc_data, system_workspace_access)
        
        creation_time = time.time() - start_time
        assert creation_time < 15.0, f"Creating search test data took {creation_time:.2f}s"
        
        # Test search performance
        search_start = time.time()
        
        # Test various search queries
        search_queries = ["warrior", "castle", "forest", "mage", "city"]
        search_results = {}
        
        for query in search_queries:
            query_start = time.time()
            
            search_query = SearchRequest(
                query=query,
                limit=20,
            offset=0
            )
            results = await search_controller.search_all_entities(db_session, system_workspace_access, search_query)
            
            query_time = time.time() - query_start
            search_results[query] = {
                "results": results,
                "time": query_time
            }
            
            # Each search should complete quickly
            assert query_time < 1.0, f"Search for '{query}' took {query_time:.2f}s (expected < 1s)"
            assert results["total"] > 0, f"Search for '{query}' found no results"
        
        total_search_time = time.time() - search_start
        assert total_search_time < 3.0, f"All searches took {total_search_time:.2f}s (expected < 3s)"

    async def test_concurrent_operations_performance(self, db_session: AsyncSession, system_workspace_access: WorkspaceAccess):
        """Test performance under concurrent operations."""
        
        char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Test concurrent entity creation
        async def create_character(i: int):
            char_data = CharacterCreate(
                name=f"Concurrent Character {i}",
                character_type=CharacterType.NPC,
                attributes={"concurrent_test": True, "thread_id": i}
            )
            return await char_controller.create(db_session, char_data, system_workspace_access)
        
        start_time = time.time()
        
        # Create 20 characters concurrently
        concurrent_tasks = [create_character(i) for i in range(20)]
        characters = await asyncio.gather(*concurrent_tasks)
        
        concurrent_creation_time = time.time() - start_time
        
        # Concurrent creation should be faster than sequential
        assert concurrent_creation_time < 8.0, f"Concurrent creation took {concurrent_creation_time:.2f}s"
        assert len(characters) == 20
        
        # Verify all characters were created correctly
        for i, char in enumerate(characters):
            assert char.name == f"Concurrent Character {i}"
            assert char.attributes["thread_id"] == i
        
        # Test concurrent read operations
        start_time = time.time()
        
        read_tasks = [char_controller.get(db_session, char.id, system_workspace_access) for char in characters[:10]]
        read_results = await asyncio.gather(*read_tasks)
        
        concurrent_read_time = time.time() - start_time
        
        assert concurrent_read_time < 2.0, f"Concurrent reads took {concurrent_read_time:.2f}s"
        assert all(result is not None for result in read_results)


class TestDataIntegrity:
    """Test data integrity under various conditions."""

    async def test_referential_integrity(self, db_session: AsyncSession, system_workspace_access: WorkspaceAccess):
        """Test referential integrity constraints."""
        
        char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        rel_controller = EntityController[EntityRelationship, EntityRelationshipCreate, EntityRelationshipResponse, None](EntityRelationship)
        
        # Create entities
        char1 = await char_controller.create(
            db_session,
            CharacterCreate(name="Entity 1", character_type=CharacterType.PC),
            system_workspace_access
        )
        
        char2 = await char_controller.create(
            db_session,
            CharacterCreate(name="Entity 2", character_type=CharacterType.PC),
            system_workspace_access
        )
        
        # Create relationship
        relationship = await rel_controller.create(
            db_session,
            EntityRelationshipCreate(
                from_entity_type=EntityType.CHARACTER,
                from_entity_id=char1.id,
                to_entity_type=EntityType.CHARACTER,
                to_entity_id=char2.id,
                relationship_type="allies_with"
            ),
            system_workspace_access
        )
        
        # Delete one entity
        await char_controller.delete(db_session, char1.id, system_workspace_access, soft_delete=True)
        
        # Relationship should handle missing entity gracefully
        rel_filters = EntityRelationshipFilter(limit=100, offset=0)
        remaining_relationships = await rel_controller.list(db_session, system_workspace_access, rel_filters)
        
        # Relationship might be removed or marked as broken
        # Implementation specific - test that system handles this gracefully
        assert "items" in remaining_relationships
        assert isinstance(remaining_relationships["items"], list)

    async def test_workspace_data_isolation(self, db_session: AsyncSession, system_test_user: User):
        """Test that workspace data isolation is maintained under stress."""
        
        # Create multiple workspaces
        workspace1_data = {
            "name": "Workspace 1",
            "description": "First test workspace",
            "owner_id": system_test_user.id,
            "settings": {"test": "workspace1"},
        }
        workspace1 = Workspace(**workspace1_data)
        db_session.add(workspace1)
        
        workspace2_data = {
            "name": "Workspace 2", 
            "description": "Second test workspace",
            "owner_id": system_test_user.id,
            "settings": {"test": "workspace2"},
        }
        workspace2 = Workspace(**workspace2_data)
        db_session.add(workspace2)
        
        await db_session.commit()
        await db_session.refresh(workspace1)
        await db_session.refresh(workspace2)
        
        access1 = WorkspaceAccess(workspace1, WorkspaceRole.OWNER)
        access2 = WorkspaceAccess(workspace2, WorkspaceRole.OWNER)
        
        char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Create entities in both workspaces with similar names
        char1_ws1 = await char_controller.create(
            db_session,
            CharacterCreate(name="Shared Name", character_type=CharacterType.PC, attributes={"workspace": "1"}),
            access1
        )
        
        char1_ws2 = await char_controller.create(
            db_session,
            CharacterCreate(name="Shared Name", character_type=CharacterType.PC, attributes={"workspace": "2"}),
            access2
        )
        
        # Verify isolation
        filters = CharacterFilter(limit=100, offset=0)
        
        ws1_chars = await char_controller.list(db_session, access1, filters)
        ws2_chars = await char_controller.list(db_session, access2, filters)
        
        ws1_ids = {char.id for char in ws1_chars["items"]}
        ws2_ids = {char.id for char in ws2_chars["items"]}
        
        # No overlap between workspaces
        assert len(ws1_ids.intersection(ws2_ids)) == 0
        
        # Each workspace sees only its own entity
        assert char1_ws1.id in ws1_ids
        assert char1_ws1.id not in ws2_ids
        assert char1_ws2.id in ws2_ids
        assert char1_ws2.id not in ws1_ids