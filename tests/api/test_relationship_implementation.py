"""
Comprehensive tests for EntityRelationship CRUD operations, cross-entity validation, 
relationship querying, and workspace isolation.
"""
import pytest
from uuid import uuid4, UUID
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException
from httpx import AsyncClient

from app.models.campaign import (
    EntityRelationship, Character, Location, Session, JournalEntry, Item, Information,
    CharacterType, LocationType, SessionStatus, JournalEntryType, ItemType, ItemRarity,
    InformationType, SourceType, EntityType
)
from app.api.controllers.campaign import RelationshipController
from app.api.schemas_dir.campaign import EntityRelationshipCreate
from app.core.dependencies import WorkspaceAccess
# Removed TestDataFactory import - not available


@pytest.fixture
async def test_user(db_session: AsyncSession):
    """Create a test user."""
    from app.models.user import User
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
async def test_workspace(db_session: AsyncSession, test_user):
    """Create a test workspace."""
    from app.models.workspace import Workspace
    workspace = Workspace(
        name="Test Campaign",
        description="A test campaign workspace",
        owner_id=test_user.id,
        settings={"theme": "dark"}
    )
    db_session.add(workspace)
    await db_session.commit() 
    await db_session.refresh(workspace)
    return workspace


@pytest.fixture
async def workspace_access(test_workspace):
    """Create a workspace access object."""
    from app.models.workspace import WorkspaceRole
    return WorkspaceAccess(
        workspace=test_workspace,
        role=WorkspaceRole.OWNER
    )


