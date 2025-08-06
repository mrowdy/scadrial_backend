import pytest
from uuid import uuid4, UUID
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException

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
from datetime import date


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
    """Create a test workspace."""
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
async def relationship_controller(db_session: AsyncSession, test_workspace: Workspace):
    """Create a relationship controller."""
    return RelationshipController(db_session, test_workspace.id)


@pytest.fixture
async def workspace_access(test_workspace: Workspace):
    """Create workspace access for testing."""
    return WorkspaceAccess(test_workspace, WorkspaceRole.OWNER)


async def create_test_character(db_session: AsyncSession, workspace_id: UUID) -> Character:
    """Create a test character."""
    from datetime import datetime, timezone
    
    character = Character(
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
    return character


async def create_test_location(db_session: AsyncSession, workspace_id: UUID) -> Location:
    """Create a test location."""
    from datetime import datetime, timezone
    
    location = Location(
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
    return location


async def create_test_item(db_session: AsyncSession, workspace_id: UUID) -> Item:
    """Create a test item."""
    from datetime import datetime, timezone
    
    item = Item(
        workspace_id=workspace_id,
        name="Sting",
        description="A magical elven blade",
        item_type=ItemType.WEAPON,
        rarity=ItemRarity.RARE,
        properties={"damage": "1d6+1", "magical": True},
        value_gp=5000,
        weight_lbs=2.0,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    db_session.add(item)
    await db_session.commit()
    await db_session.refresh(item)
    return item


async def create_test_information(db_session: AsyncSession, workspace_id: UUID) -> Information:
    """Create a test information piece."""
    from datetime import datetime, timezone
    
    info = Information(
        workspace_id=workspace_id,
        title="The Ring's Location",
        content="The One Ring was lost in the river after the battle",
        info_type=InformationType.SECRET,
        importance_level=5,
        is_player_visible=False,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    db_session.add(info)
    await db_session.commit()
    await db_session.refresh(info)
    return info


async def create_test_journal(db_session: AsyncSession, workspace_id: UUID) -> JournalEntry:
    """Create a test journal entry."""
    from datetime import datetime, timezone
    
    journal = JournalEntry(
        workspace_id=workspace_id,
        title="The Council Meeting",
        content="The fellowship was formed at the council of Elrond",
        entry_type=JournalEntryType.WORLD_EVENT,
        entry_date=date.today(),
        is_major_event=True,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    db_session.add(journal)
    await db_session.commit()
    await db_session.refresh(journal)
    return journal


async def create_test_session(db_session: AsyncSession, workspace_id: UUID) -> Session:
    """Create a test session."""
    from datetime import datetime, timezone
    
    session = Session(
        workspace_id=workspace_id,
        title="Session 1: The Journey Begins",
        description="The fellowship sets out from Rivendell",
        session_date=date.today(),
        status=SessionStatus.COMPLETED,
        session_number=1,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    db_session.add(session)
    await db_session.commit()
    await db_session.refresh(session)
    return session


class TestRelationshipCRUD:
    """Test EntityRelationship CRUD operations."""
    
    async def test_create_character_lives_in_location(
        self, 
        relationship_controller: RelationshipController,
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession,
        test_workspace: Workspace
    ):
        """Test creating a relationship between character and location."""
        # Create test entities
        test_character = await create_test_character(db_session, test_workspace.id)
        test_location = await create_test_location(db_session, test_workspace.id)
        
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=test_character.id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=test_location.id,
            relationship_type="lives_in"
        )
        
        relationship = await relationship_controller.create_relationship(
            db_session, relationship_data, workspace_access
        )
        
        assert relationship.from_entity_type == EntityType.CHARACTER
        assert relationship.from_entity_id == test_character.id
        assert relationship.to_entity_type == EntityType.LOCATION
        assert relationship.to_entity_id == test_location.id
        assert relationship.relationship_type == "lives_in"
        assert relationship.workspace_id == test_workspace.id
    
    async def test_create_character_owns_item(
        self, 
        relationship_controller: RelationshipController,
        test_character: Character,
        test_item: Item,
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test creating ownership relationship between character and item."""
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=test_character.id,
            to_entity_type=EntityType.ITEM,
            to_entity_id=test_item.id,
            relationship_type="owns"
        )
        
        relationship = await relationship_controller.create_relationship(
            db_session, relationship_data, workspace_access
        )
        
        assert relationship.from_entity_type == EntityType.CHARACTER
        assert relationship.to_entity_type == EntityType.ITEM
        assert relationship.relationship_type == "owns"
    
    async def test_create_information_about_character(
        self, 
        relationship_controller: RelationshipController,
        test_information: Information,
        test_character: Character,
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test creating relationship between information and character."""
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.INFORMATION,
            from_entity_id=test_information.id,
            to_entity_type=EntityType.CHARACTER,
            to_entity_id=test_character.id,
            relationship_type="about"
        )
        
        relationship = await relationship_controller.create_relationship(
            db_session, relationship_data, workspace_access
        )
        
        assert relationship.from_entity_type == EntityType.INFORMATION
        assert relationship.to_entity_type == EntityType.CHARACTER
        assert relationship.relationship_type == "about"
    
    async def test_create_session_takes_place_at_location(
        self, 
        relationship_controller: RelationshipController,
        test_session: Session,
        test_location: Location,
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test creating relationship between session and location."""
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.SESSION,
            from_entity_id=test_session.id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=test_location.id,
            relationship_type="takes_place_at"
        )
        
        relationship = await relationship_controller.create_relationship(
            db_session, relationship_data, workspace_access
        )
        
        assert relationship.from_entity_type == EntityType.SESSION
        assert relationship.to_entity_type == EntityType.LOCATION
        assert relationship.relationship_type == "takes_place_at"
    
    async def test_create_journal_mentions_character(
        self, 
        relationship_controller: RelationshipController,
        test_journal: JournalEntry,
        test_character: Character,
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test creating relationship between journal and character."""
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.JOURNAL,
            from_entity_id=test_journal.id,
            to_entity_type=EntityType.CHARACTER,
            to_entity_id=test_character.id,
            relationship_type="mentions"
        )
        
        relationship = await relationship_controller.create_relationship(
            db_session, relationship_data, workspace_access
        )
        
        assert relationship.from_entity_type == EntityType.JOURNAL
        assert relationship.to_entity_type == EntityType.CHARACTER
        assert relationship.relationship_type == "mentions"


class TestRelationshipTypes:
    """Test different relationship types."""
    
    async def test_common_relationship_types(
        self, 
        relationship_controller: RelationshipController,
        test_character: Character,
        test_location: Location,
        test_item: Item,
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test creating relationships with common relationship types."""
        relationship_types = [
            ("lives_in", EntityType.CHARACTER, test_character.id, EntityType.LOCATION, test_location.id),
            ("owns", EntityType.CHARACTER, test_character.id, EntityType.ITEM, test_item.id),
            ("located_in", EntityType.ITEM, test_item.id, EntityType.LOCATION, test_location.id),
            ("rules", EntityType.CHARACTER, test_character.id, EntityType.LOCATION, test_location.id),
            ("knows_about", EntityType.CHARACTER, test_character.id, EntityType.LOCATION, test_location.id)
        ]
        
        created_relationships = []
        for rel_type, from_type, from_id, to_type, to_id in relationship_types:
            relationship_data = EntityRelationshipCreate(
                from_entity_type=from_type,
                from_entity_id=from_id,
                to_entity_type=to_type,
                to_entity_id=to_id,
                relationship_type=rel_type
            )
            
            relationship = await relationship_controller.create_relationship(
                db_session, relationship_data, workspace_access
            )
            created_relationships.append(relationship)
            assert relationship.relationship_type == rel_type
        
        assert len(created_relationships) == 5
    
    def test_relationship_type_validation(self):
        """Test that relationship types are properly validated."""
        # Test empty relationship type
        with pytest.raises(Exception):  # Should raise validation error
            EntityRelationshipCreate(
                from_entity_type=EntityType.CHARACTER,
                from_entity_id=uuid4(),
                to_entity_type=EntityType.LOCATION,
                to_entity_id=uuid4(),
                relationship_type=""
            )
        
        # Test too long relationship type
        with pytest.raises(Exception):  # Should raise validation error
            EntityRelationshipCreate(
                from_entity_type=EntityType.CHARACTER,
                from_entity_id=uuid4(),
                to_entity_type=EntityType.LOCATION,
                to_entity_id=uuid4(),
                relationship_type="a" * 101  # Too long
            )


class TestEntityValidation:
    """Test entity existence validation."""
    
    async def test_create_relationship_with_nonexistent_from_entity(
        self, 
        relationship_controller: RelationshipController,
        test_location: Location,
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test creating relationship with non-existent from entity."""
        fake_character_id = uuid4()
        
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=fake_character_id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=test_location.id,
            relationship_type="lives_in"
        )
        
        with pytest.raises(HTTPException) as exc_info:
            await relationship_controller.create_relationship(
                db_session, relationship_data, workspace_access
            )
        
        assert exc_info.value.status_code == 404
        assert "Character not found" in exc_info.value.detail
    
    async def test_create_relationship_with_nonexistent_to_entity(
        self, 
        relationship_controller: RelationshipController,
        test_character: Character,
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test creating relationship with non-existent to entity."""
        fake_location_id = uuid4()
        
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=test_character.id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=fake_location_id,
            relationship_type="lives_in"
        )
        
        with pytest.raises(HTTPException) as exc_info:
            await relationship_controller.create_relationship(
                db_session, relationship_data, workspace_access
            )
        
        assert exc_info.value.status_code == 404
        assert "Location not found" in exc_info.value.detail
    
    async def test_create_relationship_with_invalid_entity_type(
        self, 
        relationship_controller: RelationshipController,
        test_character: Character,
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test creating relationship with invalid entity type."""
        # This test would require modifying the EntityRelationshipCreate to allow invalid types
        # For now, we'll test the validation logic directly in the controller
        
        with pytest.raises(HTTPException) as exc_info:
            await relationship_controller._validate_entity_exists(
                db_session, "invalid_type", test_character.id, workspace_access
            )
        
        assert exc_info.value.status_code == 400
        assert "Invalid entity type" in exc_info.value.detail


class TestRelationshipQueries:
    """Test querying relationships."""
    
    async def test_get_entity_relationships(
        self, 
        relationship_controller: RelationshipController,
        test_character: Character,
        test_location: Location,
        test_item: Item,
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test getting all relationships for an entity."""
        # Create multiple relationships for the character
        relationships_data = [
            (EntityType.LOCATION, test_location.id, "lives_in"),
            (EntityType.ITEM, test_item.id, "owns")
        ]
        
        for to_type, to_id, rel_type in relationships_data:
            relationship_data = EntityRelationshipCreate(
                from_entity_type=EntityType.CHARACTER,
                from_entity_id=test_character.id,
                to_entity_type=to_type,
                to_entity_id=to_id,
                relationship_type=rel_type
            )
            await relationship_controller.create_relationship(
                db_session, relationship_data, workspace_access
            )
        
        # Get all relationships for the character
        relationships = await relationship_controller.get_entity_relationships(
            db_session, EntityType.CHARACTER.value, test_character.id, workspace_access
        )
        
        assert len(relationships) == 2
        relationship_types = [rel.relationship_type for rel in relationships]
        assert "lives_in" in relationship_types
        assert "owns" in relationship_types
    
    async def test_get_relationships_as_target(
        self, 
        relationship_controller: RelationshipController,
        test_character: Character,
        test_location: Location,
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test getting relationships where entity is the target."""
        # Create relationship where location is the target
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=test_character.id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=test_location.id,
            relationship_type="lives_in"
        )
        await relationship_controller.create_relationship(
            db_session, relationship_data, workspace_access
        )
        
        # Get relationships for the location (as target)
        relationships = await relationship_controller.get_entity_relationships(
            db_session, EntityType.LOCATION.value, test_location.id, workspace_access
        )
        
        assert len(relationships) == 1
        assert relationships[0].relationship_type == "lives_in"
        assert relationships[0].to_entity_id == test_location.id
        assert relationships[0].from_entity_id == test_character.id


class TestRelationshipDeletion:
    """Test relationship deletion."""
    
    async def test_delete_relationship(
        self, 
        relationship_controller: RelationshipController,
        test_character: Character,
        test_location: Location,
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test deleting a relationship."""
        # Create relationship
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=test_character.id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=test_location.id,
            relationship_type="lives_in"
        )
        relationship = await relationship_controller.create_relationship(
            db_session, relationship_data, workspace_access
        )
        relationship_id = relationship.id
        
        # Delete the relationship
        success = await relationship_controller.delete_relationship(
            db_session, relationship_id, workspace_access
        )
        
        assert success == True
        
        # Verify relationship is deleted
        relationships = await relationship_controller.get_entity_relationships(
            db_session, EntityType.CHARACTER.value, test_character.id, workspace_access
        )
        assert len(relationships) == 0
    
    async def test_delete_nonexistent_relationship(
        self, 
        relationship_controller: RelationshipController,
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test deleting a non-existent relationship."""
        fake_relationship_id = uuid4()
        
        with pytest.raises(HTTPException) as exc_info:
            await relationship_controller.delete_relationship(
                db_session, fake_relationship_id, workspace_access
            )
        
        assert exc_info.value.status_code == 404
        assert "Relationship not found" in exc_info.value.detail


class TestComplexRelationships:
    """Test complex relationship scenarios."""
    
    async def test_bidirectional_relationships(
        self, 
        relationship_controller: RelationshipController,
        test_character: Character,
        test_location: Location,
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test creating bidirectional relationships."""
        # Character lives in location
        relationship1_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=test_character.id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=test_location.id,
            relationship_type="lives_in"
        )
        
        # Location is home to character  
        relationship2_data = EntityRelationshipCreate(
            from_entity_type=EntityType.LOCATION,
            from_entity_id=test_location.id,
            to_entity_type=EntityType.CHARACTER,
            to_entity_id=test_character.id,
            relationship_type="is_home_to"
        )
        
        rel1 = await relationship_controller.create_relationship(
            db_session, relationship1_data, workspace_access
        )
        rel2 = await relationship_controller.create_relationship(
            db_session, relationship2_data, workspace_access
        )
        
        # Get relationships for character
        char_relationships = await relationship_controller.get_entity_relationships(
            db_session, EntityType.CHARACTER.value, test_character.id, workspace_access
        )
        
        # Get relationships for location
        loc_relationships = await relationship_controller.get_entity_relationships(
            db_session, EntityType.LOCATION.value, test_location.id, workspace_access
        )
        
        assert len(char_relationships) == 2  # Both relationships should appear
        assert len(loc_relationships) == 2   # Both relationships should appear
    
    async def test_multiple_entities_same_relationship_type(
        self, 
        relationship_controller: RelationshipController,
        test_character: Character,
        test_location: Location,
        test_item: Item,
        test_information: Information,
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test one entity having the same relationship type with multiple entities."""
        # Character knows about location, item, and information
        entities_data = [
            (EntityType.LOCATION, test_location.id),
            (EntityType.ITEM, test_item.id),
            (EntityType.INFORMATION, test_information.id)
        ]
        
        for to_type, to_id in entities_data:
            relationship_data = EntityRelationshipCreate(
                from_entity_type=EntityType.CHARACTER,
                from_entity_id=test_character.id,
                to_entity_type=to_type,
                to_entity_id=to_id,
                relationship_type="knows_about"
            )
            await relationship_controller.create_relationship(
                db_session, relationship_data, workspace_access
            )
        
        # Get all relationships for character
        relationships = await relationship_controller.get_entity_relationships(
            db_session, EntityType.CHARACTER.value, test_character.id, workspace_access
        )
        
        assert len(relationships) == 3
        knows_about_rels = [rel for rel in relationships if rel.relationship_type == "knows_about"]
        assert len(knows_about_rels) == 3


class TestUniqueConstraints:
    """Test unique constraint enforcement."""
    
    async def test_duplicate_relationship_prevention(
        self, 
        relationship_controller: RelationshipController,
        test_character: Character,
        test_location: Location,
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test that duplicate relationships are prevented."""
        relationship_data = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=test_character.id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=test_location.id,
            relationship_type="lives_in"
        )
        
        # Create first relationship
        await relationship_controller.create_relationship(
            db_session, relationship_data, workspace_access
        )
        
        # Try to create the same relationship again
        with pytest.raises(Exception):  # Should raise database integrity error
            await relationship_controller.create_relationship(
                db_session, relationship_data, workspace_access
            )