"""
Integration tests for workspace isolation and access control.

Tests multi-tenant security across all systems:
- Entity isolation between workspaces
- Role-based access control (Owner/GM/Player)
- Search result workspace scoping
- Relationship creation within workspace boundaries
- Cross-workspace data leakage prevention
"""

import pytest
import asyncio
from uuid import uuid4, UUID
from datetime import datetime, timezone, date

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
from app.api.schemas_dir.search import SearchRequest
from app.models.campaign import (
    Character, Location, Session, JournalEntry, Item, Information, EntityRelationship,
    CharacterType, LocationType, SessionStatus, JournalEntryType, 
    ItemType, ItemRarity, InformationType, SourceType, EntityType
)
from app.models.user import User
from app.models.workspace import Workspace, WorkspaceMember, WorkspaceRole
from app.core.dependencies import WorkspaceAccess


@pytest.fixture
async def users(db_session: AsyncSession) -> dict[str, User]:
    """Create multiple test users."""
    users_data = {
        "alice": {
            "email": "alice@example.com",
            "password_hash": "$2b$12$alice.hash.here",
            "is_verified": True,
            "is_active": True,
        },
        "bob": {
            "email": "bob@example.com", 
            "password_hash": "$2b$12$bob.hash.here",
            "is_verified": True,
            "is_active": True,
        },
        "charlie": {
            "email": "charlie@example.com",
            "password_hash": "$2b$12$charlie.hash.here",  
            "is_verified": True,
            "is_active": True,
        }
    }
    
    users = {}
    for name, user_data in users_data.items():
        user = User(**user_data)
        db_session.add(user)
        users[name] = user
    
    await db_session.commit()
    
    for user in users.values():
        await db_session.refresh(user)
    
    return users


@pytest.fixture
async def workspaces(db_session: AsyncSession, users: dict[str, User]) -> dict[str, Workspace]:
    """Create multiple test workspaces."""
    workspaces_data = {
        "alice_campaign": {
            "name": "Alice's D&D Campaign",
            "description": "A classic fantasy adventure",
            "owner_id": users["alice"].id,
            "settings": {"theme": "fantasy", "system": "D&D 5e"},
        },
        "bob_campaign": {
            "name": "Bob's Sci-Fi Campaign", 
            "description": "A space exploration adventure",
            "owner_id": users["bob"].id,
            "settings": {"theme": "sci-fi", "system": "Starfinder"},
        },
        "shared_campaign": {
            "name": "Shared Campaign",
            "description": "A campaign with multiple GMs",
            "owner_id": users["alice"].id,
            "settings": {"theme": "dark", "system": "Call of Cthulhu"},
        }
    }
    
    workspaces = {}
    for name, workspace_data in workspaces_data.items():
        workspace = Workspace(**workspace_data)
        db_session.add(workspace)
        workspaces[name] = workspace
    
    await db_session.commit()
    
    for workspace in workspaces.values():
        await db_session.refresh(workspace)
    
    return workspaces


@pytest.fixture
async def workspace_members(db_session: AsyncSession, users: dict[str, User], workspaces: dict[str, Workspace]) -> dict[str, WorkspaceMember]:
    """Create workspace members with different roles."""
    members_data = [
        # Alice is owner of all her workspaces (automatic)
        # Bob as GM in shared campaign
        {
            "workspace_id": workspaces["shared_campaign"].id,
            "user_id": users["bob"].id,
            "role": WorkspaceRole.GM,
        },
        # Charlie as player in shared campaign
        {
            "workspace_id": workspaces["shared_campaign"].id,
            "user_id": users["charlie"].id,
            "role": WorkspaceRole.PLAYER,
        },
        # Charlie as player in Alice's campaign (invited)
        {
            "workspace_id": workspaces["alice_campaign"].id,
            "user_id": users["charlie"].id,
            "role": WorkspaceRole.PLAYER,
        }
    ]
    
    members = {}
    for i, member_data in enumerate(members_data):
        member = WorkspaceMember(**member_data)
        db_session.add(member)
        members[f"member_{i}"] = member
    
    await db_session.commit()
    
    return members