class TestRelationshipController:
    """Test RelationshipController functionality with cross-entity validation and workspace isolation."""
    
    @pytest.fixture
    async def relationship_controller(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Create a RelationshipController instance."""
        return RelationshipController(db_session, workspace_access.workspace_id)
    
    @pytest.fixture
    async def sample_entities(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Create sample entities for testing relationships."""
        entities = {}
        
        # Create a character
        character = Character(
            workspace_id=workspace_access.workspace_id,
            name="Test Hero",
            character_type=CharacterType.PC,
            description="A brave adventurer"
        )
        db_session.add(character)
        
        # Create a location
        location = Location(
            workspace_id=workspace_access.workspace_id,
            name="Tavern",
            location_type=LocationType.BUILDING,
            description="A cozy inn"
        )
        db_session.add(location)
        
        # Create a session
        session = Session(
            workspace_id=workspace_access.workspace_id,
            title="First Adventure",
            status=SessionStatus.PLANNED,
            description="The beginning"
        )
        db_session.add(session)
        
        # Create a journal entry
        journal = JournalEntry(
            workspace_id=workspace_access.workspace_id,
            title="Important Event",
            content="Something significant happened",
            entry_type=JournalEntryType.GENERAL
        )
        db_session.add(journal)
        
        # Create an item
        item = Item(
            workspace_id=workspace_access.workspace_id,
            name="Magic Sword",
            item_type=ItemType.WEAPON,
            rarity=ItemRarity.RARE,
            description="A glowing blade"
        )
        db_session.add(item)
        
        # Create information
        info = Information(
            workspace_id=workspace_access.workspace_id,
            title="Secret Knowledge",
            content="The king has a dark secret",
            info_type=InformationType.SECRET,
            importance_level=5
        )
        db_session.add(info)
        
        await db_session.commit()
        await db_session.refresh(character)
        await db_session.refresh(location)
        await db_session.refresh(session)
        await db_session.refresh(journal)
        await db_session.refresh(item)
        await db_session.refresh(info)
        
        entities["character"] = character
        entities["location"] = location
        entities["session"] = session
        entities["journal"] = journal
        entities["item"] = item
        entities["information"] = info
        
        return entities
    
    @pytest.fixture 
    async def other_workspace_entities(self, db_session: AsyncSession):
        """Create entities in a different workspace for isolation testing."""
        other_workspace_id = uuid4()
        
        character = Character(
            workspace_id=other_workspace_id,
            name="Other Character",
            character_type=CharacterType.NPC,
            description="From another workspace"
        )
        db_session.add(character)
        
        location = Location(
            workspace_id=other_workspace_id,
            name="Other Location",
            location_type=LocationType.CITY,
            description="From another workspace"
        )
        db_session.add(location)
        
        await db_session.commit()
        await db_session.refresh(character)
        await db_session.refresh(location)
        
        return {
            "workspace_id": other_workspace_id,
            "character": character,
            "location": location
        }


class TestRelationshipCRUD(TestRelationshipController):
    """Test basic CRUD operations for relationships."""
    
    async def test_create_relationship_success(
        self, 
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ):
        """Test creating a relationship between two entities."""
        character = sample_entities["character"]
        location = sample_entities["location"]
        
        # Store IDs upfront to avoid lazy loading issues
        character_id = character.id
        location_id = location.id
        
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=character_id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=location_id,
            relationship_type="lives_in"
        )
        
        relationship = await relationship_controller.create_relationship(
            db_session, relationship_data, workspace_access
        )
        
        assert relationship is not None
        assert relationship.workspace_id == workspace_access.workspace_id
        assert relationship.from_entity_type == EntityType.CHARACTER
        assert relationship.from_entity_id == character_id
        assert relationship.to_entity_type == EntityType.LOCATION
        assert relationship.to_entity_id == location_id
        assert relationship.relationship_type == "lives_in"
        assert relationship.created_at is not None
    
    async def test_create_relationship_invalid_from_entity(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ):
        """Test creating relationship with invalid from_entity_id."""
        location = sample_entities["location"]
        
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=uuid4(),  # Non-existent character
            to_entity_type=EntityType.LOCATION,
            to_entity_id=location.id,
            relationship_type="lives_in"
        )
        
        with pytest.raises(HTTPException) as exc_info:
            await relationship_controller.create_relationship(
                db_session, relationship_data, workspace_access
            )
        
        assert exc_info.value.status_code == 404
        assert "Character not found" in str(exc_info.value.detail)
    
    async def test_create_relationship_invalid_to_entity(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ):
        """Test creating relationship with invalid to_entity_id."""
        character = sample_entities["character"]
        
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=character.id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=uuid4(),  # Non-existent location  
            relationship_type="lives_in"
        )
        
        with pytest.raises(HTTPException) as exc_info:
            await relationship_controller.create_relationship(
                db_session, relationship_data, workspace_access
            )
        
        assert exc_info.value.status_code == 404
        assert "Location not found" in str(exc_info.value.detail)
    
    async def test_create_relationship_invalid_entity_type(
        self,
        relationship_controller: RelationshipController, 
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ):
        """Test creating relationship with invalid entity type."""
        character = sample_entities["character"]
        location = sample_entities["location"]
        
        # This should raise a Pydantic validation error since we're using enum validation
        from pydantic import ValidationError
        with pytest.raises(ValidationError):  # Pydantic validation error
            relationship_data = EntityRelationshipCreate(
                from_entity_type="invalid_type",  # Invalid entity type
                from_entity_id=character.id,
                to_entity_type=EntityType.LOCATION,
                to_entity_id=location.id,
                relationship_type="lives_in"
            )
    
    async def test_get_entity_relationships(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ):
        """Test getting all relationships for a specific entity."""
        character = sample_entities["character"]
        location = sample_entities["location"]
        item = sample_entities["item"]
        
        # Store IDs upfront to avoid lazy loading issues
        character_id = character.id
        location_id = location.id
        item_id = item.id
        
        # Create multiple relationships for character
        rel1_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=character_id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=location_id,
            relationship_type="lives_in"
        )
        
        rel2_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=character_id,  
            to_entity_type=EntityType.ITEM,
            to_entity_id=item_id,
            relationship_type="owns"
        )
        
        # Bidirectional relationship (character as "to" entity)
        rel3_data = EntityRelationshipCreate(
            from_entity_type=EntityType.ITEM,
            from_entity_id=item_id,
            to_entity_type=EntityType.CHARACTER,
            to_entity_id=character_id,
            relationship_type="owned_by"
        )
        
        await relationship_controller.create_relationship(db_session, rel1_data, workspace_access)
        await relationship_controller.create_relationship(db_session, rel2_data, workspace_access)
        await relationship_controller.create_relationship(db_session, rel3_data, workspace_access)
        
        # Get all relationships for character
        relationships = await relationship_controller.get_entity_relationships(
            db_session, EntityType.CHARACTER.value, character_id, workspace_access
        )
        
        assert len(relationships) == 3
        
        # Verify all relationships involve the character
        for rel in relationships:
            assert (
                (rel.from_entity_type == EntityType.CHARACTER and rel.from_entity_id == character_id) or
                (rel.to_entity_type == EntityType.CHARACTER and rel.to_entity_id == character_id)
            )
    
    async def test_delete_relationship(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ): 
        """Test deleting a relationship."""
        character = sample_entities["character"]
        location = sample_entities["location"]
        
        # Store IDs upfront to avoid lazy loading issues
        character_id = character.id
        location_id = location.id
        
        # Create relationship
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=character_id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=location_id,
            relationship_type="lives_in"
        )
        
        relationship = await relationship_controller.create_relationship(
            db_session, relationship_data, workspace_access
        )
        
        # Store relationship ID to avoid lazy loading issues
        relationship_id = relationship.id
        
        # Delete relationship
        result = await relationship_controller.delete_relationship(
            db_session, relationship_id, workspace_access
        )
        
        assert result is True
        
        # Verify relationship is deleted
        relationships = await relationship_controller.get_entity_relationships(
            db_session, EntityType.CHARACTER.value, character_id, workspace_access
        )
        assert len(relationships) == 0
    
    async def test_delete_nonexistent_relationship(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess
    ):
        """Test deleting a non-existent relationship."""
        with pytest.raises(HTTPException) as exc_info:
            await relationship_controller.delete_relationship(
                db_session, uuid4(), workspace_access
            )
        
        assert exc_info.value.status_code == 404
        assert "Relationship not found" in str(exc_info.value.detail)


