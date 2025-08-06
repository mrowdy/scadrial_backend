import pytest
from uuid import uuid4, UUID
from datetime import datetime, timezone, date
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.models.user import User
from app.models.workspace import Workspace
from app.models.campaign import Character, Location, Session, JournalEntry, Item, Information, EntityRelationship


@pytest.fixture
async def test_user(db_session: AsyncSession):
    """Create a test user for workspace ownership."""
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
    """Create a test workspace for campaign entities."""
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


class TestCharacterModel:
    """Tests for Character model."""
    
    @pytest.mark.asyncio
    async def test_character_creation(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test basic character creation."""
        workspace_id = test_workspace.id  # Cache the ID to avoid lazy loading
        
        character = Character(
            workspace_id=workspace_id,
            name="Thorin Ironforge",
            description="A stalwart dwarf fighter",
            character_type="npc",
            attributes={"str": 16, "dex": 12, "con": 15}
        )
        
        db_session.add(character)
        await db_session.commit()
        await db_session.refresh(character)
        
        assert character.id is not None
        assert character.name == "Thorin Ironforge"
        assert character.character_type == "npc"
        assert character.workspace_id == workspace_id
        assert character.created_at is not None
        assert character.updated_at is not None
    
    @pytest.mark.asyncio
    async def test_character_type_validation(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test character type validation."""
        workspace_id = test_workspace.id
        
        # Test valid types
        for char_type in ["npc", "pc", "monster"]:
            character = Character(
                workspace_id=workspace_id,
                name=f"Test {char_type}",
                character_type=char_type
            )
            db_session.add(character)
            await db_session.commit()
            await db_session.refresh(character)
            assert character.character_type == char_type
            
        # Note: Enum validation will be enforced at database/API level
    
    @pytest.mark.asyncio
    async def test_character_workspace_relationship(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test character belongs to workspace."""
        workspace_id = test_workspace.id
        
        character = Character(
            workspace_id=workspace_id,
            name="Test Character",
            character_type="npc"
        )
        
        db_session.add(character)
        await db_session.commit()
        await db_session.refresh(character)
        
        # Verify foreign key relationship
        assert character.workspace_id == workspace_id


class TestLocationModel:
    """Tests for Location model."""
    
    @pytest.mark.asyncio
    async def test_location_creation(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test basic location creation."""
        workspace_id = test_workspace.id
        
        location = Location(
            workspace_id=workspace_id,
            name="Ironhold Keep",
            description="An ancient dwarven fortress",
            location_type="building",
            attributes={"population": 500, "defenses": "high"}
        )
        
        db_session.add(location)
        await db_session.commit()
        await db_session.refresh(location)
        
        assert location.id is not None
        assert location.name == "Ironhold Keep"
        assert location.location_type == "building"
        assert location.workspace_id == workspace_id
        assert location.attributes["population"] == 500
    
    @pytest.mark.asyncio
    async def test_location_hierarchy(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test parent-child location relationships."""
        workspace_id = test_workspace.id
        
        # Create parent location
        parent_location = Location(
            workspace_id=workspace_id,
            name="Kingdom of Eldoria",
            location_type="region"
        )
        db_session.add(parent_location)
        await db_session.commit()
        await db_session.refresh(parent_location)
        
        # Store parent ID to avoid lazy loading issues
        parent_id = parent_location.id
        
        # Create child location
        child_location = Location(
            workspace_id=workspace_id,
            name="Eldoria Capital",
            location_type="city",
            parent_location_id=parent_id
        )
        db_session.add(child_location)
        await db_session.commit()
        await db_session.refresh(child_location)
        
        # Verify the relationship
        assert child_location.parent_location_id == parent_id
    
    @pytest.mark.asyncio
    async def test_location_type_validation(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test location type validation."""
        workspace_id = test_workspace.id
        
        # Test valid types
        for loc_type in ["city", "dungeon", "region", "building"]:
            location = Location(
                workspace_id=workspace_id,
                name=f"Test {loc_type}",
                location_type=loc_type
            )
            db_session.add(location)
            await db_session.commit()
            await db_session.refresh(location)
            assert location.location_type == loc_type


class TestSessionModel:
    """Tests for Session model."""
    
    @pytest.mark.asyncio
    async def test_session_creation(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test basic session creation."""
        workspace_id = test_workspace.id
        
        session = Session(
            workspace_id=workspace_id,
            title="The Siege of Ironhold",
            description="Epic battle session",
            session_date=date(2025, 1, 15),
            status="planned",
            agenda="1. Combat encounter\n2. Roleplay aftermath",
            session_number=1
        )
        
        db_session.add(session)
        await db_session.commit()
        await db_session.refresh(session)
        
        assert session.id is not None
        assert session.title == "The Siege of Ironhold"
        assert session.status == "planned"
        assert session.workspace_id == workspace_id
    
    @pytest.mark.asyncio
    async def test_session_status_validation(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test session status validation."""
        workspace_id = test_workspace.id
        
        # Test valid statuses
        for status in ["planned", "in_progress", "completed"]:
            session = Session(
                workspace_id=workspace_id,
                title=f"Test Session {status}",
                status=status
            )
            db_session.add(session)
            await db_session.commit()
            await db_session.refresh(session)
            assert session.status == status


class TestJournalEntryModel:
    """Tests for JournalEntry model."""
    
    @pytest.mark.asyncio
    async def test_journal_entry_creation(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test basic journal entry creation."""
        workspace_id = test_workspace.id
        
        entry = JournalEntry(
            workspace_id=workspace_id,
            title="The Great War Begins",
            content="The drums of war echo across the land...",
            entry_type="world_event",
            entry_date=date(2025, 1, 10),
            is_major_event=True
        )
        
        db_session.add(entry)
        await db_session.commit()
        await db_session.refresh(entry)
        
        assert entry.id is not None
        assert entry.title == "The Great War Begins"
        assert entry.is_major_event is True
        assert entry.workspace_id == workspace_id
    
    @pytest.mark.asyncio
    async def test_journal_entry_type_validation(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test journal entry type validation."""
        workspace_id = test_workspace.id
        
        # Test valid types
        for entry_type in ["general", "world_event", "campaign_note"]:
            entry = JournalEntry(
                workspace_id=workspace_id,
                title=f"Test {entry_type} Entry",
                content="Test content",
                entry_type=entry_type
            )
            db_session.add(entry)
            await db_session.commit()
            await db_session.refresh(entry)
            assert entry.entry_type == entry_type


class TestItemModel:
    """Tests for Item model."""
    
    @pytest.mark.asyncio
    async def test_item_creation(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test basic item creation."""
        workspace_id = test_workspace.id
        
        item = Item(
            workspace_id=workspace_id,
            name="Flameforge Sword",
            description="A magical sword wreathed in flames",
            item_type="weapon",
            rarity="rare",
            properties={"damage": "1d8+2", "magical": True},
            value_gp=2500,
            weight_lbs=3.5
        )
        
        db_session.add(item)
        await db_session.commit()
        await db_session.refresh(item)
        
        assert item.id is not None
        assert item.name == "Flameforge Sword"
        assert item.rarity == "rare"
        assert item.workspace_id == workspace_id
    
    @pytest.mark.asyncio
    async def test_item_rarity_validation(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test item rarity validation."""
        workspace_id = test_workspace.id
        
        # Test valid rarities
        for rarity in ["common", "uncommon", "rare", "very_rare", "legendary", "artifact"]:
            item = Item(
                workspace_id=workspace_id,
                name=f"Test {rarity} Item",
                item_type="treasure",
                rarity=rarity
            )
            db_session.add(item)
            await db_session.commit()
            await db_session.refresh(item)
            assert item.rarity == rarity
    
    @pytest.mark.asyncio
    async def test_item_type_validation(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test item type validation."""
        workspace_id = test_workspace.id
        
        # Test valid types
        for item_type in ["weapon", "armor", "consumable", "treasure", "mundane"]:
            item = Item(
                workspace_id=workspace_id,
                name=f"Test {item_type} Item",
                item_type=item_type
            )
            db_session.add(item)
            await db_session.commit()
            await db_session.refresh(item)
            assert item.item_type == item_type


class TestInformationModel:
    """Tests for Information model."""
    
    @pytest.mark.asyncio
    async def test_information_creation(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test basic information creation."""
        workspace_id = test_workspace.id
        
        info = Information(
            workspace_id=workspace_id,
            title="The Secret of the Lost Mine",
            content="The mine was sealed due to an ancient curse...",
            info_type="secret",
            source_type="investigation",
            is_player_visible=False,
            discovery_method="Investigation DC 15 in the old library",
            importance_level=3
        )
        
        db_session.add(info)
        await db_session.commit()
        await db_session.refresh(info)
        
        assert info.id is not None
        assert info.title == "The Secret of the Lost Mine"
        assert info.is_player_visible is False
        assert info.importance_level == 3
        assert info.workspace_id == workspace_id
    
    @pytest.mark.asyncio
    async def test_information_type_validation(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test information type validation."""
        workspace_id = test_workspace.id
        
        # Test valid types
        for info_type in ["clue", "rumor", "secret", "lore", "fact"]:
            info = Information(
                workspace_id=workspace_id,
                title=f"Test {info_type} Information",
                content="Test content",
                info_type=info_type
            )
            db_session.add(info)
            await db_session.commit()
            await db_session.refresh(info)
            assert info.info_type == info_type
    
    @pytest.mark.asyncio
    async def test_information_visibility_controls(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test information player visibility controls."""
        workspace_id = test_workspace.id
        
        # Test player visible information
        visible_info = Information(
            workspace_id=workspace_id,
            title="Public Knowledge",
            content="Everyone knows this",
            is_player_visible=True
        )
        
        # Test DM-only information
        hidden_info = Information(
            workspace_id=workspace_id,
            title="DM Secret",
            content="Players should not see this",
            is_player_visible=False
        )
        
        db_session.add_all([visible_info, hidden_info])
        await db_session.commit()
        await db_session.refresh(visible_info)
        await db_session.refresh(hidden_info)
        
        assert visible_info.is_player_visible is True
        assert hidden_info.is_player_visible is False


class TestEntityRelationshipModel:
    """Tests for EntityRelationship model."""
    
    @pytest.mark.asyncio
    async def test_entity_relationship_creation(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test basic entity relationship creation."""
        workspace_id = test_workspace.id
        
        # Create two entities first (character and location)
        character = Character(
            workspace_id=workspace_id,
            name="Test Character",
            character_type="npc"
        )
        
        location = Location(
            workspace_id=workspace_id,
            name="Test Location",
            location_type="city"
        )
        
        db_session.add_all([character, location])
        await db_session.commit()
        await db_session.refresh(character)
        await db_session.refresh(location)
        
        # Create relationship between them
        relationship = EntityRelationship(
            workspace_id=workspace_id,
            from_entity_type="character",
            from_entity_id=character.id,
            to_entity_type="location", 
            to_entity_id=location.id,
            relationship_type="lives_in"
        )
        
        db_session.add(relationship)
        await db_session.commit()
        await db_session.refresh(relationship)
        
        assert relationship.id is not None
        assert relationship.relationship_type == "lives_in"
        assert relationship.workspace_id == workspace_id
    
    @pytest.mark.asyncio
    async def test_entity_relationship_types(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test various entity relationship types."""
        workspace_id = test_workspace.id
        
        # Create test entities
        character = Character(
            workspace_id=workspace_id,
            name="Test Character",
            character_type="npc"
        )
        
        location = Location(
            workspace_id=workspace_id,
            name="Test Location",
            location_type="city"
        )
        
        db_session.add_all([character, location])
        await db_session.commit()
        await db_session.refresh(character)
        await db_session.refresh(location)
        
        # Store IDs to avoid async session issues
        character_id = character.id
        location_id = location.id
        
        # Test various relationship types - create them individually to avoid unique constraint issues
        relationship_types = ["lives_in", "appears_in", "references"]
        
        for rel_type in relationship_types:
            relationship = EntityRelationship(
                workspace_id=workspace_id,
                from_entity_type="character",
                from_entity_id=character_id,
                to_entity_type="location", 
                to_entity_id=location_id,
                relationship_type=rel_type
            )
            
            db_session.add(relationship)
            await db_session.commit()
            await db_session.refresh(relationship)
            
            assert relationship.relationship_type == rel_type
            
            # Delete the relationship to avoid unique constraint violation
            await db_session.delete(relationship)
            await db_session.commit()
    
    @pytest.mark.asyncio
    async def test_relationship_workspace_scoping(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test that relationships are workspace-scoped."""
        workspace_id = test_workspace.id
        
        # Create entities in the workspace
        character = Character(
            workspace_id=workspace_id,
            name="Test Character",
            character_type="npc"
        )
        
        location = Location(
            workspace_id=workspace_id,
            name="Test Location",
            location_type="city"
        )
        
        db_session.add_all([character, location])
        await db_session.commit()
        await db_session.refresh(character)
        await db_session.refresh(location)
        
        # Create relationship in the workspace
        relationship = EntityRelationship(
            workspace_id=workspace_id,
            from_entity_type="character",
            from_entity_id=character.id,
            to_entity_type="location", 
            to_entity_id=location.id,
            relationship_type="lives_in"
        )
        
        db_session.add(relationship)
        await db_session.commit()
        await db_session.refresh(relationship)
        
        # Verify relationship is scoped to workspace
        assert relationship.workspace_id == workspace_id


class TestModelIntegration:
    """Integration tests for campaign entity models."""
    
    @pytest.mark.asyncio
    async def test_workspace_isolation(self, db_session: AsyncSession):
        """Test that entities are properly isolated by workspace."""
        # Create two users and workspaces
        user1 = User(
            email="user1@example.com",
            password_hash="$2b$12$test.hash.here",
            is_verified=True,
            is_active=True
        )
        
        user2 = User(
            email="user2@example.com",
            password_hash="$2b$12$test.hash.here",
            is_verified=True,
            is_active=True
        )
        
        db_session.add_all([user1, user2])
        await db_session.commit()
        await db_session.refresh(user1)
        await db_session.refresh(user2)
        
        workspace1 = Workspace(
            name="Campaign 1",
            description="First campaign",
            owner_id=user1.id
        )
        
        workspace2 = Workspace(
            name="Campaign 2",
            description="Second campaign",
            owner_id=user2.id
        )
        
        db_session.add_all([workspace1, workspace2])
        await db_session.commit()
        await db_session.refresh(workspace1)
        await db_session.refresh(workspace2)
        
        # Create same-named characters in different workspaces
        char1 = Character(
            workspace_id=workspace1.id,
            name="Gandalf",
            character_type="npc"
        )
        
        char2 = Character(
            workspace_id=workspace2.id,
            name="Gandalf",
            character_type="npc"
        )
        
        db_session.add_all([char1, char2])
        await db_session.commit()
        await db_session.refresh(char1)
        await db_session.refresh(char2)
        
        # Verify they are isolated (different IDs, same name)
        assert char1.id != char2.id
        assert char1.name == char2.name
        assert char1.workspace_id != char2.workspace_id
    
    @pytest.mark.asyncio
    async def test_soft_delete_functionality(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test soft delete works across all entity types."""
        workspace_id = test_workspace.id
        
        # Create a character
        character = Character(
            workspace_id=workspace_id,
            name="Test Character",
            character_type="npc"
        )
        
        db_session.add(character)
        await db_session.commit()
        await db_session.refresh(character)
        
        # Verify it's not soft deleted initially
        assert character.deleted_at is None
        
        # Soft delete by setting deleted_at
        character.deleted_at = datetime.now(timezone.utc)
        db_session.add(character)
        await db_session.commit()
        await db_session.refresh(character)
        
        # Verify soft delete timestamp is set
        assert character.deleted_at is not None
    
    @pytest.mark.asyncio
    async def test_uuid_primary_keys(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test that all entities use UUID primary keys."""
        workspace_id = test_workspace.id
        
        # Create entities of each type
        entities = [
            Character(workspace_id=workspace_id, name="Test Character", character_type="npc"),
            Location(workspace_id=workspace_id, name="Test Location", location_type="city"),
            Session(workspace_id=workspace_id, title="Test Session"),
            JournalEntry(workspace_id=workspace_id, title="Test Entry", content="Test content"),
            Item(workspace_id=workspace_id, name="Test Item", item_type="treasure"),
            Information(workspace_id=workspace_id, title="Test Info", content="Test content")
        ]
        
        db_session.add_all(entities)
        await db_session.commit()
        
        # Refresh all entities
        for entity in entities:
            await db_session.refresh(entity)
        
        # Verify all have UUIDs as primary keys
        for entity in entities:
            assert entity.id is not None
            assert isinstance(entity.id, UUID)
    
    @pytest.mark.asyncio
    async def test_timestamp_tracking(self, db_session: AsyncSession, test_workspace: Workspace):
        """Test created_at and updated_at timestamp tracking."""
        workspace_id = test_workspace.id
        
        # Create a character
        character = Character(
            workspace_id=workspace_id,
            name="Test Character",
            character_type="npc"
        )
        
        db_session.add(character)
        await db_session.commit()
        await db_session.refresh(character)
        
        # Verify timestamps are set
        assert character.created_at is not None
        assert character.updated_at is not None
        
        # Store original timestamps
        original_created = character.created_at
        original_updated = character.updated_at
        
        # Update the character
        character.name = "Updated Character"
        character.updated_at = datetime.now(timezone.utc)
        
        db_session.add(character)
        await db_session.commit()
        await db_session.refresh(character)
        
        # Verify created_at didn't change but updated_at did
        assert character.created_at == original_created
        assert character.updated_at > original_updated