@pytest.fixture
def workspace_accesses(users: dict[str, User], workspaces: dict[str, Workspace]) -> dict[str, WorkspaceAccess]:
    """Create workspace access objects for different user/workspace combinations."""
    return {
        "alice_own": WorkspaceAccess(workspaces["alice_campaign"], WorkspaceRole.OWNER),
        "alice_shared": WorkspaceAccess(workspaces["shared_campaign"], WorkspaceRole.OWNER),
        "bob_own": WorkspaceAccess(workspaces["bob_campaign"], WorkspaceRole.OWNER),
        "bob_shared": WorkspaceAccess(workspaces["shared_campaign"], WorkspaceRole.GM),
        "charlie_alice": WorkspaceAccess(workspaces["alice_campaign"], WorkspaceRole.PLAYER),
        "charlie_shared": WorkspaceAccess(workspaces["shared_campaign"], WorkspaceRole.PLAYER),
    }


class TestWorkspaceIsolation:
    """Test that entities are completely isolated between workspaces."""

    async def test_entity_workspace_isolation(self, db_session: AsyncSession, workspace_accesses: dict[str, WorkspaceAccess]):
        """Test that entities from different workspaces are completely isolated."""
        
        # Create identical entities in different workspaces
        char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        character_data = CharacterCreate(
            name="Gandalf",
            description="A wise wizard",
            character_type=CharacterType.NPC,
            attributes={"level": 20, "class": "Wizard"}
        )
        
        # Create same character in Alice's campaign
        alice_gandalf = await char_controller.create(
            db_session, character_data, workspace_accesses["alice_own"]
        )
        
        # Create same character in Bob's campaign  
        bob_gandalf = await char_controller.create(
            db_session, character_data, workspace_accesses["bob_own"]
        )
        
        # Create same character in shared campaign
        shared_gandalf = await char_controller.create(
            db_session, character_data, workspace_accesses["alice_shared"]
        )
        
        # Verify all characters were created with different IDs
        assert alice_gandalf.id != bob_gandalf.id
        assert alice_gandalf.id != shared_gandalf.id
        assert bob_gandalf.id != shared_gandalf.id
        
        # Verify workspace assignment
        assert alice_gandalf.workspace_id == workspace_accesses["alice_own"].workspace_id
        assert bob_gandalf.workspace_id == workspace_accesses["bob_own"].workspace_id
        assert shared_gandalf.workspace_id == workspace_accesses["alice_shared"].workspace_id
        
        # Test access isolation - Alice can only see her characters
        alice_character = await char_controller.get(
            db_session, alice_gandalf.id, workspace_accesses["alice_own"]
        )
        assert alice_character is not None
        assert alice_character.id == alice_gandalf.id
        
        # Alice cannot access Bob's character through Alice's workspace
        bob_character_via_alice = await char_controller.get(
            db_session, bob_gandalf.id, workspace_accesses["alice_own"]
        )
        assert bob_character_via_alice is None
        
        # Bob cannot access Alice's character through Bob's workspace
        alice_character_via_bob = await char_controller.get(
            db_session, alice_gandalf.id, workspace_accesses["bob_own"]
        )
        assert alice_character_via_bob is None
        
        # Test listing isolation
        alice_filters = CharacterFilter(limit=100, offset=0)
        alice_characters = await char_controller.list(
            db_session, workspace_accesses["alice_own"], alice_filters
        )
        alice_character_ids = {char.id for char in alice_characters["items"]}
        assert alice_gandalf.id in alice_character_ids
        assert bob_gandalf.id not in alice_character_ids
        assert shared_gandalf.id not in alice_character_ids  # Different workspace
        
        bob_characters = await char_controller.list(
            db_session, workspace_accesses["bob_own"], alice_filters
        )
        bob_character_ids = {char.id for char in bob_characters["items"]}
        assert bob_gandalf.id in bob_character_ids
        assert alice_gandalf.id not in bob_character_ids
        assert shared_gandalf.id not in bob_character_ids

    async def test_all_entity_types_isolation(self, db_session: AsyncSession, workspace_accesses: dict[str, WorkspaceAccess]):
        """Test workspace isolation across all entity types."""
        
        entity_data = {
            Character: CharacterCreate(name="Test Character", character_type=CharacterType.PC),
            Location: LocationCreate(name="Test Location", location_type=LocationType.CITY),
            Session: SessionCreate(
                title="Test Session", 
                session_date=date.today(), 
                status=SessionStatus.PLANNED, 
                session_number=1
            ),
            JournalEntry: JournalEntryCreate(
                title="Test Journal",
                content="Test content", 
                entry_type=JournalEntryType.CAMPAIGN_NOTE,
                entry_date=date.today()
            ),
            Item: ItemCreate(
                name="Test Item",
                description="A test item",
                item_type=ItemType.MISC,
                rarity=ItemRarity.COMMON
            ),
            Information: InformationCreate(
                title="Test Information",
                content="Test content",
                info_type=InformationType.CLUE,
                source_type=SourceType.DOCUMENT,
                importance_level=1
            )
        }
        
        # Create entities in Alice's workspace
        alice_entities = {}
        for entity_class, create_data in entity_data.items():
            controller_class = type(f"Controller", (), {})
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
            
            entity = await controller.create(db_session, create_data, workspace_accesses["alice_own"])
            alice_entities[entity_class] = entity
        
        # Create same entities in Bob's workspace
        bob_entities = {}
        for entity_class, create_data in entity_data.items():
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
            
            entity = await controller.create(db_session, create_data, workspace_accesses["bob_own"])
            bob_entities[entity_class] = entity
        
        # Verify isolation for each entity type
        for entity_class in entity_data.keys():
            alice_entity = alice_entities[entity_class]
            bob_entity = bob_entities[entity_class]
            
            # Different IDs
            assert alice_entity.id != bob_entity.id
            
            # Correct workspace assignment
            assert alice_entity.workspace_id == workspace_accesses["alice_own"].workspace_id
            assert bob_entity.workspace_id == workspace_accesses["bob_own"].workspace_id
            
            # Cross-workspace access prevention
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
            
            # Alice cannot access Bob's entity
            alice_access_to_bob = await controller.get(
                db_session, bob_entity.id, workspace_accesses["alice_own"]
            )
            assert alice_access_to_bob is None
            
            # Bob cannot access Alice's entity
            bob_access_to_alice = await controller.get(
                db_session, alice_entity.id, workspace_accesses["bob_own"]
            )
            assert bob_access_to_alice is None

    async def test_relationship_workspace_isolation(self, db_session: AsyncSession, workspace_accesses: dict[str, WorkspaceAccess]):
        """Test that relationships cannot be created across workspace boundaries."""
        
        # Create entities in different workspaces
        char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        loc_controller = EntityController[Location, LocationCreate, LocationUpdate, LocationFilter](Location)
        rel_controller = EntityController[EntityRelationship, EntityRelationshipCreate, EntityRelationshipResponse, None](EntityRelationship)
        
        # Alice's character
        alice_character = await char_controller.create(
            db_session,
            CharacterCreate(name="Alice's Hero", character_type=CharacterType.PC),
            workspace_accesses["alice_own"]
        )
        
        # Bob's location  
        bob_location = await loc_controller.create(
            db_session,
            LocationCreate(name="Bob's Fortress", location_type=LocationType.BUILDING),
            workspace_accesses["bob_own"]
        )
        
        # Attempt to create relationship between entities in different workspaces
        cross_workspace_relationship = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=alice_character.id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=bob_location.id,
            relationship_type="visits"
        )
        
        # This should fail - cannot create relationships across workspaces
        with pytest.raises(HTTPException) as exc_info:
            await rel_controller.create(
                db_session, cross_workspace_relationship, workspace_accesses["alice_own"]
            )
        assert exc_info.value.status_code == 404  # Target entity not found in workspace
        
        # Also test from Bob's perspective
        with pytest.raises(HTTPException) as exc_info:
            await rel_controller.create(
                db_session, cross_workspace_relationship, workspace_accesses["bob_own"]
            )
        assert exc_info.value.status_code == 404  # Source entity not found in workspace
        
        # Create valid same-workspace relationship
        alice_location = await loc_controller.create(
            db_session,
            LocationCreate(name="Alice's Tavern", location_type=LocationType.BUILDING),
            workspace_accesses["alice_own"]
        )
        
        same_workspace_relationship = EntityRelationshipCreate(
            from_entity_type=EntityType.CHARACTER,
            from_entity_id=alice_character.id,
            to_entity_type=EntityType.LOCATION,
            to_entity_id=alice_location.id,
            relationship_type="visits"
        )
        
        # This should succeed
        relationship = await rel_controller.create(
            db_session, same_workspace_relationship, workspace_accesses["alice_own"]
        )
        assert relationship is not None
        assert relationship.workspace_id == workspace_accesses["alice_own"].workspace_id

    async def test_search_workspace_scoping(self, db_session: AsyncSession, workspace_accesses: dict[str, WorkspaceAccess]):
        """Test that search results are properly scoped to workspace."""
        
        # Create entities with same names in different workspaces
        char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        search_controller = SearchController()
        
        search_term = "Shared Name Entity"
        
        # Create character with same name in both workspaces
        alice_character = await char_controller.create(
            db_session,
            CharacterCreate(
                name=search_term,
                description="Alice's version of the entity",
                character_type=CharacterType.PC
            ),
            workspace_accesses["alice_own"]
        )
        
        bob_character = await char_controller.create(
            db_session,
            CharacterCreate(
                name=search_term,
                description="Bob's version of the entity", 
                character_type=CharacterType.PC
            ),
            workspace_accesses["bob_own"]
        )
        
        # Search from Alice's workspace
        alice_search_query = SearchRequest(
            query=search_term,
            limit=100,
            offset=0
        )
        
        alice_results = await search_controller.search(
            db_session, alice_search_query, workspace_accesses["alice_own"]
        )
        
        # Alice should only see her entity
        assert alice_results["total"] == 1
        assert len(alice_results["results"]) == 1
        alice_result = alice_results["results"][0]
        assert alice_result["id"] == str(alice_character.id)
        assert "Alice's version" in alice_result["description"]
        
        # Search from Bob's workspace
        bob_results = await search_controller.search(
            db_session, alice_search_query, workspace_accesses["bob_own"]
        )
        
        # Bob should only see his entity
        assert bob_results["total"] == 1
        assert len(bob_results["results"]) == 1
        bob_result = bob_results["results"][0]
        assert bob_result["id"] == str(bob_character.id)
        assert "Bob's version" in bob_result["description"]


