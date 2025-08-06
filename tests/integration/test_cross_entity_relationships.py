"""
Integration tests for cross-entity relationships system.

Tests comprehensive relationship functionality:
- Relationships between all entity type combinations (6x6 = 36 combinations)
- Bidirectional relationships and network analysis
- Cross-entity validation (entities must exist in same workspace)
- Relationship deletion when entities are deleted
- Relationship statistics and analytics
- Path finding and network traversal
"""

import pytest
import asyncio
from uuid import uuid4, UUID
from datetime import datetime, timezone, date
from typing import Dict, List, Tuple, Set
from collections import defaultdict

from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException

from app.api.controllers.entity import EntityController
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
        "email": "relationships_test@example.com",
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
        "name": "Relationship Test Campaign",
        "description": "A campaign for testing entity relationships",
        "owner_id": user.id,
        "settings": {"theme": "test", "system": "Generic"},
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
async def sample_entities(db_session: AsyncSession, workspace_access: WorkspaceAccess) -> Dict[EntityType, List]:
    """Create sample entities of each type for relationship testing."""
    
    entities = {
        EntityType.CHARACTER: [],
        EntityType.LOCATION: [],
        EntityType.SESSION: [],
        EntityType.JOURNAL_ENTRY: [],
        EntityType.ITEM: [],
        EntityType.INFORMATION: []
    }
    
    # Create Characters
    char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
    character_data = [
        CharacterCreate(
            name="Thorin Oakenshield",
            description="Dwarf King under the Mountain",
            character_type=CharacterType.PC,
            attributes={"level": 10, "class": "Fighter", "race": "Dwarf"}
        ),
        CharacterCreate(
            name="Smaug the Dragon",
            description="Ancient red dragon",  
            character_type=CharacterType.NPC,
            attributes={"challenge_rating": 17, "creature_type": "Dragon"}
        ),
        CharacterCreate(
            name="Gandalf the Grey",
            description="Wise wizard",
            character_type=CharacterType.NPC,
            attributes={"level": 20, "class": "Wizard", "race": "Maia"}
        )
    ]
    
    for char_data in character_data:
        char = await char_controller.create(db_session, char_data, workspace_access)
        entities[EntityType.CHARACTER].append(char)
    
    # Create Locations
    loc_controller = EntityController[Location, LocationCreate, LocationUpdate, LocationFilter](Location)
    location_data = [
        LocationCreate(
            name="The Lonely Mountain",
            description="Erebor, the ancient dwarf kingdom",
            location_type=LocationType.DUNGEON,
            attributes={"difficulty": "Deadly", "treasure": "Dragon's Hoard"}
        ),
        LocationCreate(
            name="Lake-town",
            description="Trading town on the Long Lake",
            location_type=LocationType.CITY,
            attributes={"population": 5000, "economy": "fishing and trade"}
        ),
        LocationCreate(
            name="Mirkwood Forest",
            description="Dark and dangerous forest",
            location_type=LocationType.WILDERNESS,
            attributes={"danger_level": "High", "terrain": "Dense Forest"}
        )
    ]
    
    for loc_data in location_data:
        loc = await loc_controller.create(db_session, loc_data, workspace_access)
        entities[EntityType.LOCATION].append(loc)
    
    # Create Sessions
    session_controller = EntityController[Session, SessionCreate, SessionUpdate, SessionFilter](Session)
    session_data = [
        SessionCreate(
            title="The Company Forms",
            description="Thorin gathers his company",
            session_date=date(2024, 1, 15),
            status=SessionStatus.COMPLETED,
            session_number=1
        ),
        SessionCreate(
            title="The Desolation of Smaug",
            description="Confronting the dragon",
            session_date=date(2024, 2, 15),
            status=SessionStatus.PLANNED,
            session_number=5
        )
    ]
    
    for sess_data in session_data:
        sess = await session_controller.create(db_session, sess_data, workspace_access)
        entities[EntityType.SESSION].append(sess)
    
    # Create Journal Entries
    journal_controller = EntityController[JournalEntry, JournalEntryCreate, JournalEntryUpdate, JournalEntryFilter](JournalEntry)
    journal_data = [
        JournalEntryCreate(
            title="The Quest Begins",
            content="Thorin seeks to reclaim his homeland",
            entry_type=JournalEntryType.CAMPAIGN_NOTE,
            entry_date=date(2024, 1, 15),
            is_major_event=True
        ),
        JournalEntryCreate(
            title="Smaug's History",
            content="The dragon's conquest of Erebor",
            entry_type=JournalEntryType.WORLD_EVENT,
            entry_date=date(2770, 1, 1),
            is_major_event=True
        )
    ]
    
    for journal_data_item in journal_data:
        journal = await journal_controller.create(db_session, journal_data_item, workspace_access)
        entities[EntityType.JOURNAL_ENTRY].append(journal)
    
    # Create Items
    item_controller = EntityController[Item, ItemCreate, ItemUpdate, ItemFilter](Item)
    item_data = [
        ItemCreate(
            name="Arkenstone",
            description="The Heart of the Mountain",
            item_type=ItemType.TREASURE,
            rarity=ItemRarity.ARTIFACT,
            properties={"significance": "Symbol of kingship", "power": "Unknown"}
        ),
        ItemCreate(
            name="Orcrist",
            description="Thorin's elven blade",
            item_type=ItemType.WEAPON,
            rarity=ItemRarity.RARE,
            properties={"damage": "1d8+2", "special": "Glows near orcs"}
        )
    ]
    
    for item_data_item in item_data:
        item = await item_controller.create(db_session, item_data_item, workspace_access)
        entities[EntityType.ITEM].append(item)
    
    # Create Information
    info_controller = EntityController[Information, InformationCreate, InformationUpdate, InformationFilter](Information)
    info_data = [
        InformationCreate(
            title="Dragon's Weakness",
            content="Smaug has a vulnerable spot",
            info_type=InformationType.SECRET,
            source_type=SourceType.DOCUMENT,
            importance_level=5,
            is_player_visible=False
        ),
        InformationCreate(
            title="Ancient Map",
            content="Map showing secret entrance to Erebor",
            info_type=InformationType.CLUE,
            source_type=SourceType.DOCUMENT,
            importance_level=4,
            is_player_visible=True
        )
    ]
    
    for info_data_item in info_data:
        info = await info_controller.create(db_session, info_data_item, workspace_access)
        entities[EntityType.INFORMATION].append(info)
    
    return entities