class TestCrossEntityValidation(TestRelationshipController):
    """Test cross-entity validation ensures referenced entities exist."""
    
    async def test_validate_all_entity_types(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ):
        """Test creating relationships between all entity types."""
        entity_pairs = [
            ("character", EntityType.CHARACTER, "location", EntityType.LOCATION, "visits"),
            ("character", EntityType.CHARACTER, "session", EntityType.SESSION, "appears_in"),
            ("character", EntityType.CHARACTER, "journal", EntityType.JOURNAL, "mentioned_in"),
            ("character", EntityType.CHARACTER, "item", EntityType.ITEM, "owns"),
            ("character", EntityType.CHARACTER, "information", EntityType.INFORMATION, "knows"),
            ("location", EntityType.LOCATION, "session", EntityType.SESSION, "setting_for"),
            ("location", EntityType.LOCATION, "journal", EntityType.JOURNAL, "described_in"),
            ("location", EntityType.LOCATION, "item", EntityType.ITEM, "contains"),
            ("location", EntityType.LOCATION, "information", EntityType.INFORMATION, "source_of"),
            ("session", EntityType.SESSION, "journal", EntityType.JOURNAL, "recorded_in"),
            ("session", EntityType.SESSION, "item", EntityType.ITEM, "features"),
            ("session", EntityType.SESSION, "information", EntityType.INFORMATION, "reveals"),
            ("journal", EntityType.JOURNAL, "item", EntityType.ITEM, "mentions"),
            ("journal", EntityType.JOURNAL, "information", EntityType.INFORMATION, "records"),
            ("item", EntityType.ITEM, "information", EntityType.INFORMATION, "reveals")
        ]
        
        for from_key, from_type, to_key, to_type, rel_type in entity_pairs:
            from_entity = sample_entities[from_key]
            to_entity = sample_entities[to_key]
            
            relationship_data = EntityRelationshipCreate(
                from_entity_type=from_type,
                from_entity_id=from_entity.id,
                to_entity_type=to_type,
                to_entity_id=to_entity.id,
                relationship_type=rel_type
            )
            
            relationship = await relationship_controller.create_relationship(
                db_session, relationship_data, workspace_access
            )
            
            assert relationship is not None
            assert relationship.from_entity_type == from_type
            assert relationship.to_entity_type == to_type
            assert relationship.relationship_type == rel_type
    
    async def test_cross_workspace_validation_failure(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict,
        other_workspace_entities: dict
    ):
        """Test that entities from different workspaces cannot be linked."""
        character = sample_entities["character"]  # Current workspace
        other_location = other_workspace_entities["location"]  # Different workspace
        
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=character.id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=other_location.id,  # From different workspace
            relationship_type="visits"
        )
        
        with pytest.raises(HTTPException) as exc_info:
            await relationship_controller.create_relationship(
                db_session, relationship_data, workspace_access
            )
        
        assert exc_info.value.status_code == 404
        assert "Location not found" in str(exc_info.value.detail)
    
    async def test_deleted_entity_validation_failure(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ):
        """Test that soft-deleted entities cannot be used in relationships."""
        character = sample_entities["character"]
        location = sample_entities["location"]
        
        # Soft delete the location
        location.deleted_at = datetime.now(timezone.utc)
        await db_session.commit()
        
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=character.id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=location.id,
            relationship_type="visits"
        )
        
        with pytest.raises(HTTPException) as exc_info:
            await relationship_controller.create_relationship(
                db_session, relationship_data, workspace_access
            )
        
        assert exc_info.value.status_code == 404
        assert "Location not found" in str(exc_info.value.detail)