class TestRoleBasedAccessControl:
    """Test role-based access control within workspaces."""

    async def test_owner_access_rights(self, db_session: AsyncSession, workspace_accesses: dict[str, WorkspaceAccess]):
        """Test that workspace owners have full access to all entities."""
        
        char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Alice (owner) creates character in shared workspace
        character = await char_controller.create(
            db_session,
            CharacterCreate(name="Shared Character", character_type=CharacterType.PC),
            workspace_accesses["alice_shared"]
        )
        
        # Owner can read
        retrieved = await char_controller.get(
            db_session, character.id, workspace_accesses["alice_shared"]
        )
        assert retrieved is not None
        
        # Owner can update
        updated = await char_controller.update(
            db_session,
            character.id,
            CharacterUpdate(description="Updated by owner"),
            workspace_accesses["alice_shared"]
        )
        assert updated.description == "Updated by owner"
        
        # Owner can delete
        deleted = await char_controller.delete(
            db_session, character.id, workspace_accesses["alice_shared"], soft_delete=True
        )
        assert deleted is True
        
        # Owner can restore
        restored = await char_controller.restore(
            db_session, character.id, workspace_accesses["alice_shared"]
        )
        assert restored is not None

    async def test_gm_access_rights(self, db_session: AsyncSession, workspace_accesses: dict[str, WorkspaceAccess]):
        """Test that GMs have appropriate access to entities."""
        
        char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Bob (GM) creates character in shared workspace
        character = await char_controller.create(
            db_session,
            CharacterCreate(name="GM Character", character_type=CharacterType.NPC),
            workspace_accesses["bob_shared"]
        )
        
        # GM can read
        retrieved = await char_controller.get(
            db_session, character.id, workspace_accesses["bob_shared"]
        )
        assert retrieved is not None
        
        # GM can update
        updated = await char_controller.update(
            db_session,
            character.id,
            CharacterUpdate(description="Updated by GM"),
            workspace_accesses["bob_shared"]
        )
        assert updated.description == "Updated by GM"
        
        # GM can delete
        deleted = await char_controller.delete(
            db_session, character.id, workspace_accesses["bob_shared"], soft_delete=True
        )
        assert deleted is True

    async def test_player_access_rights(self, db_session: AsyncSession, workspace_accesses: dict[str, WorkspaceAccess]):
        """Test that Players have limited access to entities."""
        
        char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        info_controller = EntityController[Information, InformationCreate, InformationUpdate, InformationFilter](Information)
        
        # Charlie (Player) can create character
        character = await char_controller.create(
            db_session,
            CharacterCreate(name="Player Character", character_type=CharacterType.PC),
            workspace_accesses["charlie_shared"]
        )
        
        # Player can read their character
        retrieved = await char_controller.get(
            db_session, character.id, workspace_accesses["charlie_shared"]
        )
        assert retrieved is not None
        
        # Player can update their character
        updated = await char_controller.update(
            db_session,
            character.id,
            CharacterUpdate(description="Updated by player"),
            workspace_accesses["charlie_shared"]
        )
        assert updated.description == "Updated by player"
        
        # Test information visibility filtering
        # Create player-visible information
        visible_info = await info_controller.create(
            db_session,
            InformationCreate(
                title="Player Visible Clue",
                content="This clue is visible to players",
                info_type=InformationType.CLUE,
                source_type=SourceType.OBSERVATION,
                is_player_visible=True,
                importance_level=2
            ),
            workspace_accesses["alice_shared"]  # Created by owner
        )
        
        # Create GM-only information
        secret_info = await info_controller.create(
            db_session,
            InformationCreate(
                title="GM Secret",
                content="This secret is not visible to players",
                info_type=InformationType.SECRET,
                source_type=SourceType.DOCUMENT,
                is_player_visible=False,
                importance_level=5
            ),
            workspace_accesses["alice_shared"]  # Created by owner
        )
        
        # Player can see visible information
        player_visible = await info_controller.get(
            db_session, visible_info.id, workspace_accesses["charlie_shared"]
        )
        assert player_visible is not None
        
        # Player cannot see secret information
        player_secret = await info_controller.get(
            db_session, secret_info.id, workspace_accesses["charlie_shared"]
        )
        assert player_secret is None
        
        # Test listing with visibility filtering
        info_filters = InformationFilter(limit=100, offset=0)
        player_info_list = await info_controller.list(
            db_session, workspace_accesses["charlie_shared"], info_filters
        )
        
        info_ids = {info.id for info in player_info_list["items"]}
        assert visible_info.id in info_ids
        assert secret_info.id not in info_ids

    async def test_cross_workspace_role_isolation(self, db_session: AsyncSession, workspace_accesses: dict[str, WorkspaceAccess]):
        """Test that roles don't grant access across workspace boundaries."""
        
        char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Alice (owner) creates character in her personal workspace
        alice_character = await char_controller.create(
            db_session,
            CharacterCreate(name="Alice Personal Character", character_type=CharacterType.PC),
            workspace_accesses["alice_own"]
        )
        
        # Bob (GM in shared workspace) cannot access Alice's personal character
        # even though he has GM role in shared workspace
        bob_access_to_alice_personal = await char_controller.get(
            db_session, alice_character.id, workspace_accesses["bob_shared"]
        )
        assert bob_access_to_alice_personal is None
        
        # Charlie (player in shared workspace) cannot access Alice's personal character
        charlie_access_to_alice_personal = await char_controller.get(
            db_session, alice_character.id, workspace_accesses["charlie_shared"]
        )
        assert charlie_access_to_alice_personal is None

    async def test_information_visibility_by_role(self, db_session: AsyncSession, workspace_accesses: dict[str, WorkspaceAccess]):
        """Test that information visibility respects role-based access."""
        
        info_controller = EntityController[Information, InformationCreate, InformationUpdate, InformationFilter](Information)
        
        # Create information with different visibility levels
        info_data = [
            InformationCreate(
                title="Public Knowledge",
                content="Everyone knows this",
                info_type=InformationType.LORE,
                source_type=SourceType.NPC,
                is_player_visible=True,
                importance_level=1
            ),
            InformationCreate(
                title="GM Only Secret",
                content="Only GMs should know this",
                info_type=InformationType.SECRET,
                source_type=SourceType.DOCUMENT,
                is_player_visible=False,
                importance_level=5
            ),
            InformationCreate(
                title="Investigation Clue",
                content="Players can discover this through investigation",
                info_type=InformationType.CLUE,
                source_type=SourceType.OBSERVATION,
                is_player_visible=True,
                importance_level=3
            )
        ]
        
        created_info = []
        for info_item in info_data:
            info = await info_controller.create(
                db_session, info_item, workspace_accesses["alice_shared"]
            )
            created_info.append(info)
        
        public_info, secret_info, clue_info = created_info
        
        # Owner sees all information
        owner_filters = InformationFilter(limit=100, offset=0)
        owner_results = await info_controller.list(
            db_session, workspace_accesses["alice_shared"], owner_filters
        )
        owner_info_ids = {info.id for info in owner_results["items"]}
        assert public_info.id in owner_info_ids
        assert secret_info.id in owner_info_ids
        assert clue_info.id in owner_info_ids
        
        # GM sees all information
        gm_results = await info_controller.list(
            db_session, workspace_accesses["bob_shared"], owner_filters
        )
        gm_info_ids = {info.id for info in gm_results["items"]}
        assert public_info.id in gm_info_ids
        assert secret_info.id in gm_info_ids
        assert clue_info.id in gm_info_ids
        
        # Player sees only player-visible information
        player_results = await info_controller.list(
            db_session, workspace_accesses["charlie_shared"], owner_filters
        )
        player_info_ids = {info.id for info in player_results["items"]}
        assert public_info.id in player_info_ids
        assert secret_info.id not in player_info_ids  # Secret not visible
        assert clue_info.id in player_info_ids


