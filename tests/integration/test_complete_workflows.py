"""
Integration tests for complete entity workflows.

Tests end-to-end workflows across all entity types, validating:
- Complete CRUD lifecycle for all entities
- Entity-specific features and attributes
- Dependency ordering and relationships
- Audit trails and timestamps
- Entity restoration from soft delete
"""

import pytest
import asyncio
from uuid import uuid4, UUID
from datetime import datetime, timezone, date, timedelta
from typing import Dict, List, Any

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
        "email": "workflow_test@example.com",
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
        "name": "Complete Workflow Test Campaign",
        "description": "A comprehensive test campaign for workflow validation",
        "owner_id": user.id,
        "settings": {"theme": "dark", "timezone": "UTC", "system": "D&D 5e"},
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


class TestCompleteEntityWorkflows:
    """Test complete workflows for all entity types."""

    async def test_complete_campaign_creation_workflow(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test complete campaign creation in logical dependency order."""
        
        # Track created entities for cleanup and verification
        created_entity_data = {}  # Store entity data as dictionaries to avoid SQLAlchemy issues
        
        # Step 1: Create Characters (Player Characters and NPCs)
        char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Create Player Characters
        pc_data = [
            CharacterCreate(
                name="Thorin Oakenshield",
                description="Leader of the Company of Dwarfs, rightful King under the Mountain",
                character_type=CharacterType.PC,
                attributes={
                    "level": 8,
                    "class": "Fighter/Noble",
                    "race": "Dwarf",
                    "background": "Noble",
                    "alignment": "Lawful Good",
                    "strength": 16,
                    "constitution": 14,
                    "charisma": 15
                }
            ),
            CharacterCreate(
                name="Bilbo Baggins",
                description="A hobbit burglar on an unexpected journey",
                character_type=CharacterType.PC,
                attributes={
                    "level": 4,
                    "class": "Rogue",
                    "race": "Hobbit",
                    "background": "Entertainer",
                    "alignment": "Neutral Good",
                    "dexterity": 16,
                    "wisdom": 13,
                    "luck": 18
                }
            )
        ]
        
        pcs = []
        for pc_data_item in pc_data:
            pc = await char_controller.create(db_session, pc_data_item, workspace_access)
            pcs.append(pc)
            # Store entity data immediately to avoid lazy loading
            created_entity_data[f'character_{pc.id}'] = {
                'id': pc.id,
                'workspace_id': pc.workspace_id,
                'created_at': pc.created_at,
                'updated_at': pc.updated_at,
                'type': 'character'
            }
            assert pc.id is not None
            assert pc.workspace_id == workspace_access.workspace_id
            assert pc.created_at is not None
            assert pc.updated_at is not None
        
        # Create NPCs
        npc_data = [
            CharacterCreate(
                name="Smaug the Mighty",
                description="A fearsome dragon who has claimed the Lonely Mountain as his lair",
                character_type=CharacterType.NPC,
                attributes={
                    "challenge_rating": 23,
                    "creature_type": "Dragon",
                    "size": "Gargantuan",
                    "armor_class": 22,
                    "hit_points": 676,
                    "legendary_actions": 3,
                    "breath_weapon": "Fire"
                }
            ),
            CharacterCreate(
                name="Gandalf the Grey",
                description="A wise wizard who guides the company",
                character_type=CharacterType.NPC,
                attributes={
                    "level": 20,
                    "class": "Wizard",
                    "race": "Maia",
                    "school": "All",
                    "wisdom": 20,
                    "intelligence": 20,
                    "staff": "Staff of Power"
                }
            )
        ]
        
        for npc_data_item in npc_data:
            npc = await char_controller.create(db_session, npc_data_item, workspace_access)
            pcs.append(npc)
            # Store entity data immediately to avoid lazy loading
            created_entity_data[f'character_{npc.id}'] = {
                'id': npc.id,
                'workspace_id': npc.workspace_id,
                'created_at': npc.created_at,
                'updated_at': npc.updated_at,
                'type': 'character'
            }
        
        # Step 2: Create Location Hierarchy
        loc_controller = EntityController[Location, LocationCreate, LocationUpdate, LocationFilter](Location)
        
        # Create region
        region_data = LocationCreate(
            name="Rhovanion",
            description="The eastern region of Middle-earth, including Mirkwood and the Lonely Mountain",
            location_type=LocationType.REGION,
            attributes={
                "climate": "temperate",
                "terrain": ["forest", "mountain", "plain"],
                "size": "region",
                "population": 50000,
                "government": "various kingdoms"
            }
        )
        
        region = await loc_controller.create(db_session, region_data, workspace_access)
        assert region.parent_location_id is None
        region_id = region.id  # Store ID while session is active
        # Store entity data immediately to avoid lazy loading
        created_entity_data[f'location_{region.id}'] = {
            'id': region.id,
            'workspace_id': region.workspace_id,
            'created_at': region.created_at,
            'updated_at': region.updated_at,
            'type': 'location',
            'parent_location_id': region.parent_location_id
        }
        
        # Create mountain (child of region)
        mountain_data = LocationCreate(
            name="The Lonely Mountain (Erebor)",
            description="The ancestral home of the dwarfs, now occupied by Smaug",
            location_type=LocationType.DUNGEON,
            parent_location_id=region_id,
            attributes={
                "elevation": 4000,
                "difficulty": "Deadly",
                "treasure": "Arkenstone and vast hoard",
                "current_occupant": "Smaug",
                "former_rulers": "Dwarfs of Erebor"
            }
        )
        
        mountain = await loc_controller.create(db_session, mountain_data, workspace_access)
        assert mountain.parent_location_id == region_id
        # Store entity data immediately to avoid lazy loading
        created_entity_data[f'location_{mountain.id}'] = {
            'id': mountain.id,
            'workspace_id': mountain.workspace_id,
            'created_at': mountain.created_at,
            'updated_at': mountain.updated_at,
            'type': 'location',
            'parent_location_id': mountain.parent_location_id
        }
        
        # Create town (child of region)
        town_data = LocationCreate(
            name="Lake-town (Esgaroth)",
            description="A trading town built on the Long Lake",
            location_type=LocationType.CITY,
            parent_location_id=region_id,
            attributes={
                "population": 8000,
                "government": "Master and council",
                "economy": "fishing and trade",
                "defenses": "wooden walls",
                "relationship_erebor": "trade partners"
            }
        )
        
        town = await loc_controller.create(db_session, town_data, workspace_access)
        # Store entity data immediately to avoid lazy loading
        created_entity_data[f'location_{town.id}'] = {
            'id': town.id,
            'workspace_id': town.workspace_id,
            'created_at': town.created_at,
            'updated_at': town.updated_at,
            'type': 'location',
            'parent_location_id': town.parent_location_id
        }
        
        # Step 3: Create Sessions (Campaign Timeline)
        session_controller = EntityController[Session, SessionCreate, SessionUpdate, SessionFilter](Session)
        
        session_data = [
            SessionCreate(
                title="An Unexpected Party",
                description="Gandalf arrives at Bag End and brings thirteen dwarfs for dinner",
                session_date=date.today() - timedelta(days=30),
                status=SessionStatus.COMPLETED,
                session_number=1,
                agenda="1. Gandalf's arrival\n2. The dwarfs arrive\n3. The quest is proposed\n4. Bilbo reluctantly agrees",
                summary="Bilbo Baggins reluctantly agrees to join Thorin and Company as their burglar",
                notes="Players seemed engaged. Good roleplay between Bilbo and Thorin.",
                duration_minutes=240
            ),
            SessionCreate(
                title="Roast Mutton",
                description="The company encounters trolls on their journey",
                session_date=date.today() - timedelta(days=23),
                status=SessionStatus.COMPLETED,
                session_number=2,
                agenda="1. Journey begins\n2. Troll encounter\n3. Rescue by Gandalf\n4. Find troll hoard",
                summary="The company is captured by trolls but saved by Gandalf's wit",
                notes="Combat was challenging but fair. Players enjoyed the puzzle aspect.",
                duration_minutes=180
            ),
            SessionCreate(
                title="The Desolation of Smaug",
                description="The company finally reaches the Lonely Mountain",
                session_date=date.today() + timedelta(days=7),
                status=SessionStatus.PLANNED,
                session_number=8,
                agenda="1. Approach the mountain\n2. Find the secret door\n3. Bilbo enters alone\n4. Confront Smaug",
                notes="Prep: Review Smaug's stats and tactics. Prepare environmental hazards."
            )
        ]
        
        for session_data_item in session_data:
            session = await session_controller.create(db_session, session_data_item, workspace_access)
            # Store entity data immediately to avoid lazy loading
            created_entity_data[f'session_{session.id}'] = {
                'id': session.id,
                'workspace_id': session.workspace_id,
                'created_at': session.created_at,
                'updated_at': session.updated_at,
                'type': 'session'
            }
            assert session.workspace_id == workspace_access.workspace_id
        
        # Step 4: Create Items (Equipment and Treasure)
        item_controller = EntityController[Item, ItemCreate, ItemUpdate, ItemFilter](Item)
        
        item_data = [
            ItemCreate(
                name="Sting",
                description="Bilbo's elven blade that glows blue when orcs are near",
                item_type=ItemType.WEAPON,
                rarity=ItemRarity.RARE,
                properties={
                    "damage": "1d6+1 piercing",
                    "properties": ["finesse", "light"],
                    "special": "glows blue within 120 feet of orcs",
                    "craftsmanship": "elven",
                    "history": "found in troll hoard"
                },
                value_gp=5000,
                weight_lbs=2.0
            ),
            ItemCreate(
                name="Mithril Shirt",
                description="A shirt of mithril mail, light as silk but hard as dragon scales",
                item_type=ItemType.ARMOR,
                rarity=ItemRarity.LEGENDARY,
                properties={
                    "armor_class": "11 + Dex modifier",
                    "properties": ["light armor"],
                    "special": "resistance to all damage",
                    "material": "mithril",
                    "weight": "negligible"
                },
                value_gp=50000,
                weight_lbs=1.0
            ),
            ItemCreate(
                name="Barrel of Healing Potions",
                description="Emergency healing supplies for the journey",
                item_type=ItemType.CONSUMABLE,
                rarity=ItemRarity.COMMON,
                properties={
                    "quantity": 12,
                    "effect": "2d4+2 healing per potion",
                    "duration": "instantaneous",
                    "usage": "action to drink"
                },
                value_gp=600,
                weight_lbs=24.0
            ),
            ItemCreate(
                name="The Arkenstone",
                description="The Heart of the Mountain, a magnificent white gem",
                item_type=ItemType.TREASURE,
                rarity=ItemRarity.ARTIFACT,
                properties={
                    "significance": "symbol of kingship",
                    "power": "unknown magical properties",
                    "appearance": "brilliant white light",
                    "cultural_value": "priceless to dwarfs",
                    "location": "Smaug's hoard"
                },
                value_gp=1000000,
                weight_lbs=5.0
            )
        ]
        
        for item_data_item in item_data:
            item = await item_controller.create(db_session, item_data_item, workspace_access)
            # Store entity data immediately to avoid lazy loading
            created_entity_data[f'item_{item.id}'] = {
                'id': item.id,
                'workspace_id': item.workspace_id,
                'created_at': item.created_at,
                'updated_at': item.updated_at,
                'type': 'item'
            }
        
        # Step 5: Create Journal Entries (Campaign Timeline and Events)
        journal_controller = EntityController[JournalEntry, JournalEntryCreate, JournalEntryUpdate, JournalEntryFilter](JournalEntry)
        
        journal_data = [
            JournalEntryCreate(
                title="The Desolation of Smaug - Historical Event",
                content="Smaug the Chiefest and Greatest of Calamities descended upon the Lonely Mountain and the town of Dale, destroying both and claiming the vast treasure hoard of the Dwarfs of Erebor. This marked the beginning of the desolation of the region.",
                entry_type=JournalEntryType.WORLD_EVENT,
                entry_date=date(2770, 1, 1),  # 171 years before current events
                is_major_event=True,
                metadata={
                    "impact": "regional devastation",
                    "casualties": "thousands",
                    "economic_impact": "trade routes disrupted",
                    "political_impact": "dwarfs scattered"
                }
            ),
            JournalEntryCreate(
                title="Session 1 Recap - An Unexpected Party",
                content="Gandalf arrived at Bag End and convinced Bilbo to join the quest. The thirteen dwarfs led by Thorin Oakenshield seek to reclaim their homeland. Bilbo signed the contract and agreed to serve as burglar for a 1/14th share of the treasure.",
                entry_type=JournalEntryType.CAMPAIGN_NOTE,
                entry_date=date.today() - timedelta(days=30),
                is_major_event=False,
                metadata={
                    "session_number": 1,
                    "player_decisions": ["Bilbo joined the quest", "Contract signed"],
                    "new_locations": ["Bag End"],
                    "new_characters": ["Company of Dwarfs"]
                }
            ),
            JournalEntryCreate(
                title="Campaign Notes - Player Dynamics",
                content="The players are developing interesting character dynamics. Thorin's player is doing excellent roleplay showing the character's pride and determination. Bilbo's player is growing into the reluctant hero role nicely. The group seems to be bonding well.",
                entry_type=JournalEntryType.CAMPAIGN_NOTE,
                entry_date=date.today() - timedelta(days=20),
                is_major_event=False,
                metadata={
                    "dm_observations": ["good roleplay", "character development", "group cohesion"],
                    "areas_to_develop": ["combat tactics", "more individual moments"],
                    "next_session_prep": ["troll encounter", "environmental challenges"]
                }
            )
        ]
        
        for journal_data_item in journal_data:
            journal = await journal_controller.create(db_session, journal_data_item, workspace_access)
            # Store entity data immediately to avoid lazy loading
            created_entity_data[f'journal_{journal.id}'] = {
                'id': journal.id,
                'workspace_id': journal.workspace_id,
                'created_at': journal.created_at,
                'updated_at': journal.updated_at,
                'type': 'journal'
            }
        
        # Step 6: Create Information (Secrets, Clues, and Knowledge)
        info_controller = EntityController[Information, InformationCreate, InformationUpdate, InformationFilter](Information)
        
        info_data = [
            InformationCreate(
                title="Smaug's Weakness - The Missing Scale",
                content="Smaug has a gap in his armor where a scale is missing on his left breast, directly over his heart. This is his only vulnerable spot. Only the thrush knows this secret, having overheard it from the ravens.",
                info_type=InformationType.SECRET,
                source_type=SourceType.DOCUMENT,
                is_player_visible=False,
                importance_level=5,
                discovery_method="Ancient dwarven texts, confirmed by thrush",
                metadata={
                    "reveals": "dragon's vulnerability",
                    "known_by": ["ancient texts", "thrush", "ravens"],
                    "tactical_value": "critical for dragon encounter"
                }
            ),
            InformationCreate(
                title="Strange Lights from the Mountain",
                content="The people of Lake-town have reported seeing strange lights and smoke from the Lonely Mountain, particularly at night. Some say they've heard the dragon stirring more frequently.",
                info_type=InformationType.CLUE,
                source_type=SourceType.OBSERVATION,
                is_player_visible=True,
                importance_level=3,
                discovery_method="Reports from Lake-town residents",
                metadata={
                    "visibility": "player accessible",
                    "investigation_potential": "high",
                    "foreshadowing": "dragon encounter"
                }
            ),
            InformationCreate(
                title="The Prophecy of Durin's Day",
                content="When the last moon of Autumn and the first sun of Winter appear in the sky together, the keyhole to the secret door will be revealed. This happens only once every few years.",
                info_type=InformationType.LORE,
                source_type=SourceType.NPC,
                is_player_visible=True,
                importance_level=4,
                discovery_method="Dwarven lore passed down through generations",
                metadata={
                    "timing": "seasonal event",
                    "practical_value": "access to mountain",
                    "cultural_significance": "dwarven prophecy"
                }
            ),
            InformationCreate(
                title="Rumors of the Dragon's Death",
                content="Some whispered rumors in Lake-town suggest that Smaug might be dead, as no one has seen him for months. However, wise folk warn that dragons can sleep for years and still be very much alive.",
                info_type=InformationType.RUMOR,
                source_type=SourceType.NPC,
                is_player_visible=True,
                importance_level=2,
                discovery_method="Conversations in Lake-town taverns",
                metadata={
                    "reliability": "low",
                    "source_credibility": "tavern gossip",
                    "potential_danger": "false hope"
                }
            )
        ]
        
        for info_data_item in info_data:
            info = await info_controller.create(db_session, info_data_item, workspace_access)
            # Store entity data immediately to avoid lazy loading
            created_entity_data[f'information_{info.id}'] = {
                'id': info.id,
                'workspace_id': info.workspace_id,
                'created_at': info.created_at,
                'updated_at': info.updated_at,
                'type': 'information'
            }
        
        # Step 7: Validate Complete Campaign Structure
        # Verify all entities were created successfully by counting stored data
        character_count = sum(1 for k in created_entity_data.keys() if k.startswith('character_'))
        location_count = sum(1 for k in created_entity_data.keys() if k.startswith('location_'))
        session_count = sum(1 for k in created_entity_data.keys() if k.startswith('session_'))
        item_count = sum(1 for k in created_entity_data.keys() if k.startswith('item_'))
        journal_count = sum(1 for k in created_entity_data.keys() if k.startswith('journal_'))
        info_count = sum(1 for k in created_entity_data.keys() if k.startswith('information_'))
        
        assert character_count == 4  # 2 PCs + 2 NPCs
        assert location_count == 3   # region + mountain + town
        assert session_count == 3    # 2 completed + 1 planned
        assert item_count == 4       # weapon + armor + consumable + treasure
        assert journal_count == 3    # world event + session recap + campaign note
        assert info_count == 4       # secret + clue + lore + rumor
        
        # Verify workspace consistency using stored entity data
        workspace_id = workspace_access.workspace_id
        for entity_key, entity_data in created_entity_data.items():
            assert entity_data.get('workspace_id') == workspace_id
            assert entity_data.get('created_at') is not None
            assert entity_data.get('updated_at') is not None
            assert entity_data.get('id') is not None
        
        # Verify location hierarchy using stored region_id
        location_entities = [(k, v) for k, v in created_entity_data.items() if k.startswith('location_')]
        region_data = next((v for k, v in location_entities if v.get('parent_location_id') is None), None)
        mountain_data = next((v for k, v in location_entities if v.get('parent_location_id') == region_id), None)
        town_data = next((v for k, v in location_entities if v.get('parent_location_id') == region_id and v.get('id') != mountain_data.get('id')), None)
        
        assert region_data is not None
        assert mountain_data is not None
        assert town_data is not None
        assert mountain_data.get('parent_location_id') == region_id
        assert town_data.get('parent_location_id') == region_id

    async def test_entity_soft_delete_and_restore_workflow(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test soft delete and restore workflow for all entity types."""
        
        # Create one entity of each type
        entities_to_test = []
        
        # Character
        char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        character = await char_controller.create(
            db_session,
            CharacterCreate(name="Test Character", character_type=CharacterType.PC),
            workspace_access
        )
        entities_to_test.append(('character', char_controller, character))
        
        # Location
        loc_controller = EntityController[Location, LocationCreate, LocationUpdate, LocationFilter](Location)
        location = await loc_controller.create(
            db_session,
            LocationCreate(name="Test Location", location_type=LocationType.CITY),
            workspace_access
        )
        entities_to_test.append(('location', loc_controller, location))
        
        # Session
        session_controller = EntityController[Session, SessionCreate, SessionUpdate, SessionFilter](Session)
        session = await session_controller.create(
            db_session,
            SessionCreate(
                title="Test Session",
                session_date=date.today(),
                status=SessionStatus.PLANNED,
                session_number=1
            ),
            workspace_access
        )
        entities_to_test.append(('session', session_controller, session))
        
        # Journal Entry
        journal_controller = EntityController[JournalEntry, JournalEntryCreate, JournalEntryUpdate, JournalEntryFilter](JournalEntry)
        journal = await journal_controller.create(
            db_session,
            JournalEntryCreate(
                title="Test Journal",
                content="Test content",
                entry_type=JournalEntryType.CAMPAIGN_NOTE,
                entry_date=date.today()
            ),
            workspace_access
        )
        entities_to_test.append(('journal', journal_controller, journal))
        
        # Item
        item_controller = EntityController[Item, ItemCreate, ItemUpdate, ItemFilter](Item)
        item = await item_controller.create(
            db_session,
            ItemCreate(
                name="Test Item",
                description="A test item",
                item_type=ItemType.MISC,
                rarity=ItemRarity.COMMON
            ),
            workspace_access
        )
        entities_to_test.append(('item', item_controller, item))
        
        # Information
        info_controller = EntityController[Information, InformationCreate, InformationUpdate, InformationFilter](Information)
        information = await info_controller.create(
            db_session,
            InformationCreate(
                title="Test Information",
                content="Test content",
                info_type=InformationType.CLUE,
                source_type=SourceType.DOCUMENT,
                importance_level=1
            ),
            workspace_access
        )
        entities_to_test.append(('information', info_controller, information))
        
        # Test soft delete and restore workflow for each entity type
        for entity_type, controller, entity in entities_to_test:
            print(f"Testing {entity_type} soft delete/restore workflow...")
            
            # 1. Verify entity exists and is accessible
            retrieved = await controller.get(db_session, entity.id, workspace_access)
            assert retrieved is not None
            assert retrieved.deleted_at is None
            
            # 2. Soft delete the entity
            delete_result = await controller.delete(db_session, entity.id, workspace_access, soft_delete=True)
            assert delete_result is True
            
            # 3. Verify entity is soft deleted (not accessible via normal get)
            retrieved_after_delete = await controller.get(db_session, entity.id, workspace_access)
            assert retrieved_after_delete is None
            
            # 4. Verify entity is not in normal listings
            filter_class = type(controller).__annotations__['FilterType']
            if filter_class != type(None):  # Some entities don't have filters
                filters = filter_class(limit=100, offset=0)
                list_result = await controller.list(db_session, workspace_access, filters)
                entity_ids = [item.id for item in list_result["items"]]
                assert entity.id not in entity_ids
            
            # 5. Restore the entity
            restored_entity = await controller.restore(db_session, entity.id, workspace_access)
            assert restored_entity is not None
            assert restored_entity.id == entity.id
            assert restored_entity.deleted_at is None
            
            # 6. Verify entity is accessible again
            retrieved_after_restore = await controller.get(db_session, entity.id, workspace_access)
            assert retrieved_after_restore is not None
            assert retrieved_after_restore.id == entity.id
            
            # 7. Verify entity is back in normal listings
            if filter_class != type(None):
                list_result = await controller.list(db_session, workspace_access, filters)
                entity_ids = [item.id for item in list_result["items"]]
                assert entity.id in entity_ids

    async def test_entity_update_workflows(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test comprehensive update workflows for all entity types."""
        
        # Character update workflow - test attribute changes and type changes
        char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        character = await char_controller.create(
            db_session,
            CharacterCreate(
                name="Evolving Character",
                description="A character that will change over time",
                character_type=CharacterType.PC,
                attributes={"level": 1, "experience": 0, "class": "Fighter"}
            ),
            workspace_access
        )
        
        # Level up the character
        updated_char = await char_controller.update(
            db_session,
            character.id,
            CharacterUpdate(
                attributes={"level": 2, "experience": 1000, "class": "Fighter", "new_abilities": ["Second Wind"]}
            ),
            workspace_access
        )
        assert updated_char.attributes["level"] == 2
        assert updated_char.attributes["experience"] == 1000
        assert "new_abilities" in updated_char.attributes
        
        # Change character description and add background
        updated_char = await char_controller.update(
            db_session,
            character.id,
            CharacterUpdate(
                description="A seasoned fighter who has proven themselves in battle",
                attributes={**updated_char.attributes, "background": "Soldier", "reputation": "Known"}
            ),
            workspace_access
        )
        assert "seasoned fighter" in updated_char.description
        assert updated_char.attributes["background"] == "Soldier"
        
        # Location update workflow - test hierarchy changes
        loc_controller = EntityController[Location, LocationCreate, LocationUpdate, LocationFilter](Location)
        
        # Create parent location
        region = await loc_controller.create(
            db_session,
            LocationCreate(
                name="Test Region",
                location_type=LocationType.REGION,
                attributes={"size": "large", "climate": "temperate"}
            ),
            workspace_access
        )
        
        # Create child location
        city = await loc_controller.create(
            db_session,
            LocationCreate(
                name="Growing City",
                location_type=LocationType.CITY,
                attributes={"population": 5000, "government": "mayor"}
            ),
            workspace_access
        )
        
        # Move city under region
        updated_city = await loc_controller.update(
            db_session,
            city.id,
            LocationUpdate(
                parent_location_id=region.id,
                attributes={"population": 7500, "government": "mayor", "trade_status": "growing"}
            ),
            workspace_access
        )
        assert updated_city.parent_location_id == region.id
        assert updated_city.attributes["population"] == 7500
        assert updated_city.attributes["trade_status"] == "growing"
        
        # Session update workflow - test status progression
        session_controller = EntityController[Session, SessionCreate, SessionUpdate, SessionFilter](Session)
        session = await session_controller.create(
            db_session,
            SessionCreate(
                title="Dynamic Session",
                session_date=date.today(),
                status=SessionStatus.PLANNED,
                session_number=1,
                agenda="Initial planning"
            ),
            workspace_access
        )
        
        # Start the session
        updated_session = await session_controller.update(
            db_session,
            session.id,
            SessionUpdate(
                status=SessionStatus.IN_PROGRESS,
                notes="Session started on time, all players present",
                agenda="Initial planning - Updated with player input"
            ),
            workspace_access
        )
        assert updated_session.status == SessionStatus.IN_PROGRESS
        assert "all players present" in updated_session.notes
        
        # Complete the session
        updated_session = await session_controller.update(
            db_session,
            session.id,
            SessionUpdate(
                status=SessionStatus.COMPLETED,
                summary="Great session! Players made significant progress on main quest.",
                notes=updated_session.notes + "\nSession completed successfully.",
                duration_minutes=240
            ),
            workspace_access
        )
        assert updated_session.status == SessionStatus.COMPLETED
        assert updated_session.duration_minutes == 240
        assert "Great session!" in updated_session.summary
        
        # Item update workflow - test property evolution
        item_controller = EntityController[Item, ItemCreate, ItemUpdate, ItemFilter](Item)
        item = await item_controller.create(
            db_session,
            ItemCreate(
                name="Evolving Sword",
                description="A sword that grows in power",
                item_type=ItemType.WEAPON,
                rarity=ItemRarity.COMMON,
                properties={"damage": "1d8", "enhancement": 0}
            ),
            workspace_access
        )
        
        # Enhance the weapon
        updated_item = await item_controller.update(
            db_session,
            item.id,
            ItemUpdate(
                rarity=ItemRarity.UNCOMMON,
                properties={"damage": "1d8+1", "enhancement": 1, "special": "keen edge"},
                value_gp=1000
            ),
            workspace_access
        )
        assert updated_item.rarity == ItemRarity.UNCOMMON
        assert updated_item.properties["enhancement"] == 1
        assert updated_item.properties["special"] == "keen edge"
        
        # Information update workflow - test visibility and importance changes
        info_controller = EntityController[Information, InformationCreate, InformationUpdate, InformationFilter](Information)
        info = await info_controller.create(
            db_session,
            InformationCreate(
                title="Developing Mystery",
                content="Initial clues about the mystery",
                info_type=InformationType.CLUE,
                source_type=SourceType.OBSERVATION,
                importance_level=1,
                is_player_visible=False
            ),
            workspace_access
        )
        
        # Reveal information to players as mystery develops
        updated_info = await info_controller.update(
            db_session,
            info.id,
            InformationUpdate(
                content="More details revealed: the mystery involves ancient magic",
                importance_level=3,
                is_player_visible=True,
                discovery_method="Investigation and research"
            ),
            workspace_access
        )
        assert updated_info.importance_level == 3
        assert updated_info.is_player_visible is True
        assert "ancient magic" in updated_info.content
        
        # Escalate to secret information
        updated_info = await info_controller.update(
            db_session,
            info.id,
            InformationUpdate(
                info_type=InformationType.SECRET,
                importance_level=5,
                is_player_visible=False,
                content="CLASSIFIED: The ancient magic is connected to the campaign's final boss"
            ),
            workspace_access
        )
        assert updated_info.info_type == InformationType.SECRET
        assert updated_info.importance_level == 5
        assert updated_info.is_player_visible is False

    async def test_audit_trails_and_timestamps(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test that all entities maintain proper audit trails and timestamps."""
        
        # Test with Character entity (representative of all entities)
        char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Record creation time
        before_creation = datetime.now(timezone.utc)
        
        character = await char_controller.create(
            db_session,
            CharacterCreate(
                name="Audit Test Character",
                character_type=CharacterType.PC,
                attributes={"version": 1}
            ),
            workspace_access
        )
        
        after_creation = datetime.now(timezone.utc)
        
        # Verify creation timestamps
        assert character.created_at is not None
        assert character.updated_at is not None
        assert before_creation <= character.created_at <= after_creation
        assert before_creation <= character.updated_at <= after_creation
        assert character.created_at == character.updated_at  # Should be same on creation
        assert character.deleted_at is None
        
        # Wait a small amount to ensure timestamp difference
        await asyncio.sleep(0.1)
        
        # Record update time
        before_update = datetime.now(timezone.utc)
        
        updated_character = await char_controller.update(
            db_session,
            character.id,
            CharacterUpdate(attributes={"version": 2, "updated": True}),
            workspace_access
        )
        
        after_update = datetime.now(timezone.utc)
        
        # Verify update timestamps
        assert updated_character.created_at == character.created_at  # Created timestamp unchanged
        assert updated_character.updated_at != character.updated_at  # Updated timestamp changed
        assert before_update <= updated_character.updated_at <= after_update
        assert updated_character.deleted_at is None
        
        # Test soft delete timestamp
        await asyncio.sleep(0.1)
        before_delete = datetime.now(timezone.utc)
        
        await char_controller.delete(db_session, character.id, workspace_access, soft_delete=True)
        
        after_delete = datetime.now(timezone.utc)
        
        # Verify soft delete timestamp (need to check database directly since get() filters deleted)
        from sqlmodel import select
        stmt = select(Character).where(Character.id == character.id)
        result = await db_session.exec(stmt)
        deleted_character = result.first()
        
        assert deleted_character is not None
        assert deleted_character.deleted_at is not None
        assert before_delete <= deleted_character.deleted_at <= after_delete
        assert deleted_character.created_at == character.created_at  # Still unchanged
        
        # Test restore timestamp
        await asyncio.sleep(0.1)
        before_restore = datetime.now(timezone.utc)
        
        restored_character = await char_controller.restore(db_session, character.id, workspace_access)
        
        after_restore = datetime.now(timezone.utc)
        
        # Verify restore timestamps
        assert restored_character.deleted_at is None  # Cleared on restore
        assert restored_character.created_at == character.created_at  # Still unchanged
        assert before_restore <= restored_character.updated_at <= after_restore  # Updated on restore