class TestRelationshipQuerying(TestRelationshipController):
    """Test relationship querying and filtering functionality."""
    
    async def test_get_relationships_by_type(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ):
        """Test filtering relationships by relationship type."""
        character = sample_entities["character"]
        location = sample_entities["location"]
        item = sample_entities["item"]
        
        # Create relationships with different types
        relationships_data = [
            EntityRelationshipCreate(
                from_entity_type=EntityType.CHARACTER,
                from_entity_id=character.id,
                to_entity_type=EntityType.LOCATION,
                to_entity_id=location.id,
                relationship_type="lives_in"
            ),
            EntityRelationshipCreate(
                from_entity_type=EntityType.CHARACTER,
                from_entity_id=character.id,
                to_entity_type=EntityType.ITEM,
                to_entity_id=item.id,
                relationship_type="owns"
            ),
            EntityRelationshipCreate(
                from_entity_type=EntityType.LOCATION,
                from_entity_id=location.id,
                to_entity_type=EntityType.ITEM,
                to_entity_id=item.id,
                relationship_type="contains"
            )
        ]
        
        for rel_data in relationships_data:
            await relationship_controller.create_relationship(
                db_session, rel_data, workspace_access
            )
        
        # Get relationships by type
        owns_relationships = await relationship_controller.get_relationships_by_type(
            db_session, "owns", workspace_access
        )
        
        assert len(owns_relationships) == 1
        assert owns_relationships[0].relationship_type == "owns"
        
        contains_relationships = await relationship_controller.get_relationships_by_type(
            db_session, "contains", workspace_access
        )
        
        assert len(contains_relationships) == 1
        assert contains_relationships[0].relationship_type == "contains"
    
    async def test_get_relationship_types(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ):
        """Test getting all unique relationship types in workspace."""
        character = sample_entities["character"]
        location = sample_entities["location"]
        item = sample_entities["item"]
        
        # Create relationships with different types
        relationship_types = ["lives_in", "owns", "contains", "visits", "owns"]  # "owns" appears twice
        
        for i, rel_type in enumerate(relationship_types[:4]):  # Only create 4 relationships
            from_entity = character if i % 2 == 0 else location
            to_entity = location if i % 2 == 0 else item
            from_type = EntityType.CHARACTER if i % 2 == 0 else EntityType.LOCATION
            to_type = EntityType.LOCATION if i % 2 == 0 else EntityType.ITEM
            
            rel_data = EntityRelationshipCreate(
                from_entity_type=from_type,
                from_entity_id=from_entity.id,
                to_entity_type=to_type,
                to_entity_id=to_entity.id,
                relationship_type=rel_type
            )
            
            await relationship_controller.create_relationship(
                db_session, rel_data, workspace_access
            )
        
        # Get unique relationship types
        types = await relationship_controller.get_relationship_types(
            db_session, workspace_access
        )
        
        assert set(types) == {"lives_in", "owns", "contains", "visits"}
        assert len(types) == 4  # Should be unique
    
    async def test_get_relationship_stats(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ):
        """Test getting relationship statistics for workspace."""
        character = sample_entities["character"]
        location = sample_entities["location"]
        item = sample_entities["item"]
        
        # Create various relationships
        relationships_data = [
            (character.id, EntityType.CHARACTER, location.id, EntityType.LOCATION, "lives_in"),
            (character.id, EntityType.CHARACTER, item.id, EntityType.ITEM, "owns"),
            (character.id, EntityType.CHARACTER, item.id, EntityType.ITEM, "owns"),  # Duplicate type
            (location.id, EntityType.LOCATION, item.id, EntityType.ITEM, "contains")
        ]
        
        for from_id, from_type, to_id, to_type, rel_type in relationships_data:
            rel_data = EntityRelationshipCreate(
                from_entity_type=from_type,
                from_entity_id=from_id,
                to_entity_type=to_type,
                to_entity_id=to_id,
                relationship_type=rel_type
            )
            
            await relationship_controller.create_relationship(
                db_session, rel_data, workspace_access
            )
        
        # Get statistics
        stats = await relationship_controller.get_relationship_stats(
            db_session, workspace_access
        )
        
        assert stats["total_relationships"] == 4
        assert stats["by_relationship_type"]["owns"] == 2
        assert stats["by_relationship_type"]["lives_in"] == 1
        assert stats["by_relationship_type"]["contains"] == 1
        
        # Check entity combination stats
        assert "character_to_location" in stats["by_entity_combination"]
        assert "character_to_item" in stats["by_entity_combination"]
        assert "location_to_item" in stats["by_entity_combination"]