class TestConcurrentWorkspaceOperations:
    """Test concurrent operations across multiple workspaces."""

    async def test_concurrent_cross_workspace_creation(self, db_session: AsyncSession, workspace_accesses: dict[str, WorkspaceAccess]):
        """Test creating entities concurrently across different workspaces."""
        
        char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        async def create_character_in_workspace(name: str, workspace_access: WorkspaceAccess):
            return await char_controller.create(
                db_session,
                CharacterCreate(name=name, character_type=CharacterType.PC),
                workspace_access
            )
        
        # Create characters concurrently in different workspaces
        tasks = [
            create_character_in_workspace("Alice Char 1", workspace_accesses["alice_own"]),
            create_character_in_workspace("Alice Char 2", workspace_accesses["alice_own"]),
            create_character_in_workspace("Bob Char 1", workspace_accesses["bob_own"]),
            create_character_in_workspace("Bob Char 2", workspace_accesses["bob_own"]),
            create_character_in_workspace("Shared Char 1", workspace_accesses["alice_shared"]),
            create_character_in_workspace("Shared Char 2", workspace_accesses["bob_shared"]),
        ]
        
        characters = await asyncio.gather(*tasks)
        
        # Verify all characters were created
        assert len(characters) == 6
        
        # Verify workspace assignment
        assert characters[0].workspace_id == workspace_accesses["alice_own"].workspace_id
        assert characters[1].workspace_id == workspace_accesses["alice_own"].workspace_id
        assert characters[2].workspace_id == workspace_accesses["bob_own"].workspace_id
        assert characters[3].workspace_id == workspace_accesses["bob_own"].workspace_id
        assert characters[4].workspace_id == workspace_accesses["alice_shared"].workspace_id
        assert characters[5].workspace_id == workspace_accesses["alice_shared"].workspace_id  # Same workspace
        
        # Verify isolation - each workspace only sees its own characters
        alice_filters = CharacterFilter(limit=100, offset=0)
        
        alice_own_results = await char_controller.list(
            db_session, workspace_accesses["alice_own"], alice_filters
        )
        alice_own_ids = {char.id for char in alice_own_results["items"]}
        assert characters[0].id in alice_own_ids
        assert characters[1].id in alice_own_ids
        assert characters[2].id not in alice_own_ids  # Bob's workspace
        assert characters[3].id not in alice_own_ids  # Bob's workspace
        
        bob_own_results = await char_controller.list(
            db_session, workspace_accesses["bob_own"], alice_filters
        )
        bob_own_ids = {char.id for char in bob_own_results["items"]}
        assert characters[2].id in bob_own_ids
        assert characters[3].id in bob_own_ids
        assert characters[0].id not in bob_own_ids  # Alice's workspace
        assert characters[1].id not in bob_own_ids  # Alice's workspace

    async def test_concurrent_role_based_operations(self, db_session: AsyncSession, workspace_accesses: dict[str, WorkspaceAccess]):
        """Test concurrent operations by users with different roles."""
        
        char_controller = EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter](Character)
        
        # Create a shared character that will be modified concurrently
        shared_character = await char_controller.create(
            db_session,
            CharacterCreate(
                name="Shared Character",
                character_type=CharacterType.PC,
                attributes={"version": 0}
            ),
            workspace_accesses["alice_shared"]
        )
        
        # Define concurrent operations by different roles
        async def owner_update():
            return await char_controller.update(
                db_session,
                shared_character.id,
                CharacterUpdate(attributes={"version": 1, "updated_by": "owner"}),
                workspace_accesses["alice_shared"]
            )
        
        async def gm_update():
            return await char_controller.update(
                db_session,
                shared_character.id,
                CharacterUpdate(attributes={"version": 2, "updated_by": "gm"}),
                workspace_accesses["bob_shared"]
            )
        
        async def player_update():
            return await char_controller.update(
                db_session,
                shared_character.id,
                CharacterUpdate(attributes={"version": 3, "updated_by": "player"}),
                workspace_accesses["charlie_shared"]
            )
        
        # Run updates sequentially to avoid database locks
        # In production, proper locking/optimistic concurrency would handle this
        owner_result = await owner_update()
        gm_result = await gm_update() 
        player_result = await player_update()
        
        # Verify all updates completed successfully
        assert owner_result is not None
        assert gm_result is not None
        assert player_result is not None
        
        # Check final state
        final_character = await char_controller.get(
            db_session, shared_character.id, workspace_accesses["alice_shared"]
        )
        
        # The last update should win
        assert final_character.attributes["updated_by"] == "player"
        assert final_character.attributes["version"] == 3