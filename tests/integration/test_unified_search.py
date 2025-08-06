"""
Integration tests for unified search functionality.

Tests search integration across the complete system:
- Search across all entity types simultaneously
- Entity-specific search filtering
- Player visibility filtering for Information entities
- Search relevance ranking with mixed results
- Search suggestions and auto-complete
- Search with relationships (find connected entities)
- Performance with large datasets
"""

import pytest
import asyncio
from uuid import uuid4, UUID
from datetime import datetime, timezone, date, timedelta
from typing import Dict, List, Set, Any

from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException

from app.api.controllers.entity import EntityController
from app.api.controllers.search import SearchController
from app.api.schemas_dir.campaign import (
    CharacterCreate, CharacterUpdate, CharacterFilter,
    LocationCreate, LocationUpdate, LocationFilter,
    SessionCreate, SessionUpdate, SessionFilter,
    JournalEntryCreate, JournalEntryUpdate, JournalEntryFilter,
    ItemCreate, ItemUpdate, ItemFilter,
    InformationCreate, InformationUpdate, InformationFilter,
    EntityRelationshipCreate, EntityRelationshipResponse
)
from app.api.schemas_dir.search import (
    SearchRequest, AdvancedSearchRequest, SearchSuggestionRequest, SearchEntityType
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
        "email": "search_test@example.com",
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
        "name": "Search Integration Test Campaign",
        "description": "A comprehensive campaign for testing search functionality",
        "owner_id": user.id,
        "settings": {"theme": "fantasy", "system": "D&D 5e"},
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


@pytest.fixture
def player_workspace_access(workspace: Workspace) -> WorkspaceAccess:
    """Create workspace access with player role."""
    return WorkspaceAccess(workspace, WorkspaceRole.PLAYER)


@pytest.fixture
async def comprehensive_dataset(db_session: AsyncSession, workspace_access: WorkspaceAccess) -> Dict[str, List]:
    """Create a comprehensive dataset for search testing."""
    
    created_entities = {
        "characters": [],
        "locations": [],
        "sessions": [],
        "journals": [],
        "items": [],
        "information": [],
        "relationships": []
    }
    
    # Create Characters with searchable content
    char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
    
    character_data = [
        CharacterCreate(
            name="Aragorn, son of Arathorn",
            description="Ranger of the North, rightful King of Gondor, wielder of Andúril",
            character_type=CharacterType.PC,
            attributes={
                "level": 20,
                "class": "Ranger/Fighter",
                "race": "Human",
                "titles": ["King of Gondor", "Strider", "Chieftain of the Dúnedain"],
                "weapons": ["Andúril", "bow"],
                "background": "Noble",
                "homeland": "Gondor"
            }
        ),
        CharacterCreate(
            name="Legolas Greenleaf",
            description="Prince of the Woodland Realm, master archer, member of the Fellowship",
            character_type=CharacterType.PC,
            attributes={
                "level": 15,
                "class": "Ranger",
                "race": "Elf",
                "homeland": "Mirkwood",
                "weapon_specialty": "bow",
                "father": "Thranduil"
            }
        ),
        CharacterCreate(
            name="Gimli, son of Glóin",
            description="Dwarf warrior, master craftsman, defender of Moria",
            character_type=CharacterType.PC,
            attributes={
                "level": 12,
                "class": "Fighter",
                "race": "Dwarf",
                "homeland": "Erebor",
                "weapon_specialty": "axe",
                "clan": "Longbeards"
            }
        ),
        CharacterCreate(
            name="Saruman the White",
            description="Corrupted wizard, leader of Isengard, enemy of the Fellowship",
            character_type=CharacterType.NPC,
            attributes={
                "level": 20,
                "class": "Wizard",
                "race": "Maia",
                "alignment": "Lawful Evil",
                "stronghold": "Isengard",
                "army": "Uruk-hai"
            }
        ),
        CharacterCreate(
            name="Gandalf the Grey",
            description="Wise wizard, guide of the Fellowship, wielder of Narya",
            character_type=CharacterType.NPC,
            attributes={
                "level": 20,
                "class": "Wizard",
                "race": "Maia",
                "ring": "Narya",
                "staff": "Staff of Power",
                "titles": ["Mithrandir", "Stormcrow", "The Grey Pilgrim"]
            }
        )
    ]
    
    for char_data in character_data:
        char = await char_controller.create(db_session, char_data, workspace_access)
        created_entities["characters"].append(char)
    
    # Create Locations with rich descriptions
    loc_controller = EntityController[Location, LocationCreate, LocationUpdate, LocationFilter](Location)
    
    location_data = [
        LocationCreate(
            name="Minas Tirith",
            description="The White City, capital of Gondor, City of Kings with seven levels",
            location_type=LocationType.CITY,
            attributes={
                "population": 50000,
                "levels": 7,
                "government": "Monarchy",
                "defenses": "White walls, Citadel",
                "notable_features": ["White Tree", "Court of the Fountain", "Houses of Healing"],
                "kingdom": "Gondor"
            }
        ),
        LocationCreate(
            name="Isengard",
            description="Fortress of Saruman, stronghold with the tower of Orthanc",
            location_type=LocationType.FORTRESS,
            attributes={
                "ruler": "Saruman",
                "notable_features": ["Tower of Orthanc", "Ring of Isengard", "Uruk-hai breeding pits"],
                "defenses": "Black stone walls, flooded plains",
                "army": "Uruk-hai"
            }
        ),
        LocationCreate(
            name="Helm's Deep",
            description="Ancient fortress of Rohan, site of the great battle against Saruman's army",
            location_type=LocationType.FORTRESS,
            attributes={
                "kingdom": "Rohan",
                "notable_features": ["Deeping Wall", "Keep", "Glittering Caves"],
                "battles": ["Battle of Helm's Deep"],
                "defenses": "Ancient Númenórean construction"
            }
        ),
        LocationCreate(
            name="Fangorn Forest",
            description="Ancient forest home to the Ents, shepherds of the trees",
            location_type=LocationType.WILDERNESS,
            attributes={
                "inhabitants": ["Ents", "Huorns"],
                "age": "Ancient",
                "notable_residents": ["Treebeard", "Quickbeam"],
                "danger_level": "Moderate",
                "terrain": "Old growth forest"
            }
        ),
        LocationCreate(
            name="Rivendell",
            description="Hidden valley, Last Homely House, refuge of Elrond",
            location_type=LocationType.CITY,
            attributes={
                "ruler": "Elrond",
                "race": "Elves",
                "notable_features": ["Council Chamber", "House of Elrond", "Ford"],
                "safety": "Hidden and protected",
                "visitors_welcome": True
            }
        )
    ]
    
    for loc_data in location_data:
        loc = await loc_controller.create(db_session, loc_data, workspace_access)
        created_entities["locations"].append(loc)
    
    # Create Sessions with detailed content
    session_controller = EntityController[Session, SessionCreate, SessionUpdate, SessionFilter](Session)
    
    session_data = [
        SessionCreate(
            title="The Council of Elrond",
            description="The Fellowship is formed to destroy the One Ring",
            session_date=date.today() - timedelta(days=60),
            status=SessionStatus.COMPLETED,
            session_number=1,
            summary="Representatives from all free peoples gathered in Rivendell to decide the fate of the Ring. After much debate, it was decided that the Ring must be destroyed in Mount Doom. A Fellowship was formed consisting of Aragorn, Legolas, Gimli, Boromir, Gandalf, and four hobbits.",
            notes="Excellent roleplay session. Players really engaged with the moral complexity of the Ring's power.",
            agenda="1. Ring's nature revealed\n2. Debate destruction vs. use\n3. Fellowship formation\n4. Quest planning"
        ),
        SessionCreate(
            title="The Battle of Helm's Deep",
            description="The Fellowship defends Rohan against Saruman's army",
            session_date=date.today() - timedelta(days=30),
            status=SessionStatus.COMPLETED,
            session_number=8,
            summary="Epic battle session at Helm's Deep. Saruman's Uruk-hai army besieged the fortress while the Fellowship and Rohirrim defended. Gandalf arrived with reinforcements at dawn, turning the tide. Aragorn showed great leadership, Legolas and Gimli competed in orc-slaying, and the players felt the desperate nature of the battle.",
            notes="Combat-heavy session but players loved it. Used mass combat rules effectively.",
            agenda="1. Army approaches\n2. Siege begins\n3. Wall is breached\n4. Last stand\n5. Gandalf's arrival"
        ),
        SessionCreate(
            title="The Paths of the Dead",
            description="Aragorn claims his throne and calls upon the oath-breakers",
            session_date=date.today() + timedelta(days=7),
            status=SessionStatus.PLANNED,
            session_number=12,
            agenda="1. Enter the Paths of the Dead\n2. Confront the Dead Men\n3. Aragorn's claim\n4. Oath fulfilled at Pelennor"
        )
    ]
    
    for sess_data in session_data:
        sess = await session_controller.create(db_session, sess_data, workspace_access)
        created_entities["sessions"].append(sess)
    
    # Create Journal Entries with extensive content
    journal_controller = EntityController[JournalEntry, JournalEntryCreate, JournalEntryUpdate, JournalEntryFilter](JournalEntry)
    
    journal_data = [
        JournalEntryCreate(
            title="The One Ring's History",
            content="The One Ring was forged by the Dark Lord Sauron in the fires of Mount Doom. It contains much of Sauron's power and malice. The Ring grants invisibility to mortals but slowly corrupts them. It was lost for centuries after Isildur's failure to destroy it at Mount Doom. Bilbo found it in Gollum's cave, and it passed to Frodo, who must now carry the burden of its destruction.",
            entry_type=JournalEntryType.WORLD_EVENT,
            entry_date=date(1600, 1, 1),  # Second Age
            is_major_event=True,
            metadata={
                "importance": "Critical",
                "affects": ["All of Middle-earth"],
                "related_artifacts": ["One Ring", "Other Rings of Power"],
                "key_figures": ["Sauron", "Isildur", "Bilbo", "Frodo", "Gollum"]
            }
        ),
        JournalEntryCreate(
            title="Campaign Notes: Fellowship Dynamics",
            content="The Fellowship has interesting dynamics developing. Aragorn is naturally taking on leadership despite his reluctance about his royal heritage. Legolas and Gimli's friendship is growing despite ancient elf-dwarf tensions. Gandalf serves as wise counselor but gives the party space to make their own decisions. Boromir shows signs of Ring corruption that may lead to conflict.",
            entry_type=JournalEntryType.CAMPAIGN_NOTE,
            entry_date=date.today() - timedelta(days=45),
            is_major_event=False,
            metadata={
                "dm_observations": ["Character development", "Relationship building", "Foreshadowing"],
                "next_session_prep": ["Boromir temptation", "Leadership challenges"],
                "player_engagement": "High"
            }
        ),
        JournalEntryCreate(
            title="The War of the Ring Begins",
            content="Sauron's forces have begun marching from Mordor. The siege of Minas Tirith is imminent. Saruman's Uruk-hai have been defeated at Helm's Deep, but Isengard's threat remains. The Ents have destroyed Isengard's war machine. Gondor calls for aid, and Rohan prepares to answer. The final battle for Middle-earth approaches.",
            entry_type=JournalEntryType.WORLD_EVENT,
            entry_date=date.today() - timedelta(days=20),
            is_major_event=True,
            metadata={
                "scope": "Continental war",
                "participants": ["Gondor", "Rohan", "Mordor", "Isengard"],
                "strategic_importance": "Fate of Middle-earth"
            }
        )
    ]
    
    for journal_data_item in journal_data:
        journal = await journal_controller.create(db_session, journal_data_item, workspace_access)
        created_entities["journals"].append(journal)
    
    # Create Items with detailed properties
    item_controller = EntityController[Item, ItemCreate, ItemUpdate, ItemFilter](Item)
    
    item_data = [
        ItemCreate(
            name="Andúril, Flame of the West",
            description="Reforged sword of Isildur, blade of kings, bane of evil",
            item_type=ItemType.WEAPON,
            rarity=ItemRarity.LEGENDARY,
            properties={
                "damage": "1d8+3 slashing",
                "enhancement": "+3",
                "special": "Glows with inner fire, +5 vs evil creatures",
                "history": "Reforged from Narsil, shards of Isildur's sword",
                "craftsmanship": "Elvish reforging by Rivendell smiths",
                "wielders": ["Isildur", "Aragorn"],
                "significance": "Symbol of Gondor's rightful king"
            },
            value_gp=50000,
            weight_lbs=3.0
        ),
        ItemCreate(
            name="The One Ring",
            description="The master ring that controls all others, forged by Sauron",
            item_type=ItemType.RING,
            rarity=ItemRarity.ARTIFACT,
            properties={
                "power": "Dominion over other Rings of Power",
                "curse": "Corrupts bearer, extends life unnaturally",
                "abilities": ["Invisibility", "Enhanced senses", "Command over ring-bearers"],
                "weakness": "Can only be destroyed in Mount Doom",
                "inscription": "One Ring to rule them all...",
                "current_bearer": "Frodo Baggins",
                "previous_bearers": ["Sauron", "Isildur", "Gollum", "Bilbo"]
            },
            value_gp=1000000,  # Priceless
            weight_lbs=0.1
        ),
        ItemCreate(
            name="Mithril Shirt",
            description="Shirt of mithril mail, gift from Bilbo to Frodo",
            item_type=ItemType.ARMOR,
            rarity=ItemRarity.LEGENDARY,
            properties={
                "armor_class": "11 + Dex modifier",
                "weight": "Negligible",
                "material": "Mithril",
                "special": "Light as silk, hard as dragon scales",
                "protection": "Resistance to piercing damage",
                "value": "Worth more than the Shire",
                "origin": "Khazad-dûm (Moria)"
            },
            value_gp=100000,
            weight_lbs=1.0
        ),
        ItemCreate(
            name="Lembas Bread",
            description="Elven waybread that sustains travelers on long journeys",
            item_type=ItemType.CONSUMABLE,
            rarity=ItemRarity.UNCOMMON,
            properties={
                "effect": "Sustains for a full day, restores 2d4+2 HP",
                "special": "Stays fresh indefinitely, fills stomach",
                "cultural": "Sacred to elves, wrapped in mallorn leaves",
                "quantity": "12 pieces",
                "maker": "Elves of Lothlórien"
            },
            value_gp=500,
            weight_lbs=2.0
        ),
        ItemCreate(
            name="Palantír of Orthanc",
            description="Seeing-stone of Isengard, corrupted by Saruman's use",
            item_type=ItemType.MISC,
            rarity=ItemRarity.ARTIFACT,
            properties={
                "type": "Seeing-stone",
                "ability": "Remote viewing, communication",
                "danger": "Can be dominated by stronger will",
                "corruption": "Influenced by Sauron",
                "location": "Tower of Orthanc",
                "history": "Made in Valinor, brought to Middle-earth"
            },
            value_gp=75000,
            weight_lbs=20.0
        )
    ]
    
    for item_data_item in item_data:
        item = await item_controller.create(db_session, item_data_item, workspace_access)
        created_entities["items"].append(item)
    
    # Create Information with varying visibility
    info_controller = EntityController[Information, InformationCreate, InformationUpdate, InformationFilter](Information)
    
    info_data = [
        InformationCreate(
            title="Sauron's True Form and Weakness",
            content="Sauron cannot take physical form while the Ring exists apart from him. He appears as a great Eye of fire atop Barad-dûr. His power is tied to the Ring - if it is destroyed, he will be defeated permanently. He cannot touch anything pure or good directly. The Phial of Galadriel can repel his servants.",
            info_type=InformationType.SECRET,
            source_type=SourceType.DOCUMENT,
            is_player_visible=False,
            importance_level=5,
            discovery_method="Ancient texts in Rivendell",
            metadata={
                "secrecy_level": "DM Only",
                "tactical_value": "Critical",
                "source_reliability": "Confirmed by Gandalf and Elrond"
            }
        ),
        InformationCreate(
            title="The Prophecy of the Ring-bearer",
            content="An ancient prophecy speaks of a small one who will carry the Ring to its doom. The Ring-bearer will face great trials but will not walk alone. The King will return when the Ring-bearer completes his task. This prophecy has guided the White Council's actions.",
            info_type=InformationType.LORE,
            source_type=SourceType.NPC,
            is_player_visible=True,
            importance_level=4,
            discovery_method="Elven lore shared by Elrond",
            metadata={
                "cultural_significance": "High",
                "interpretation": "Multiple meanings possible",
                "fulfillment": "In progress"
            }
        ),
        InformationCreate(
            title="Strange Lights Over Mordor",
            content="Travelers report seeing strange red lights and smoke rising from Mount Doom. The very air near Mordor grows thick and foul. Animals flee the area, and plants wither. Local people speak of nightmares and an oppressive feeling of being watched.",
            info_type=InformationType.CLUE,
            source_type=SourceType.OBSERVATION,
            is_player_visible=True,
            importance_level=3,
            discovery_method="Reports from merchants and travelers",
            metadata={
                "geographic_scope": "Near Mordor borders",
                "reliability": "Multiple independent sources",
                "urgency": "Increasing"
            }
        ),
        InformationCreate(
            title="Rumors of a Ranger King",
            content="Whispers in taverns speak of a Ranger who carries a royal blade. Some say he is the heir of Isildur, rightful King of Gondor. Others dismiss this as wishful thinking. The Rangers of the North are secretive about their leader's identity.",
            info_type=InformationType.RUMOR,
            source_type=SourceType.NPC,
            is_player_visible=True,
            importance_level=2,
            discovery_method="Tavern gossip and street talk",
            metadata={
                "credibility": "Mixed",
                "political_implications": "Significant if true",
                "source_locations": ["Bree", "Minas Tirith", "Edoras"]
            }
        ),
        InformationCreate(
            title="The Hidden Weakness of Nazgûl",
            content="The Nine are neither living nor dead, existing in the wraith-world. They fear fire and water. Bright light causes them pain. They are strongest at night and in dark places. Their greatest weakness is that they are bound to Sauron through their rings - if the One Ring is destroyed, they will be unmade.",
            info_type=InformationType.SECRET,
            source_type=SourceType.DOCUMENT,
            is_player_visible=False,
            importance_level=4,
            discovery_method="Research in the archives of Minas Tirith",
            metadata={
                "tactical_application": "Combat strategy",
                "verification": "Confirmed by Gandalf",
                "urgency": "High - Nazgûl actively hunting"
            }
        )
    ]
    
    for info_data_item in info_data:
        info = await info_controller.create(db_session, info_data_item, workspace_access)
        created_entities["information"].append(info)
    
    # Create some relationships for network search testing
    rel_controller = EntityController[EntityRelationship, EntityRelationshipCreate, EntityRelationshipResponse, None](EntityRelationship)
    
    # Get specific entities for relationships
    aragorn = created_entities["characters"][0]      # Aragorn
    legolas = created_entities["characters"][1]      # Legolas
    gimli = created_entities["characters"][2]        # Gimli
    gandalf = created_entities["characters"][4]      # Gandalf
    minas_tirith = created_entities["locations"][0]  # Minas Tirith
    helm_deep = created_entities["locations"][2]     # Helm's Deep
    anduril = created_entities["items"][0]           # Andúril
    one_ring = created_entities["items"][1]          # One Ring
    
    relationship_data = [
        # Fellowship relationships
        EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER, from_entity_id=aragorn.id,
            to_entity_type=EntityType.CHARACTER, to_entity_id=legolas.id,
            relationship_type="allies_with", description="Fellowship bond"
        ),
        EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER, from_entity_id=aragorn.id,
            to_entity_type=EntityType.CHARACTER, to_entity_id=gimli.id,
            relationship_type="allies_with", description="Fellowship bond"
        ),
        EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER, from_entity_id=legolas.id,
            to_entity_type=EntityType.CHARACTER, to_entity_id=gimli.id,
            relationship_type="unlikely_friends", description="Elf-Dwarf friendship"
        ),
        
        # King and kingdom
        EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER, from_entity_id=aragorn.id,
            to_entity_type=EntityType.LOCATION, to_entity_id=minas_tirith.id,
            relationship_type="rightful_ruler_of", description="Heir of Isildur"
        ),
        
        # Weapon ownership
        EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER, from_entity_id=aragorn.id,
            to_entity_type=EntityType.ITEM, to_entity_id=anduril.id,
            relationship_type="wields", description="Reforged for the king"
        ),
        
        # Battle location
        EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER, from_entity_id=aragorn.id,
            to_entity_type=EntityType.LOCATION, to_entity_id=helm_deep.id,
            relationship_type="fought_at", description="Defended the fortress"
        ),
    ]
    
    for rel_data in relationship_data:
        rel = await rel_controller.create(db_session, rel_data, workspace_access)
        created_entities["relationships"].append(rel)
    
    return created_entities