class TestNetworkAndPathFinding(TestRelationshipController):
    """Test network analysis and path finding functionality."""
    
    async def test_find_shortest_path_direct(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ):
        """Test finding shortest path between directly connected entities."""
        character = sample_entities["character"]
        location = sample_entities["location"]
        
        # Create direct relationship
        rel_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=character.id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=location.id,
            relationship_type="lives_in"
        )
        
        await relationship_controller.create_relationship(
            db_session, rel_data, workspace_access
        )
        
        # Find path
        path = await relationship_controller.find_shortest_path(
            db_session,
            EntityType.CHARACTER.value,
            character.id,
            EntityType.LOCATION.value,
            location.id,
            workspace_access
        )
        
        assert len(path) == 1
        assert path[0].relationship_type == "lives_in"
    
    async def test_find_shortest_path_indirect(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ):
        """Test finding shortest path between indirectly connected entities."""
        character = sample_entities["character"]
        location = sample_entities["location"]
        item = sample_entities["item"]
        
        # Create indirect path: character -> location -> item
        rel1_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=character.id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=location.id,
            relationship_type="lives_in"
        )
        
        rel2_data = EntityRelationshipCreate(
            from_entity_type=EntityType.LOCATION,
            from_entity_id=location.id,
            to_entity_type=EntityType.ITEM,
            to_entity_id=item.id,
            relationship_type="contains"
        )
        
        await relationship_controller.create_relationship(db_session, rel1_data, workspace_access)
        await relationship_controller.create_relationship(db_session, rel2_data, workspace_access)
        
        # Find path from character to item
        path = await relationship_controller.find_shortest_path(
            db_session,
            EntityType.CHARACTER.value,
            character.id,
            EntityType.ITEM.value,
            item.id,
            workspace_access
        )
        
        assert len(path) == 2
        assert path[0].relationship_type == "lives_in"
        assert path[1].relationship_type == "contains"
    
    async def test_find_shortest_path_no_connection(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ):
        """Test finding path between unconnected entities."""
        character = sample_entities["character"]
        item = sample_entities["item"]
        
        # No relationships created - entities are not connected
        
        path = await relationship_controller.find_shortest_path(
            db_session,
            EntityType.CHARACTER.value,
            character.id,
            EntityType.ITEM.value,
            item.id,
            workspace_access
        )
        
        assert len(path) == 0  # No path found
    
    async def test_find_shortest_path_same_entity(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ):
        """Test finding path to same entity."""
        character = sample_entities["character"]
        
        path = await relationship_controller.find_shortest_path(
            db_session,
            EntityType.CHARACTER.value,
            character.id,
            EntityType.CHARACTER.value,
            character.id,
            workspace_access
        )
        
        assert len(path) == 0  # Same entity, no path needed
    
    async def test_get_entity_network(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ):
        """Test getting entity network within specified depth."""
        character = sample_entities["character"]
        location = sample_entities["location"]
        item = sample_entities["item"]
        journal = sample_entities["journal"]
        
        # Create network: character -> location -> item
        #                character -> journal
        relationships_data = [
            (character.id, EntityType.CHARACTER, location.id, EntityType.LOCATION, "lives_in"),
            (character.id, EntityType.CHARACTER, journal.id, EntityType.JOURNAL, "wrote"),
            (location.id, EntityType.LOCATION, item.id, EntityType.ITEM, "contains")
        ]
        
        for from_id, from_type, to_id, to_type, rel_type in relationships_data:
            rel_data = EntityRelationshipCreate(
                from_entity_type=from_type,
                from_entity_id=from_id,
                to_entity_type=to_type,
                to_entity_id=to_id,
                relationship_type=rel_type
            )
            
            await relationship_controller.create_relationship(
                db_session, rel_data, workspace_access
            )
        
        # Get network with depth 1 (immediate connections only)
        network = await relationship_controller.get_entity_network(
            db_session,
            EntityType.CHARACTER.value,
            character.id,
            workspace_access,
            depth=1
        )
        
        # Should include character, location, and journal (depth 1)
        # but not item (depth 2)
        assert len(network["entities"]) == 3
        assert f"character:{character.id}" in network["entities"]
        assert f"location:{location.id}" in network["entities"]
        assert f"journal:{journal.id}" in network["entities"]
        assert f"item:{item.id}" not in network["entities"]
        
        assert len(network["relationships"]) == 2
        
        # Get network with depth 2 (should include item)
        network_depth_2 = await relationship_controller.get_entity_network(
            db_session,
            EntityType.CHARACTER.value,
            character.id,
            workspace_access,
            depth=2
        )
        
        assert len(network_depth_2["entities"]) == 4
        assert f"item:{item.id}" in network_depth_2["entities"]
        assert len(network_depth_2["relationships"]) == 3