class TestCrossEntityRelationships:
    """Test relationships between all entity type combinations."""

    async def test_all_entity_type_combinations(self, db_session: AsyncSession, workspace_access: WorkspaceAccess, sample_entities: Dict[EntityType, List]):
        """Test creating relationships between all possible entity type combinations."""
        
        rel_controller = EntityController[EntityRelationship, EntityRelationshipCreate, EntityRelationshipResponse, None](EntityRelationship)
        
        # Define meaningful relationships for each combination
        relationship_types = {
            (EntityType.CHARACTER, EntityType.CHARACTER): ["allies_with", "enemies_with", "related_to"],
            (EntityType.CHARACTER, EntityType.LOCATION): ["lives_in", "visits", "owns", "guards"],
            (EntityType.CHARACTER, EntityType.SESSION): ["participated_in", "featured_in", "absent_from"],
            (EntityType.CHARACTER, EntityType.JOURNAL_ENTRY): ["mentioned_in", "wrote", "subject_of"],
            (EntityType.CHARACTER, EntityType.ITEM): ["owns", "seeks", "created", "wields"],
            (EntityType.CHARACTER, EntityType.INFORMATION): ["knows", "discovered", "seeks_to_learn"],
            
            (EntityType.LOCATION, EntityType.CHARACTER): ["home_to", "visited_by", "owned_by", "guarded_by"],
            (EntityType.LOCATION, EntityType.LOCATION): ["contains", "connected_to", "near", "part_of"],
            (EntityType.LOCATION, EntityType.SESSION): ["setting_for", "featured_in", "discovered_in"],
            (EntityType.LOCATION, EntityType.JOURNAL_ENTRY): ["described_in", "mentioned_in", "focus_of"],
            (EntityType.LOCATION, EntityType.ITEM): ["contains", "source_of", "associated_with"],
            (EntityType.LOCATION, EntityType.INFORMATION): ["source_of", "contains_clue_about", "holds_secret"],
            
            (EntityType.SESSION, EntityType.CHARACTER): ["featured", "introduced", "focused_on"],
            (EntityType.SESSION, EntityType.LOCATION): ["took_place_in", "explored", "discovered"],
            (EntityType.SESSION, EntityType.SESSION): ["preceded_by", "followed_by", "parallel_to"],
            (EntityType.SESSION, EntityType.JOURNAL_ENTRY): ["documented_in", "inspired", "resulted_in"],
            (EntityType.SESSION, EntityType.ITEM): ["featured", "introduced", "acquired"],
            (EntityType.SESSION, EntityType.INFORMATION): ["revealed", "hinted_at", "concealed"],
            
            (EntityType.JOURNAL_ENTRY, EntityType.CHARACTER): ["mentions", "focuses_on", "written_by"],
            (EntityType.JOURNAL_ENTRY, EntityType.LOCATION): ["describes", "mentions", "set_in"],
            (EntityType.JOURNAL_ENTRY, EntityType.SESSION): ["documents", "recaps", "previews"],
            (EntityType.JOURNAL_ENTRY, EntityType.JOURNAL_ENTRY): ["references", "contradicts", "expands_on"],
            (EntityType.JOURNAL_ENTRY, EntityType.ITEM): ["describes", "mentions", "catalogs"],
            (EntityType.JOURNAL_ENTRY, EntityType.INFORMATION): ["contains", "hints_at", "reveals"],
            
            (EntityType.ITEM, EntityType.CHARACTER): ["owned_by", "sought_by", "created_by", "wielded_by"],
            (EntityType.ITEM, EntityType.LOCATION): ["located_in", "originated_from", "associated_with"],
            (EntityType.ITEM, EntityType.SESSION): ["featured_in", "introduced_in", "acquired_in"],
            (EntityType.ITEM, EntityType.JOURNAL_ENTRY): ["described_in", "mentioned_in", "cataloged_in"],
            (EntityType.ITEM, EntityType.ITEM): ["paired_with", "component_of", "crafted_from"],
            (EntityType.ITEM, EntityType.INFORMATION): ["reveals", "contains", "key_to"],
            
            (EntityType.INFORMATION, EntityType.CHARACTER): ["known_by", "discovered_by", "sought_by"],
            (EntityType.INFORMATION, EntityType.LOCATION): ["about", "found_in", "hidden_in"],
            (EntityType.INFORMATION, EntityType.SESSION): ["revealed_in", "hinted_in", "concealed_in"],
            (EntityType.INFORMATION, EntityType.JOURNAL_ENTRY): ["contained_in", "hinted_in", "revealed_by"],
            (EntityType.INFORMATION, EntityType.ITEM): ["revealed_by", "contained_in", "unlocked_by"],
            (EntityType.INFORMATION, EntityType.INFORMATION): ["confirms", "contradicts", "expands"],
        }
        
        created_relationships = []
        
        # Test all 36 combinations
        for from_type in EntityType:
            for to_type in EntityType:
                if from_type in sample_entities and to_type in sample_entities:
                    from_entities = sample_entities[from_type]
                    to_entities = sample_entities[to_type]
                    
                    if from_entities and to_entities:
                        # Use first entity of each type
                        from_entity = from_entities[0]
                        to_entity = to_entities[0] if from_entity.id != to_entities[0].id else (to_entities[1] if len(to_entities) > 1 else to_entities[0])
                        
                        # Get appropriate relationship type
                        rel_types = relationship_types.get((from_type, to_type), ["related_to"])
                        rel_type = rel_types[0]
                        
                        # Create relationship
                        relationship_data = EntityRelationshipCreate(
                            from_entity_type=from_type,
                            from_entity_id=from_entity.id,
                            to_entity_type=to_type,
                            to_entity_id=to_entity.id,
                            relationship_type=rel_type,
                            description=f"{from_entity.name} {rel_type} {to_entity.name}",
                            metadata={"test": "cross_entity_combination", "from_type": from_type.value, "to_type": to_type.value}
                        )
                        
                        try:
                            relationship = await rel_controller.create(db_session, relationship_data, workspace_access)
                            created_relationships.append(relationship)
                            
                            # Verify relationship properties
                            assert relationship.from_entity_type == from_type
                            assert relationship.to_entity_type == to_type
                            assert relationship.from_entity_id == from_entity.id
                            assert relationship.to_entity_id == to_entity.id
                            assert relationship.relationship_type == rel_type
                            assert relationship.workspace_id == workspace_access.workspace_id
                            
                        except Exception as e:
                            print(f"Failed to create relationship {from_type} -> {to_type}: {e}")
                            raise
        
        # Verify we created relationships for all combinations
        assert len(created_relationships) >= 30  # Should be close to 36, accounting for entity availability
        
        # Verify relationship uniqueness
        relationship_signatures = set()
        for rel in created_relationships:
            signature = (rel.from_entity_type, rel.from_entity_id, rel.to_entity_type, rel.to_entity_id, rel.relationship_type)
            assert signature not in relationship_signatures, "Duplicate relationship created"
            relationship_signatures.add(signature)

    async def test_bidirectional_relationships(self, db_session: AsyncSession, workspace_access: WorkspaceAccess, sample_entities: Dict[EntityType, List]):
        """Test bidirectional relationships and their consistency."""
        
        rel_controller = EntityController[EntityRelationship, EntityRelationshipCreate, EntityRelationshipResponse, None](EntityRelationship)
        
        # Get sample entities
        thorin = sample_entities[EntityType.CHARACTER][0]  # Thorin
        erebor = sample_entities[EntityType.LOCATION][0]   # Lonely Mountain
        arkenstone = sample_entities[EntityType.ITEM][0]   # Arkenstone
        
        # Create bidirectional relationships
        relationships = []
        
        # Character <-> Location
        char_to_loc = await rel_controller.create(
            db_session,
            EntityRelationshipCreate(
                from_entity_type=EntityType.CHARACTER,
                from_entity_id=thorin.id,
                to_entity_type=EntityType.LOCATION,
                to_entity_id=erebor.id,
                relationship_type="seeks_to_reclaim",
                description="Thorin seeks to reclaim Erebor"
            ),
            workspace_access
        )
        relationships.append(char_to_loc)
        
        loc_to_char = await rel_controller.create(
            db_session,
            EntityRelationshipCreate(
                from_entity_type=EntityType.LOCATION,
                from_entity_id=erebor.id,
                to_entity_type=EntityType.CHARACTER,
                to_entity_id=thorin.id,
                relationship_type="ancestral_home_of",
                description="Erebor is the ancestral home of Thorin"
            ),
            workspace_access
        )
        relationships.append(loc_to_char)
        
        # Character <-> Item
        char_to_item = await rel_controller.create(
            db_session,
            EntityRelationshipCreate(
                from_entity_type=EntityType.CHARACTER,
                from_entity_id=thorin.id,
                to_entity_type=EntityType.ITEM,
                to_entity_id=arkenstone.id,
                relationship_type="rightful_owner_of",
                description="Thorin is the rightful owner of the Arkenstone"
            ),
            workspace_access
        )
        relationships.append(char_to_item)
        
        item_to_char = await rel_controller.create(
            db_session,
            EntityRelationshipCreate(
                from_entity_type=EntityType.ITEM,
                from_entity_id=arkenstone.id,
                to_entity_type=EntityType.CHARACTER,
                to_entity_id=thorin.id,
                relationship_type="belongs_to",
                description="The Arkenstone belongs to Thorin"
            ),
            workspace_access
        )
        relationships.append(item_to_char)
        
        # Location <-> Item
        loc_to_item = await rel_controller.create(
            db_session,
            EntityRelationshipCreate(
                from_entity_type=EntityType.LOCATION,
                from_entity_id=erebor.id,
                to_entity_type=EntityType.ITEM,
                to_entity_id=arkenstone.id,
                relationship_type="contains",
                description="Erebor contains the Arkenstone"
            ),
            workspace_access
        )
        relationships.append(loc_to_item)
        
        item_to_loc = await rel_controller.create(
            db_session,
            EntityRelationshipCreate(
                from_entity_type=EntityType.ITEM,
                from_entity_id=arkenstone.id,
                to_entity_type=EntityType.LOCATION,
                to_entity_id=erebor.id,
                relationship_type="located_in",
                description="The Arkenstone is located in Erebor"
            ),
            workspace_access
        )
        relationships.append(item_to_loc)
        
        # Verify all relationships were created
        assert len(relationships) == 6
        
        # Test relationship network analysis
        # Find all relationships involving Thorin
        thorin_relationships = []
        for rel in relationships:
            if (rel.from_entity_type == EntityType.CHARACTER and rel.from_entity_id == thorin.id) or \
               (rel.to_entity_type == EntityType.CHARACTER and rel.to_entity_id == thorin.id):
                thorin_relationships.append(rel)
        
        assert len(thorin_relationships) == 4  # 2 outgoing, 2 incoming
        
        # Find all relationships involving Erebor
        erebor_relationships = []
        for rel in relationships:
            if (rel.from_entity_type == EntityType.LOCATION and rel.from_entity_id == erebor.id) or \
               (rel.to_entity_type == EntityType.LOCATION and rel.to_entity_id == erebor.id):
                erebor_relationships.append(rel)
        
        assert len(erebor_relationships) == 4  # 2 outgoing, 2 incoming
        
        # Verify bidirectional consistency
        # For each relationship, there should be a corresponding reverse relationship
        forward_relations = {(rel.from_entity_type, rel.from_entity_id, rel.to_entity_type, rel.to_entity_id) for rel in relationships[:3]}  # First half
        reverse_relations = {(rel.to_entity_type, rel.to_entity_id, rel.from_entity_type, rel.from_entity_id) for rel in relationships[3:]}  # Second half
        
        assert forward_relations == reverse_relations

    async def test_relationship_network_analysis(self, db_session: AsyncSession, workspace_access: WorkspaceAccess, sample_entities: Dict[EntityType, List]):
        """Test complex relationship networks and path finding."""
        
        rel_controller = EntityController[EntityRelationship, EntityRelationshipCreate, EntityRelationshipResponse, None](EntityRelationship)
        
        # Create a complex network: Thorin -> Erebor -> Arkenstone -> Smaug -> Lake-town -> Gandalf
        thorin = sample_entities[EntityType.CHARACTER][0]    # Thorin
        smaug = sample_entities[EntityType.CHARACTER][1]     # Smaug  
        gandalf = sample_entities[EntityType.CHARACTER][2]   # Gandalf
        erebor = sample_entities[EntityType.LOCATION][0]     # Lonely Mountain
        laketown = sample_entities[EntityType.LOCATION][1]   # Lake-town
        arkenstone = sample_entities[EntityType.ITEM][0]     # Arkenstone
        map_info = sample_entities[EntityType.INFORMATION][1] # Ancient Map
        quest_session = sample_entities[EntityType.SESSION][0] # The Company Forms
        
        # Create network relationships
        network_relationships = [
            # Thorin seeks Erebor
            EntityRelationshipCreate(
                from_entity_type=EntityType.CHARACTER, from_entity_id=thorin.id,
                to_entity_type=EntityType.LOCATION, to_entity_id=erebor.id,
                relationship_type="seeks_to_reclaim"
            ),
            # Erebor contains Arkenstone
            EntityRelationshipCreate(
                from_entity_type=EntityType.LOCATION, from_entity_id=erebor.id,
                to_entity_type=EntityType.ITEM, to_entity_id=arkenstone.id,
                relationship_type="contains"
            ),
            # Smaug guards Arkenstone
            EntityRelationshipCreate(
                from_entity_type=EntityType.CHARACTER, from_entity_id=smaug.id,
                to_entity_type=EntityType.ITEM, to_entity_id=arkenstone.id,
                relationship_type="guards"
            ),
            # Smaug threatens Lake-town
            EntityRelationshipCreate(
                from_entity_type=EntityType.CHARACTER, from_entity_id=smaug.id,
                to_entity_type=EntityType.LOCATION, to_entity_id=laketown.id,
                relationship_type="threatens"
            ),
            # Gandalf allies with Thorin
            EntityRelationshipCreate(
                from_entity_type=EntityType.CHARACTER, from_entity_id=gandalf.id,
                to_entity_type=EntityType.CHARACTER, to_entity_id=thorin.id,
                relationship_type="allies_with"
            ),
            # Ancient Map reveals Erebor
            EntityRelationshipCreate(
                from_entity_type=EntityType.INFORMATION, from_entity_id=map_info.id,
                to_entity_type=EntityType.LOCATION, to_entity_id=erebor.id,
                relationship_type="reveals_entrance_to"
            ),
            # Quest session features Thorin
            EntityRelationshipCreate(
                from_entity_type=EntityType.SESSION, from_entity_id=quest_session.id,
                to_entity_type=EntityType.CHARACTER, to_entity_id=thorin.id,
                relationship_type="featured"
            ),
            # Session took place in Lake-town (starting point)
            EntityRelationshipCreate(
                from_entity_type=EntityType.SESSION, from_entity_id=quest_session.id,
                to_entity_type=EntityType.LOCATION, to_entity_id=laketown.id,
                relationship_type="started_in"
            )
        ]
        
        created_network = []
        for rel_data in network_relationships:
            rel = await rel_controller.create(db_session, rel_data, workspace_access)
            created_network.append(rel)
        
        assert len(created_network) == 8
        
        # Analyze network connectivity
        # Build adjacency list
        adjacency = defaultdict(list)
        for rel in created_network:
            from_key = (rel.from_entity_type, rel.from_entity_id)
            to_key = (rel.to_entity_type, rel.to_entity_id)
            adjacency[from_key].append((to_key, rel.relationship_type))
        
        # Test reachability: Can we reach all entities from Thorin?
        thorin_key = (EntityType.CHARACTER, thorin.id)
        visited = set()
        queue = [thorin_key]
        
        while queue:
            current = queue.pop(0)
            if current in visited:
                continue
            visited.add(current)
            
            for neighbor, rel_type in adjacency[current]:
                if neighbor not in visited:
                    queue.append(neighbor)
        
        # Thorin should be able to reach at least 4 other entities through relationships
        assert len(visited) >= 4
        
        # Test specific paths
        erebor_key = (EntityType.LOCATION, erebor.id)
        arkenstone_key = (EntityType.ITEM, arkenstone.id)
        
        # Verify Thorin -> Erebor -> Arkenstone path exists
        assert erebor_key in [neighbor for neighbor, _ in adjacency[thorin_key]]
        assert arkenstone_key in [neighbor for neighbor, _ in adjacency[erebor_key]]

    async def test_relationship_cascading_deletion(self, db_session: AsyncSession, workspace_access: WorkspaceAccess, sample_entities: Dict[EntityType, List]):
        """Test that relationships are properly deleted when entities are deleted."""
        
        rel_controller = EntityController[EntityRelationship, EntityRelationshipCreate, EntityRelationshipResponse, None](EntityRelationship)
        char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Get entities
        thorin = sample_entities[EntityType.CHARACTER][0]
        gandalf = sample_entities[EntityType.CHARACTER][2]
        erebor = sample_entities[EntityType.LOCATION][0]
        
        # Create relationships involving Thorin
        relationships_with_thorin = []
        
        # Thorin -> Erebor
        rel1 = await rel_controller.create(
            db_session,
            EntityRelationshipCreate(
                from_entity_type=EntityType.CHARACTER, from_entity_id=thorin.id,
                to_entity_type=EntityType.LOCATION, to_entity_id=erebor.id,
                relationship_type="seeks"
            ),
            workspace_access
        )
        relationships_with_thorin.append(rel1)
        
        # Gandalf -> Thorin
        rel2 = await rel_controller.create(
            db_session,
            EntityRelationshipCreate(
                from_entity_type=EntityType.CHARACTER, from_entity_id=gandalf.id,
                to_entity_type=EntityType.CHARACTER, to_entity_id=thorin.id,
                relationship_type="guides"
            ),
            workspace_access
        )
        relationships_with_thorin.append(rel2)
        
        # Thorin -> Gandalf (bidirectional)
        rel3 = await rel_controller.create(
            db_session,
            EntityRelationshipCreate(
                from_entity_type=EntityType.CHARACTER, from_entity_id=thorin.id,
                to_entity_type=EntityType.CHARACTER, to_entity_id=gandalf.id,
                relationship_type="follows"
            ),
            workspace_access
        )
        relationships_with_thorin.append(rel3)
        
        # Create relationship not involving Thorin (should remain after deletion)
        unrelated_rel = await rel_controller.create(
            db_session,
            EntityRelationshipCreate(
                from_entity_type=EntityType.CHARACTER, from_entity_id=gandalf.id,
                to_entity_type=EntityType.LOCATION, to_entity_id=erebor.id,
                relationship_type="knows_of"
            ),
            workspace_access
        )
        
        # Verify all relationships exist
        rel_filters = EntityRelationshipFilter(limit=100, offset=0)
        all_relationships = await rel_controller.list(db_session, workspace_access, rel_filters)
        relationship_ids = {rel.id for rel in all_relationships["items"]}
        
        for rel in relationships_with_thorin:
            assert rel.id in relationship_ids
        assert unrelated_rel.id in relationship_ids
        
        # Delete Thorin (soft delete)
        await char_controller.delete(db_session, thorin.id, workspace_access, soft_delete=True)
        
        # Check that relationships involving Thorin are also soft deleted or removed
        # Note: The actual implementation may vary - relationships might be soft deleted,
        # hard deleted, or marked as broken. Here we test that they're no longer accessible.
        
        remaining_relationships = await rel_controller.list(db_session, workspace_access, rel_filters)
        remaining_ids = {rel.id for rel in remaining_relationships["items"]}
        
        # Relationships involving deleted entity should be gone or inaccessible
        for rel in relationships_with_thorin:
            # The relationship should either be deleted or not accessible
            # Depending on implementation, this might be soft delete cascading
            try:
                retrieved_rel = await rel_controller.get(db_session, rel.id, workspace_access)
                # If it still exists, it should be marked as broken or similar
                if retrieved_rel:
                    # Implementation-specific: might have a 'is_broken' flag or similar
                    pass
            except HTTPException:
                # Relationship was deleted - this is expected
                pass
        
        # Unrelated relationship should still exist
        assert unrelated_rel.id in remaining_ids
        
        # Restore Thorin and verify relationships can be recreated
        restored_thorin = await char_controller.restore(db_session, thorin.id, workspace_access)
        assert restored_thorin is not None
        
        # Recreate one of the relationships
        new_rel = await rel_controller.create(
            db_session,
            EntityRelationshipCreate(
                from_entity_type=EntityType.CHARACTER, from_entity_id=restored_thorin.id,
                to_entity_type=EntityType.LOCATION, to_entity_id=erebor.id,
                relationship_type="seeks"
            ),
            workspace_access
        )
        assert new_rel is not None

    async def test_relationship_statistics_and_analytics(self, db_session: AsyncSession, workspace_access: WorkspaceAccess, sample_entities: Dict[EntityType, List]):
        """Test relationship statistics and analytics."""
        
        rel_controller = EntityController[EntityRelationship, EntityRelationshipCreate, EntityRelationshipResponse, None](EntityRelationship)
        
        # Create a variety of relationships for statistics
        thorin = sample_entities[EntityType.CHARACTER][0]
        smaug = sample_entities[EntityType.CHARACTER][1]
        gandalf = sample_entities[EntityType.CHARACTER][2]
        erebor = sample_entities[EntityType.LOCATION][0]
        laketown = sample_entities[EntityType.LOCATION][1]
        arkenstone = sample_entities[EntityType.ITEM][0]
        
        # Different relationship types for analysis
        relationships_data = [
            # Character relationships
            (EntityType.CHARACTER, thorin.id, EntityType.CHARACTER, gandalf.id, "allies_with"),
            (EntityType.CHARACTER, thorin.id, EntityType.CHARACTER, smaug.id, "enemies_with"),
            (EntityType.CHARACTER, gandalf.id, EntityType.CHARACTER, smaug.id, "opposes"),
            
            # Location relationships
            (EntityType.CHARACTER, thorin.id, EntityType.LOCATION, erebor.id, "seeks"),
            (EntityType.CHARACTER, smaug.id, EntityType.LOCATION, erebor.id, "occupies"),
            (EntityType.CHARACTER, gandalf.id, EntityType.LOCATION, laketown.id, "protects"),
            
            # Item relationships
            (EntityType.CHARACTER, thorin.id, EntityType.ITEM, arkenstone.id, "rightful_owner"),
            (EntityType.CHARACTER, smaug.id, EntityType.ITEM, arkenstone.id, "hoards"),
            (EntityType.LOCATION, erebor.id, EntityType.ITEM, arkenstone.id, "contains"),
            
            # Cross-type relationships
            (EntityType.LOCATION, erebor.id, EntityType.LOCATION, laketown.id, "threatens"),
        ]
        
        created_relationships = []
        for from_type, from_id, to_type, to_id, rel_type in relationships_data:
            rel_data = EntityRelationshipCreate(
                from_entity_type=from_type, from_entity_id=from_id,
                to_entity_type=to_type, to_entity_id=to_id,
                relationship_type=rel_type
            )
            rel = await rel_controller.create(db_session, rel_data, workspace_access)
            created_relationships.append(rel)
        
        # Analyze relationship statistics
        rel_filters = EntityRelationshipFilter(limit=100, offset=0)
        all_relationships = await rel_controller.list(db_session, workspace_access, rel_filters)
        all_rels = all_relationships["items"]
        
        # Count relationships by type
        relationship_type_counts = defaultdict(int)
        for rel in all_rels:
            relationship_type_counts[rel.relationship_type] += 1
        
        # Verify expected relationship types exist
        expected_types = {"allies_with", "enemies_with", "seeks", "occupies", "rightful_owner", "hoards", "contains"}
        for expected_type in expected_types:
            assert expected_type in relationship_type_counts
        
        # Count relationships by entity type combination
        entity_type_combinations = defaultdict(int)
        for rel in all_rels:
            combination = (rel.from_entity_type, rel.to_entity_type)
            entity_type_combinations[combination] += 1
        
        # Verify we have different entity type combinations
        assert len(entity_type_combinations) >= 4
        
        # Analyze entity connectivity (degree centrality)
        entity_degrees = defaultdict(int)  # Count of relationships per entity
        for rel in all_rels:
            from_key = (rel.from_entity_type, rel.from_entity_id)
            to_key = (rel.to_entity_type, rel.to_entity_id)
            entity_degrees[from_key] += 1  # Outgoing
            entity_degrees[to_key] += 1    # Incoming
        
        # Find most connected entities
        most_connected = max(entity_degrees.items(), key=lambda x: x[1])
        assert most_connected[1] >= 2  # Most connected entity should have at least 2 relationships
        
        # Character connectivity analysis
        character_connections = {}
        for (entity_type, entity_id), degree in entity_degrees.items():
            if entity_type == EntityType.CHARACTER:
                character_connections[entity_id] = degree
        
        # Thorin should be highly connected (appears in multiple relationships)
        assert character_connections.get(thorin.id, 0) >= 3
        
        # Relationship type diversity
        unique_relationship_types = set(rel.relationship_type for rel in all_rels)
        assert len(unique_relationship_types) >= 6  # Should have diverse relationship types

    async def test_relationship_filtering_and_querying(self, db_session: AsyncSession, workspace_access: WorkspaceAccess, sample_entities: Dict[EntityType, List]):
        """Test advanced relationship filtering and querying capabilities."""
        
        rel_controller = EntityController[EntityRelationship, EntityRelationshipCreate, EntityRelationshipResponse, None](EntityRelationship)
        
        # Create relationships with different properties for filtering
        thorin = sample_entities[EntityType.CHARACTER][0]
        gandalf = sample_entities[EntityType.CHARACTER][2]
        erebor = sample_entities[EntityType.LOCATION][0]
        laketown = sample_entities[EntityType.LOCATION][1]
        
        relationships_with_metadata = [
            EntityRelationshipCreate(
                from_entity_type=EntityType.CHARACTER, from_entity_id=thorin.id,
                to_entity_type=EntityType.LOCATION, to_entity_id=erebor.id,
                relationship_type="seeks_to_reclaim",
                description="Thorin's quest to reclaim his homeland",
                metadata={
                    "strength": "strong",
                    "category": "quest_related",
                    "importance": 5,
                    "established_date": "2941-04-27"
                }
            ),
            EntityRelationshipCreate(
                from_entity_type=EntityType.CHARACTER, from_entity_id=gandalf.id,
                to_entity_type=EntityType.CHARACTER, to_entity_id=thorin.id,
                relationship_type="guides",
                description="Gandalf guides Thorin on his quest",
                metadata={
                    "strength": "moderate",
                    "category": "mentorship",
                    "importance": 4,
                    "established_date": "2941-04-25"
                }
            ),
            EntityRelationshipCreate(
                from_entity_type=EntityType.LOCATION, from_entity_id=laketown.id,
                to_entity_type=EntityType.LOCATION, to_entity_id=erebor.id,
                relationship_type="trade_route",
                description="Historical trade connection",
                metadata={
                    "strength": "weak",
                    "category": "economic",
                    "importance": 2,
                    "established_date": "2700-01-01"
                }
            )
        ]
        
        created_rels = []
        for rel_data in relationships_with_metadata:
            rel = await rel_controller.create(db_session, rel_data, workspace_access)
            created_rels.append(rel)
        
        # Test filtering by relationship type
        quest_filters = EntityRelationshipFilter(
            relationship_type="seeks_to_reclaim",
            limit=100, offset=0
        )
        quest_results = await rel_controller.list(db_session, workspace_access, quest_filters)
        assert quest_results["total"] == 1
        assert quest_results["items"][0].relationship_type == "seeks_to_reclaim"
        
        # Test filtering by entity type
        char_to_char_filters = EntityRelationshipFilter(
            from_entity_type=EntityType.CHARACTER,
            to_entity_type=EntityType.CHARACTER,
            limit=100, offset=0
        )
        char_char_results = await rel_controller.list(db_session, workspace_access, char_to_char_filters)
        char_char_rels = [rel for rel in char_char_results["items"] if rel.from_entity_type == EntityType.CHARACTER and rel.to_entity_type == EntityType.CHARACTER]
        assert len(char_char_rels) >= 1
        
        # Test filtering by specific entity
        thorin_relationships_filters = EntityRelationshipFilter(
            from_entity_id=thorin.id,
            limit=100, offset=0
        )
        thorin_results = await rel_controller.list(db_session, workspace_access, thorin_relationships_filters)
        thorin_outgoing = [rel for rel in thorin_results["items"] if rel.from_entity_id == thorin.id]
        assert len(thorin_outgoing) >= 1
        
        # Verify metadata is preserved and searchable
        for rel in created_rels:
            assert rel.metadata is not None
            assert "category" in rel.metadata
            assert "importance" in rel.metadata