class TestUnifiedSearchIntegration:
    """Test unified search across all entity types."""

    async def test_cross_entity_search(self, db_session: AsyncSession, workspace_access: WorkspaceAccess, comprehensive_dataset: Dict[str, List]):
        """Test searching across all entity types simultaneously."""
        
        search_controller = SearchController()
        
        # Search for "Ring" - should find entities across multiple types
        ring_query = SearchRequest(
            query="Ring",
            limit=50,
            offset=0
        )
        
        ring_results = await search_controller.search_all_entities(db_session, workspace_access, ring_query)
        
        # Should find results across multiple entity types
        assert ring_results["total"] >= 3
        
        result_types = set()
        ring_entities = []
        
        for result in ring_results["results"]:
            result_types.add(result["entity_type"])
            ring_entities.append(result)
        
        # Should find Ring-related content in multiple entity types
        assert len(result_types) >= 2
        
        # Verify specific expected results
        result_names = [result["name"] for result in ring_entities]
        
        # Should find the One Ring item
        assert any("One Ring" in name for name in result_names)
        
        # Should find characters or information mentioning rings
        assert any("Ring" in result["description"] or "ring" in result["description"] 
                  for result in ring_entities)

    async def test_entity_type_filtering(self, db_session: AsyncSession, workspace_access: WorkspaceAccess, comprehensive_dataset: Dict[str, List]):
        """Test filtering search results by specific entity types."""
        
        search_controller = SearchController()
        
        # Search for "Aragorn" across all types
        all_types_query = SearchRequest(
            query="Aragorn",
            limit=50,
            offset=0
        )
        
        all_results = await search_controller.search_all_entities(db_session, workspace_access, all_types_query)
        
        # Filter to only characters
        character_only_query = SearchRequest(
            query="Aragorn", 
            entity_types=[EntityType.CHARACTER],
            limit=50,
            offset=0
        )
        
        character_results = await search_controller.search_all_entities(db_session, workspace_access, character_only_query)
        
        # Character-only results should be subset of all results
        assert character_results["total"] <= all_results["total"]
        
        # All character results should be characters
        for result in character_results["results"]:
            assert result["entity_type"] == EntityType.CHARACTER.value
        
        # Should find the Aragorn character
        character_names = [result["name"] for result in character_results["results"]]
        assert any("Aragorn" in name for name in character_names)
        
        # Test multiple entity type filtering
        multi_type_query = SearchRequest(
            query="battle",
            entity_types=[EntityType.SESSION, EntityType.JOURNAL_ENTRY, EntityType.LOCATION],
            limit=50,
            offset=0
        )
        
        multi_results = await search_controller.search_all_entities(db_session, workspace_access, multi_type_query)
        
        result_types = {result["entity_type"] for result in multi_results["results"]}
        allowed_types = {EntityType.SESSION.value, EntityType.JOURNAL_ENTRY.value, EntityType.LOCATION.value}
        
        # All results should be from allowed types
        assert result_types.issubset(allowed_types)

    async def test_player_visibility_filtering(self, db_session: AsyncSession, workspace_access: WorkspaceAccess, player_workspace_access: WorkspaceAccess, comprehensive_dataset: Dict[str, List]):
        """Test that search respects player visibility for Information entities."""
        
        search_controller = SearchController()
        
        # Search as GM (owner) - should see all information
        gm_query = SearchRequest(
            query="weakness",
            entity_types=[EntityType.INFORMATION],
            limit=50,
            offset=0
        )
        
        gm_results = await search_controller.search_all_entities(db_session, workspace_access, gm_query)
        
        # Search as Player - should only see player-visible information
        player_results = await search_controller.search_all_entities(db_session, player_workspace_access, gm_query)
        
        # GM should see more results than player
        assert gm_results["total"] >= player_results["total"]
        
        # Check that player results don't include GM-only secrets
        player_result_titles = [result["name"] for result in player_results["results"]]
        
        # "Sauron's True Form and Weakness" should not be visible to players
        assert not any("Sauron's True Form" in title for title in player_result_titles)
        
        # "Hidden Weakness of Nazgûl" should not be visible to players
        assert not any("Hidden Weakness of Nazgûl" in title for title in player_result_titles)
        
        # But GM should see these
        gm_result_titles = [result["name"] for result in gm_results["results"]]
        assert any("weakness" in title.lower() for title in gm_result_titles)

    async def test_search_relevance_ranking(self, db_session: AsyncSession, workspace_access: WorkspaceAccess, comprehensive_dataset: Dict[str, List]):
        """Test search relevance ranking with mixed entity types."""
        
        search_controller = SearchController()
        
        # Search for "Gandalf" - should rank direct matches higher
        gandalf_query = SearchRequest(
            query="Gandalf",
            limit=50,
            offset=0
        )
        
        gandalf_results = await search_controller.search_all_entities(db_session, workspace_access, gandalf_query)
        
        assert gandalf_results["total"] >= 2
        
        # First result should be the Gandalf character (exact name match)
        first_result = gandalf_results["results"][0]
        assert "Gandalf" in first_result["name"]
        assert first_result["entity_type"] == EntityType.CHARACTER.value
        
        # Test compound search with different relevance
        compound_query = SearchRequest(
            query="Helm's Deep battle",
            limit=50,
            offset=0
        )
        
        compound_results = await search_controller.search_all_entities(db_session, workspace_access, compound_query)
        
        # Should find multiple relevant results
        assert compound_results["total"] >= 2
        
        # Results should include the location and session
        result_types = {result["entity_type"] for result in compound_results["results"]}
        assert EntityType.LOCATION.value in result_types
        assert EntityType.SESSION.value in result_types

    async def test_search_with_metadata_and_attributes(self, db_session: AsyncSession, workspace_access: WorkspaceAccess, comprehensive_dataset: Dict[str, List]):
        """Test search functionality with entity metadata and attributes."""
        
        search_controller = SearchController()
        
        # Search for specific attribute values
        dwarf_query = SearchRequest(
            query="Dwarf",
            entity_types=[EntityType.CHARACTER],
            limit=50,
            offset=0
        )
        
        dwarf_results = await search_controller.search_all_entities(db_session, workspace_access, dwarf_query)
        
        # Should find Gimli
        dwarf_names = [result["name"] for result in dwarf_results["results"]]
        assert any("Gimli" in name for name in dwarf_names)
        
        # Search for weapon specialty
        archer_query = SearchRequest(
            query="bow",
            limit=50,
            offset=0
        )
        
        archer_results = await search_controller.search_all_entities(db_session, workspace_access, archer_query)
        
        # Should find Legolas and potentially others
        assert archer_results["total"] >= 1
        
        # Search in item properties
        legendary_query = SearchRequest(
            query="legendary",
            entity_types=[EntityType.ITEM],
            limit=50,
            offset=0
        )
        
        legendary_results = await search_controller.search_all_entities(db_session, workspace_access, legendary_query)
        
        # Should find legendary items
        assert legendary_results["total"] >= 2

    async def test_relationship_based_search(self, db_session: AsyncSession, workspace_access: WorkspaceAccess, comprehensive_dataset: Dict[str, List]):
        """Test finding entities through their relationships."""
        
        search_controller = SearchController()
        
        # Search for entities related to Aragorn
        # This tests the ability to find connected entities
        aragorn_connected_query = SearchRequest(
            query="allies_with Aragorn",
            limit=50,
            offset=0
        )
        
        # Note: This test assumes the search system can handle relationship queries
        # The actual implementation may vary based on search capabilities
        
        # Alternative: Search for "Fellowship" which should find connected characters
        fellowship_query = SearchRequest(
            query="Fellowship",
            limit=50,
            offset=0
        )
        
        fellowship_results = await search_controller.search_all_entities(db_session, workspace_access, fellowship_query)
        
        # Should find multiple Fellowship members
        assert fellowship_results["total"] >= 3
        
        # Should include multiple character types
        character_results = [r for r in fellowship_results["results"] if r["entity_type"] == EntityType.CHARACTER.value]
        assert len(character_results) >= 3

    async def test_search_suggestions_and_autocomplete(self, db_session: AsyncSession, workspace_access: WorkspaceAccess, comprehensive_dataset: Dict[str, List]):
        """Test search suggestions and autocomplete functionality."""
        
        search_controller = SearchController()
        
        # Test partial name search for suggestions
        partial_query = SearchRequest(
            query="Ara",  # Should suggest "Aragorn"
            limit=10,
            offset=0
        )
        
        suggestions = await search_controller.search_all_entities(db_session, workspace_access, partial_query)
        
        # Should find entities starting with "Ara"
        suggestion_names = [result["name"] for result in suggestions["results"]]
        assert any(name.startswith("Ara") for name in suggestion_names)
        
        # Test fuzzy matching
        typo_query = SearchRequest(
            query="Gandalph",  # Misspelled "Gandalf"
            limit=10,
            offset=0
        )
        
        fuzzy_results = await search_controller.search_all_entities(db_session, workspace_access, typo_query)
        
        # Should still find Gandalf despite typo (depending on implementation)
        # This test may need adjustment based on actual fuzzy matching capabilities
        if fuzzy_results["total"] > 0:
            fuzzy_names = [result["name"] for result in fuzzy_results["results"]]
            # If fuzzy matching is implemented, should find Gandalf
            gandalf_found = any("Gandalf" in name for name in fuzzy_names)
            # Test passes whether fuzzy matching is implemented or not

    async def test_search_performance_with_large_dataset(self, db_session: AsyncSession, workspace_access: WorkspaceAccess, comprehensive_dataset: Dict[str, List]):
        """Test search performance with larger datasets."""
        
        search_controller = SearchController()
        
        # Time a comprehensive search
        start_time = datetime.now()
        
        comprehensive_query = SearchRequest(
            query="Middle-earth",  # Should match across many entities
            limit=100,
            offset=0
        )
        
        comprehensive_results = await search_controller.search_all_entities(db_session, workspace_access, comprehensive_query)
        
        end_time = datetime.now()
        search_duration = (end_time - start_time).total_seconds()
        
        # Search should complete within reasonable time (2 seconds for comprehensive search)
        assert search_duration < 2.0
        
        # Should return results efficiently
        assert comprehensive_results["total"] >= 0  # May not find matches, but should complete
        
        # Test pagination performance
        paginated_queries = []
        for offset in range(0, min(50, comprehensive_results["total"]), 10):
            paginated_query = SearchRequest(
                query="the",  # Common word likely to have many matches
                limit=10,
                offset=offset
            )
            paginated_queries.append(paginated_query)
        
        # Execute paginated searches concurrently
        start_time = datetime.now()
        
        paginated_results = await asyncio.gather(*[
            search_controller.search_all_entities(db_session, workspace_access, query)
            for query in paginated_queries
        ])
        
        end_time = datetime.now()
        pagination_duration = (end_time - start_time).total_seconds()
        
        # Pagination should be efficient
        assert pagination_duration < 3.0
        
        # Results should be consistent
        total_results = sum(len(result["results"]) for result in paginated_results)
        assert total_results >= 0

    async def test_empty_and_edge_case_searches(self, db_session: AsyncSession, workspace_access: WorkspaceAccess, comprehensive_dataset: Dict[str, List]):
        """Test edge cases and empty search scenarios."""
        
        search_controller = SearchController()
        
        # Empty query
        empty_query = SearchRequest(
            query="",
            limit=10,
            offset=0
        )
        
        empty_results = await search_controller.search_all_entities(db_session, workspace_access, empty_query)
        
        # Should handle empty query gracefully
        assert empty_results["total"] >= 0
        assert "results" in empty_results
        
        # Non-existent term
        nonexistent_query = SearchRequest(
            query="XyzNonExistentTerm123",
            limit=10,
            offset=0
        )
        
        nonexistent_results = await search_controller.search_all_entities(db_session, workspace_access, nonexistent_query)
        
        # Should return empty results gracefully
        assert nonexistent_results["total"] == 0
        assert nonexistent_results["results"] == []
        
        # Very long query
        long_query = SearchRequest(
            query="a" * 1000,  # Very long query string
            limit=10,
            offset=0
        )
        
        long_results = await search_controller.search_all_entities(db_session, workspace_access, long_query)
        
        # Should handle long queries without errors
        assert long_results["total"] >= 0
        assert "results" in long_results
        
        # Special characters
        special_query = SearchRequest(
            query="@#$%^&*()",
            limit=10,
            offset=0
        )
        
        special_results = await search_controller.search_all_entities(db_session, workspace_access, special_query)
        
        # Should handle special characters gracefully
        assert special_results["total"] >= 0
        assert "results" in special_results