class TestRelationshipDuplication(TestRelationshipController):
    """Test relationship duplication functionality."""
    
    async def test_duplicate_entity_relationships(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ):
        """Test duplicating relationships from one entity to another."""
        character1 = sample_entities["character"]
        location = sample_entities["location"]
        item = sample_entities["item"]
        
        # Create another character
        character2 = Character(
            workspace_id=workspace_access.workspace_id,
            name="Second Hero",
            character_type=CharacterType.PC,
            description="Another adventurer"
        )
        db_session.add(character2)
        await db_session.commit()
        await db_session.refresh(character2)
        
        # Create relationships for character1
        relationships_data = [
            (character1.id, EntityType.CHARACTER, location.id, EntityType.LOCATION, "lives_in"),
            (character1.id, EntityType.CHARACTER, item.id, EntityType.ITEM, "owns"),
            (location.id, EntityType.LOCATION, character1.id, EntityType.CHARACTER, "houses")
        ]
        
        for from_id, from_type, to_id, to_type, rel_type in relationships_data:
            rel_data = EntityRelationshipCreate(
                from_entity_type=from_type,
                from_entity_id=from_id,
                to_entity_type=to_type,
                to_entity_id=to_id,
                relationship_type=rel_type
            )
            
            await relationship_controller.create_relationship(
                db_session, rel_data, workspace_access
            )
        
        # Duplicate relationships to character2
        duplicated = await relationship_controller.duplicate_entity_relationships(
            db_session,
            EntityType.CHARACTER.value,
            character1.id,
            EntityType.CHARACTER.value,
            character2.id,
            workspace_access
        )
        
        assert len(duplicated) == 3
        
        # Verify character2 now has similar relationships
        char2_relationships = await relationship_controller.get_entity_relationships(
            db_session, EntityType.CHARACTER.value, character2.id, workspace_access
        )
        
        assert len(char2_relationships) == 3
        
        # Check that relationship types are preserved
        rel_types = {rel.relationship_type for rel in char2_relationships}
        assert "lives_in" in rel_types
        assert "owns" in rel_types
        assert "houses" in rel_types
    
    async def test_duplicate_relationships_filtered_by_type(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ):
        """Test duplicating only specific relationship types."""
        character1 = sample_entities["character"]
        location = sample_entities["location"]
        item = sample_entities["item"]
        
        # Create another character
        character2 = Character(
            workspace_id=workspace_access.workspace_id,
            name="Third Hero",
            character_type=CharacterType.PC,
            description="Yet another adventurer"
        )
        db_session.add(character2)
        await db_session.commit()
        await db_session.refresh(character2)
        
        # Create multiple relationships for character1
        relationships_data = [
            (character1.id, EntityType.CHARACTER, location.id, EntityType.LOCATION, "lives_in"),
            (character1.id, EntityType.CHARACTER, item.id, EntityType.ITEM, "owns"),
            (character1.id, EntityType.CHARACTER, location.id, EntityType.LOCATION, "visits")
        ]
        
        for from_id, from_type, to_id, to_type, rel_type in relationships_data:
            rel_data = EntityRelationshipCreate(
                from_entity_type=from_type,
                from_entity_id=from_id,
                to_entity_type=to_type,
                to_entity_id=to_id,
                relationship_type=rel_type
            )
            
            await relationship_controller.create_relationship(
                db_session, rel_data, workspace_access
            )
        
        # Duplicate only "owns" relationships
        duplicated = await relationship_controller.duplicate_entity_relationships(
            db_session,
            EntityType.CHARACTER.value,
            character1.id,
            EntityType.CHARACTER.value,
            character2.id,
            workspace_access,
            relationship_types=["owns"]
        )
        
        assert len(duplicated) == 1
        assert duplicated[0].relationship_type == "owns"
        
        # Verify character2 only has the "owns" relationship
        char2_relationships = await relationship_controller.get_entity_relationships(
            db_session, EntityType.CHARACTER.value, character2.id, workspace_access
        )
        
        assert len(char2_relationships) == 1
        assert char2_relationships[0].relationship_type == "owns"


