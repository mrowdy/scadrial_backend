import pytest
from uuid import uuid4
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException
from datetime import datetime, timezone, date

from app.models.user import User
from app.models.workspace import Workspace
from app.models.campaign import (
    EntityRelationship, EntityType, Character, CharacterType, 
    Location, LocationType, Item, ItemType, ItemRarity,
    Information, InformationType, JournalEntry, JournalEntryType,
    Session, SessionStatus
)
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


class TestEntityRelationshipCRUD:
    """Test EntityRelationship CRUD operations."""
    
    async def test_create_character_lives_in_location(self, db_session: AsyncSession, test_user: User):
        """Test creating a relationship between character and location."""
        # Create workspace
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
        
        # Create entities with explicit IDs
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
        await db_session.refresh(character)
        await db_session.refresh(location)
        
        # Create controller and relationship
        controller = RelationshipController(db_session, workspace_id)
        workspace_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        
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
        
        assert relationship.from_entity_type == EntityType.CHARACTER
        assert relationship.from_entity_id == character_id
        assert relationship.to_entity_type == EntityType.LOCATION
        assert relationship.to_entity_id == location_id
        assert relationship.relationship_type == "lives_in"
        assert relationship.workspace_id == workspace_id
    
    async def test_create_character_owns_item(self, db_session: AsyncSession, test_user: User):
        """Test creating ownership relationship between character and item."""
        # Create workspace
        workspace_id = uuid4()
        workspace = Workspace(
            id=workspace_id,
            name="Test Campaign",
            owner_id=test_user.id,
            settings={}
        )
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        
        # Create entities
        character_id = uuid4()
        character = Character(
            id=character_id,
            workspace_id=workspace_id,
            name="Frodo",
            character_type=CharacterType.PC,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        db_session.add(character)
        
        item_id = uuid4()
        item = Item(
            id=item_id,
            workspace_id=workspace_id,
            name="Sting",
            item_type=ItemType.WEAPON,
            rarity=ItemRarity.RARE,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        db_session.add(item)
        await db_session.commit()
        await db_session.refresh(character)
        await db_session.refresh(item)
        
        # Create relationship
        controller = RelationshipController(db_session, workspace_id)
        workspace_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=character_id,
            to_entity_type=EntityType.ITEM,
            to_entity_id=item_id,
            relationship_type="owns"
        )
        
        relationship = await controller.create_relationship(
            db_session, relationship_data, workspace_access
        )
        
        assert relationship.from_entity_type == EntityType.CHARACTER
        assert relationship.to_entity_type == EntityType.ITEM
        assert relationship.relationship_type == "owns"
    
    async def test_create_information_about_character(self, db_session: AsyncSession, test_user: User):
        """Test creating relationship between information and character."""
        # Create workspace
        workspace_id = uuid4()
        workspace = Workspace(
            id=workspace_id,
            name="Test Campaign",
            owner_id=test_user.id,
            settings={}
        )
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        
        # Create entities
        character_id = uuid4()
        character = Character(
            id=character_id,
            workspace_id=workspace_id,
            name="Sauron",
            character_type=CharacterType.NPC,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        db_session.add(character)
        
        info_id = uuid4()
        info = Information(
            id=info_id,
            workspace_id=workspace_id,
            title="Dark Lord's Weakness",
            content="Sauron fears the return of Isildur's heir",
            info_type=InformationType.SECRET,
            importance_level=5,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        db_session.add(info)
        await db_session.commit()
        await db_session.refresh(character)
        await db_session.refresh(info)
        
        # Create relationship
        controller = RelationshipController(db_session, workspace_id)
        workspace_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.INFORMATION,
            from_entity_id=info_id,
            to_entity_type=EntityType.CHARACTER,
            to_entity_id=character_id,
            relationship_type="about"
        )
        
        relationship = await controller.create_relationship(
            db_session, relationship_data, workspace_access
        )
        
        assert relationship.from_entity_type == EntityType.INFORMATION
        assert relationship.to_entity_type == EntityType.CHARACTER
        assert relationship.relationship_type == "about"


class TestRelationshipValidation:
    """Test relationship validation and error handling."""
    
    async def test_create_relationship_with_nonexistent_from_entity(self, db_session: AsyncSession, test_user: User):
        """Test creating relationship with non-existent from entity."""
        # Create workspace and location
        workspace_id = uuid4()
        workspace = Workspace(
            id=workspace_id,
            name="Test Campaign",
            owner_id=test_user.id,
            settings={}
        )
        db_session.add(workspace)
        
        location_id = uuid4()
        location = Location(
            id=location_id,
            workspace_id=workspace_id,
            name="Rivendell",
            location_type=LocationType.CITY,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        db_session.add(location)
        await db_session.commit()
        await db_session.refresh(workspace)
        await db_session.refresh(location)
        
        # Try to create relationship with fake character
        controller = RelationshipController(db_session, workspace_id)
        workspace_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        
        fake_character_id = uuid4()
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=fake_character_id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=location_id,
            relationship_type="lives_in"
        )
        
        with pytest.raises(HTTPException) as exc_info:
            await controller.create_relationship(
                db_session, relationship_data, workspace_access
            )
        
        assert exc_info.value.status_code == 404
        assert "Character not found" in exc_info.value.detail
    
    async def test_create_relationship_with_nonexistent_to_entity(self, db_session: AsyncSession, test_user: User):
        """Test creating relationship with non-existent to entity."""
        # Create workspace and character
        workspace_id = uuid4()
        workspace = Workspace(
            id=workspace_id,
            name="Test Campaign",
            owner_id=test_user.id,
            settings={}
        )
        db_session.add(workspace)
        
        character_id = uuid4()
        character = Character(
            id=character_id,
            workspace_id=workspace_id,
            name="Aragorn",
            character_type=CharacterType.PC,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        db_session.add(character)
        await db_session.commit()
        await db_session.refresh(workspace)
        await db_session.refresh(character)
        
        # Try to create relationship with fake location
        controller = RelationshipController(db_session, workspace_id)
        workspace_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        
        fake_location_id = uuid4()
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=character_id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=fake_location_id,
            relationship_type="lives_in"
        )
        
        with pytest.raises(HTTPException) as exc_info:
            await controller.create_relationship(
                db_session, relationship_data, workspace_access
            )
        
        assert exc_info.value.status_code == 404
        assert "Location not found" in exc_info.value.detail
    
    async def test_create_relationship_with_invalid_entity_type(self, db_session: AsyncSession, test_user: User):
        """Test validation with invalid entity type."""
        workspace_id = uuid4()
        workspace = Workspace(
            id=workspace_id,
            name="Test Campaign",
            owner_id=test_user.id,
            settings={}
        )
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        
        controller = RelationshipController(db_session, workspace_id)
        workspace_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        
        with pytest.raises(HTTPException) as exc_info:
            await controller._validate_entity_exists(
                db_session, "invalid_type", uuid4(), workspace_access
            )
        
        assert exc_info.value.status_code == 400
        assert "Invalid entity type" in exc_info.value.detail


class TestRelationshipQueries:
    """Test querying relationships."""
    
    async def test_get_entity_relationships(self, db_session: AsyncSession, test_user: User):
        """Test getting all relationships for an entity."""
        # Create workspace
        workspace_id = uuid4()
        workspace = Workspace(
            id=workspace_id,
            name="Test Campaign",
            owner_id=test_user.id,
            settings={}
        )
        db_session.add(workspace)
        
        # Create entities
        character_id = uuid4()
        character = Character(
            id=character_id,
            workspace_id=workspace_id,
            name="Legolas",
            character_type=CharacterType.PC,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        db_session.add(character)
        
        location_id = uuid4()
        location = Location(
            id=location_id,
            workspace_id=workspace_id,
            name="Mirkwood",
            location_type=LocationType.REGION,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        db_session.add(location)
        
        item_id = uuid4()
        item = Item(
            id=item_id,
            workspace_id=workspace_id,
            name="Elven Bow",
            item_type=ItemType.WEAPON,
            rarity=ItemRarity.UNCOMMON,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        db_session.add(item)
        await db_session.commit()
        await db_session.refresh(workspace)
        await db_session.refresh(character)
        await db_session.refresh(location)
        await db_session.refresh(item)
        
        # Create multiple relationships
        controller = RelationshipController(db_session, workspace_id)
        workspace_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        
        relationships_data = [
            (EntityType.LOCATION, location_id, "comes_from"),
            (EntityType.ITEM, item_id, "wields")
        ]
        
        for to_type, to_id, rel_type in relationships_data:
            relationship_data = EntityRelationshipCreate(
                from_entity_type=EntityType.CHARACTER,
                from_entity_id=character_id,
                to_entity_type=to_type,
                to_entity_id=to_id,
                relationship_type=rel_type
            )
            await controller.create_relationship(
                db_session, relationship_data, workspace_access
            )
        
        # Get all relationships for the character
        relationships = await controller.get_entity_relationships(
            db_session, EntityType.CHARACTER.value, character_id, workspace_access
        )
        
        assert len(relationships) == 2
        relationship_types = [rel.relationship_type for rel in relationships]
        assert "comes_from" in relationship_types
        assert "wields" in relationship_types
    
    async def test_get_relationships_as_target(self, db_session: AsyncSession, test_user: User):
        """Test getting relationships where entity is the target."""
        # Create workspace
        workspace_id = uuid4()
        workspace = Workspace(
            id=workspace_id,
            name="Test Campaign",
            owner_id=test_user.id,
            settings={}
        )
        db_session.add(workspace)
        
        # Create entities
        character_id = uuid4()
        character = Character(
            id=character_id,
            workspace_id=workspace_id,
            name="Boromir",
            character_type=CharacterType.PC,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        db_session.add(character)
        
        location_id = uuid4()
        location = Location(
            id=location_id,
            workspace_id=workspace_id,
            name="Gondor",
            location_type=LocationType.REGION,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        db_session.add(location)
        await db_session.commit()
        await db_session.refresh(workspace)
        await db_session.refresh(character)
        await db_session.refresh(location)
        
        # Create relationship where location is the target
        controller = RelationshipController(db_session, workspace_id)
        workspace_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=character_id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=location_id,
            relationship_type="protects"
        )
        await controller.create_relationship(
            db_session, relationship_data, workspace_access
        )
        
        # Get relationships for the location (as target)
        relationships = await controller.get_entity_relationships(
            db_session, EntityType.LOCATION.value, location_id, workspace_access
        )
        
        assert len(relationships) == 1
        assert relationships[0].relationship_type == "protects"
        assert relationships[0].to_entity_id == location_id
        assert relationships[0].from_entity_id == character_id


class TestRelationshipDeletion:
    """Test relationship deletion."""
    
    async def test_delete_relationship(self, db_session: AsyncSession, test_user: User):
        """Test deleting a relationship."""
        # Create workspace
        workspace_id = uuid4()
        workspace = Workspace(
            id=workspace_id,
            name="Test Campaign",
            owner_id=test_user.id,
            settings={}
        )
        db_session.add(workspace)
        
        # Create entities
        character_id = uuid4()
        character = Character(
            id=character_id,
            workspace_id=workspace_id,
            name="Gimli",
            character_type=CharacterType.PC,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        db_session.add(character)
        
        location_id = uuid4()
        location = Location(
            id=location_id,
            workspace_id=workspace_id,
            name="Mines of Moria",
            location_type=LocationType.DUNGEON,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        db_session.add(location)
        await db_session.commit()
        await db_session.refresh(workspace)
        await db_session.refresh(character)
        await db_session.refresh(location)
        
        # Create relationship
        controller = RelationshipController(db_session, workspace_id)
        workspace_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=character_id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=location_id,
            relationship_type="explores"
        )
        relationship = await controller.create_relationship(
            db_session, relationship_data, workspace_access
        )
        relationship_id = relationship.id
        
        # Delete the relationship
        success = await controller.delete_relationship(
            db_session, relationship_id, workspace_access
        )
        
        assert success == True
        
        # Verify relationship is deleted
        relationships = await controller.get_entity_relationships(
            db_session, EntityType.CHARACTER.value, character_id, workspace_access
        )
        assert len(relationships) == 0
    
    async def test_delete_nonexistent_relationship(self, db_session: AsyncSession, test_user: User):
        """Test deleting a non-existent relationship."""
        workspace_id = uuid4()
        workspace = Workspace(
            id=workspace_id,
            name="Test Campaign",
            owner_id=test_user.id,
            settings={}
        )
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        
        controller = RelationshipController(db_session, workspace_id)
        workspace_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        
        fake_relationship_id = uuid4()
        
        with pytest.raises(HTTPException) as exc_info:
            await controller.delete_relationship(
                db_session, fake_relationship_id, workspace_access
            )
        
        assert exc_info.value.status_code == 404
        assert "Relationship not found" in exc_info.value.detail


class TestRelationshipTypes:
    """Test different relationship types and patterns."""
    
    async def test_common_relationship_types(self, db_session: AsyncSession, test_user: User):
        """Test creating relationships with common relationship types."""
        # Create workspace
        workspace_id = uuid4()
        workspace = Workspace(
            id=workspace_id,
            name="Test Campaign",
            owner_id=test_user.id,
            settings={}
        )
        db_session.add(workspace)
        
        # Create entities
        character_id = uuid4()
        character = Character(
            id=character_id,
            workspace_id=workspace_id,
            name="Samwise",
            character_type=CharacterType.PC,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        db_session.add(character)
        
        location_id = uuid4()
        location = Location(
            id=location_id,
            workspace_id=workspace_id,
            name="The Shire",
            location_type=LocationType.REGION,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        db_session.add(location)
        
        item_id = uuid4()
        item = Item(
            id=item_id,
            workspace_id=workspace_id,
            name="Lembas Bread",
            item_type=ItemType.CONSUMABLE,
            rarity=ItemRarity.UNCOMMON,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        db_session.add(item)
        await db_session.commit()
        await db_session.refresh(workspace)
        await db_session.refresh(character)
        await db_session.refresh(location)
        await db_session.refresh(item)
        
        controller = RelationshipController(db_session, workspace_id)
        workspace_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        
        relationship_types = [
            (EntityType.CHARACTER, character_id, EntityType.LOCATION, location_id, "lives_in"),
            (EntityType.CHARACTER, character_id, EntityType.ITEM, item_id, "carries"),
            (EntityType.ITEM, item_id, EntityType.LOCATION, location_id, "found_in"),
        ]
        
        created_relationships = []
        for from_type, from_id, to_type, to_id, rel_type in relationship_types:
            relationship_data = EntityRelationshipCreate(
                from_entity_type=from_type,
                from_entity_id=from_id,
                to_entity_type=to_type,
                to_entity_id=to_id,
                relationship_type=rel_type
            )
            
            relationship = await controller.create_relationship(
                db_session, relationship_data, workspace_access
            )
            created_relationships.append(relationship)
            assert relationship.relationship_type == rel_type
        
        assert len(created_relationships) == 3
    
    async def test_bidirectional_relationships(self, db_session: AsyncSession, test_user: User):
        """Test creating bidirectional relationships."""
        # Create workspace
        workspace_id = uuid4()
        workspace = Workspace(
            id=workspace_id,
            name="Test Campaign",
            owner_id=test_user.id,
            settings={}
        )
        db_session.add(workspace)
        
        # Create entities
        character_id = uuid4()
        character = Character(
            id=character_id,
            workspace_id=workspace_id,
            name="Elrond",
            character_type=CharacterType.NPC,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        db_session.add(character)
        
        location_id = uuid4()
        location = Location(
            id=location_id,
            workspace_id=workspace_id,
            name="Rivendell",
            location_type=LocationType.CITY,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        db_session.add(location)
        await db_session.commit()
        await db_session.refresh(workspace)
        await db_session.refresh(character)
        await db_session.refresh(location)
        
        controller = RelationshipController(db_session, workspace_id)
        workspace_access = WorkspaceAccess(workspace, WorkspaceRole.OWNER)
        
        # Character rules location
        relationship1_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=character_id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=location_id,
            relationship_type="rules"
        )
        
        # Location is ruled by character  
        relationship2_data = EntityRelationshipCreate(
            from_entity_type=EntityType.LOCATION,
            from_entity_id=location_id,
            to_entity_type=EntityType.CHARACTER,
            to_entity_id=character_id,
            relationship_type="ruled_by"
        )
        
        rel1 = await controller.create_relationship(
            db_session, relationship1_data, workspace_access
        )
        rel2 = await controller.create_relationship(
            db_session, relationship2_data, workspace_access
        )
        
        # Get relationships for character
        char_relationships = await controller.get_entity_relationships(
            db_session, EntityType.CHARACTER.value, character_id, workspace_access
        )
        
        # Get relationships for location
        loc_relationships = await controller.get_entity_relationships(
            db_session, EntityType.LOCATION.value, location_id, workspace_access
        )
        
        assert len(char_relationships) == 2  # Both relationships should appear
        assert len(loc_relationships) == 2   # Both relationships should appear
        
        char_rel_types = [rel.relationship_type for rel in char_relationships]
        loc_rel_types = [rel.relationship_type for rel in loc_relationships]
        
        assert "rules" in char_rel_types
        assert "ruled_by" in char_rel_types
        assert "rules" in loc_rel_types
        assert "ruled_by" in loc_rel_types