class TestWorkspaceIsolation(TestRelationshipController):
    """Test workspace isolation for relationships."""
    
    async def test_relationships_isolated_by_workspace(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict,
        other_workspace_entities: dict
    ):
        """Test that relationships are properly isolated by workspace."""
        character = sample_entities["character"]
        location = sample_entities["location"]
        
        # Create relationship in current workspace
        rel_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=character.id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=location.id,
            relationship_type="lives_in"
        )
        
        relationship = await relationship_controller.create_relationship(
            db_session, rel_data, workspace_access
        )
        
        # Create controller for other workspace
        other_controller = RelationshipController(
            db_session, other_workspace_entities["workspace_id"]
        )
        
        # Get relationships from other workspace (should be empty)
        other_workspace_access = WorkspaceAccess(
            workspace_id=other_workspace_entities["workspace_id"],
            workspace_name="Other",
            role="admin"
        )
        
        other_relationships = await other_controller.get_entity_relationships(
            db_session,
            EntityType.CHARACTER.value,
            character.id,  # Same character ID but different workspace
            other_workspace_access
        )
        
        assert len(other_relationships) == 0
        
        # Try to delete relationship from other workspace (should fail)
        with pytest.raises(HTTPException) as exc_info:
            await other_controller.delete_relationship(
                db_session, relationship.id, other_workspace_access
            )
        
        assert exc_info.value.status_code == 404
        assert "Relationship not found" in str(exc_info.value.detail)
    
    async def test_relationship_stats_isolated_by_workspace(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict,
        other_workspace_entities: dict
    ):
        """Test that relationship statistics are workspace-isolated."""
        character = sample_entities["character"]
        location = sample_entities["location"]
        
        # Create relationship in current workspace
        rel_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=character.id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=location.id,
            relationship_type="lives_in"
        )
        
        await relationship_controller.create_relationship(
            db_session, rel_data, workspace_access
        )
        
        # Get stats for current workspace
        stats = await relationship_controller.get_relationship_stats(
            db_session, workspace_access
        )
        
        assert stats["total_relationships"] == 1
        
        # Get stats for other workspace (should be empty)
        other_controller = RelationshipController(
            db_session, other_workspace_entities["workspace_id"]
        )
        
        other_workspace_access = WorkspaceAccess(
            workspace_id=other_workspace_entities["workspace_id"],
            workspace_name="Other",
            role="admin"
        )
        
        other_stats = await other_controller.get_relationship_stats(
            db_session, other_workspace_access
        )
        
        assert other_stats["total_relationships"] == 0
    
    async def test_relationship_types_isolated_by_workspace(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict,
        other_workspace_entities: dict
    ):
        """Test that relationship types are workspace-isolated."""
        character = sample_entities["character"]
        location = sample_entities["location"]
        
        # Create relationship in current workspace
        rel_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=character.id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=location.id,
            relationship_type="unique_relationship_type"
        )
        
        await relationship_controller.create_relationship(
            db_session, rel_data, workspace_access
        )
        
        # Get relationship types for current workspace
        types = await relationship_controller.get_relationship_types(
            db_session, workspace_access
        )
        
        assert "unique_relationship_type" in types
        
        # Get relationship types for other workspace (should not include our type)
        other_controller = RelationshipController(
            db_session, other_workspace_entities["workspace_id"]
        )
        
        other_workspace_access = WorkspaceAccess(
            workspace_id=other_workspace_entities["workspace_id"],
            workspace_name="Other",
            role="admin"
        )
        
        other_types = await other_controller.get_relationship_types(
            db_session, other_workspace_access
        )
        
        assert "unique_relationship_type" not in other_types


class TestRelationshipEdgeCases(TestRelationshipController):
    """Test edge cases and error conditions."""
    
    async def test_self_relationship(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ):
        """Test creating a self-relationship (entity relating to itself)."""
        character = sample_entities["character"]
        
        # Create self-relationship
        rel_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=character.id,
            to_entity_type=EntityType.CHARACTER,
            to_entity_id=character.id,
            relationship_type="self_reflection"
        )
        
        relationship = await relationship_controller.create_relationship(
            db_session, rel_data, workspace_access
        )
        
        assert relationship is not None
        assert relationship.from_entity_id == relationship.to_entity_id
        assert relationship.relationship_type == "self_reflection"
    
    async def test_duplicate_relationship_handling(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ):
        """Test handling of duplicate relationships (should be allowed due to database constraints)."""
        character = sample_entities["character"]
        location = sample_entities["location"]
        
        # Create first relationship
        rel_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=character.id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=location.id,
            relationship_type="lives_in"
        )
        
        rel1 = await relationship_controller.create_relationship(
            db_session, rel_data, workspace_access
        )
        
        # Try to create duplicate relationship (should fail due to unique constraint)
        with pytest.raises(Exception):  # Database constraint violation
            await relationship_controller.create_relationship(
                db_session, rel_data, workspace_access
            )
    
    async def test_bidirectional_relationship_search(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ):
        """Test that bidirectional relationships are found correctly."""
        character = sample_entities["character"]
        location = sample_entities["location"]
        
        # Create relationship from character to location
        rel_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=character.id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=location.id,
            relationship_type="visits"
        )
        
        await relationship_controller.create_relationship(
            db_session, rel_data, workspace_access
        )
        
        # Search from character perspective
        char_relationships = await relationship_controller.get_entity_relationships(
            db_session, EntityType.CHARACTER.value, character.id, workspace_access
        )
        
        assert len(char_relationships) == 1
        assert char_relationships[0].relationship_type == "visits"
        
        # Search from location perspective (should also find the relationship)
        loc_relationships = await relationship_controller.get_entity_relationships(
            db_session, EntityType.LOCATION.value, location.id, workspace_access
        )
        
        assert len(loc_relationships) == 1
        assert loc_relationships[0].relationship_type == "visits"
        
        # Both should be the same relationship
        assert char_relationships[0].id == loc_relationships[0].id
    
    async def test_max_depth_path_finding(
        self,
        relationship_controller: RelationshipController,
        db_session: AsyncSession,
        workspace_access: WorkspaceAccess,
        sample_entities: dict
    ):
        """Test path finding with maximum depth limit."""
        character = sample_entities["character"]
        location = sample_entities["location"]
        item = sample_entities["item"]
        journal = sample_entities["journal"]
        info = sample_entities["information"]
        session = sample_entities["session"]
        
        # Create a long chain: character -> location -> item -> journal -> info -> session
        relationships_data = [
            (character.id, EntityType.CHARACTER, location.id, EntityType.LOCATION, "visits"),
            (location.id, EntityType.LOCATION, item.id, EntityType.ITEM, "contains"),
            (item.id, EntityType.ITEM, journal.id, EntityType.JOURNAL, "mentioned_in"),
            (journal.id, EntityType.JOURNAL, info.id, EntityType.INFORMATION, "reveals"),
            (info.id, EntityType.INFORMATION, session.id, EntityType.SESSION, "discovered_in")
        ]
        
        for from_id, from_type, to_id, to_type, rel_type in relationships_data:
            rel_data = EntityRelationshipCreate(
                from_entity_type=from_type,
                from_entity_id=from_id,
                to_entity_type=to_type,
                to_entity_id=to_id,
                relationship_type=rel_type
            )
            
            await relationship_controller.create_relationship(
                db_session, rel_data, workspace_access
            )
        
        # Try to find path with max_depth of 3 (should not reach session)
        path = await relationship_controller.find_shortest_path(
            db_session,
            EntityType.CHARACTER.value,
            character.id,
            EntityType.SESSION.value,
            session.id,
            workspace_access,
            max_depth=3
        )
        
        assert len(path) == 0  # Path is too long, should not be found
        
        # Try with higher max_depth (should find the path)
        path_full = await relationship_controller.find_shortest_path(
            db_session,
            EntityType.CHARACTER.value,
            character.id,
            EntityType.SESSION.value,
            session.id,
            workspace_access,
            max_depth=6
        )
        
        assert len(path_full) == 5  # Should find the full path