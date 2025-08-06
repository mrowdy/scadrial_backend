"""
Comprehensive tests for Information implementation - Week 3 Information entity tests.
Tests the complete information functionality including CRUD, filtering, validation, and visibility controls.
Uses the proven patterns from Location, Session, Journal, and Item entities.
"""
import pytest
from uuid import uuid4, UUID
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException
from datetime import datetime, timezone

from app.models.user import User
from app.models.workspace import Workspace, WorkspaceRole
from app.models.campaign import Information, InformationType, SourceType
from app.api.controllers.campaign import InformationController
from app.api.schemas_dir.campaign import (
    InformationCreate, 
    InformationUpdate, 
    InformationFilter
)
from app.core.dependencies import WorkspaceAccess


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
    # Store user ID to avoid lazy loading issues
    user_id = test_user.id
    
    workspace = Workspace(
        name="Test Campaign",
        description="A test campaign workspace", 
        owner_id=user_id,
        settings={"theme": "dark"}
    )
    db_session.add(workspace)
    await db_session.commit()
    await db_session.refresh(workspace)
    
    # Access properties to ensure they're loaded while session is active
    workspace_id = workspace.id
    workspace_name = workspace.name
    workspace_description = workspace.description
    workspace_owner_id = workspace.owner_id
    workspace_settings = workspace.settings
    
    return workspace


@pytest.fixture
async def workspace_access(test_workspace: Workspace):
    """Create a workspace access object with correct structure."""
    return WorkspaceAccess(
        workspace=test_workspace,
        role=WorkspaceRole.OWNER
    )


@pytest.fixture
def information_controller():
    """Create an information controller."""
    return InformationController()


@pytest.fixture
async def sample_information(db_session: AsyncSession, test_workspace: Workspace):
    """Create sample information for testing."""
    # Store workspace ID to avoid lazy loading issues
    workspace_id = test_workspace.id
    
    info_items = []
    
    # Create information with different types and visibility
    info_data = [
        {
            "title": "Secret of the Ancient Temple",
            "content": "The temple beneath the city contains a portal to the Shadowfell, guarded by an ancient lich.",
            "info_type": InformationType.SECRET,
            "source_type": SourceType.DOCUMENT,
            "is_player_visible": False,
            "discovery_method": "Research old city records",
            "importance_level": 5
        },
        {
            "title": "Tavern Rumor About Dragons",
            "content": "Locals whisper that a dragon has been seen flying over the mountains at night.",
            "info_type": InformationType.RUMOR,
            "source_type": SourceType.NPC,
            "is_player_visible": True,
            "discovery_method": "Speaking with tavern patrons",
            "importance_level": 3
        },
        {
            "title": "Merchant's Clue",
            "content": "A traveling merchant mentions seeing strange lights in the forest.",
            "info_type": InformationType.CLUE,
            "source_type": SourceType.NPC,
            "is_player_visible": True,
            "discovery_method": "Conversation with merchant",
            "importance_level": 2
        },
        {
            "title": "Historical Lore",
            "content": "The kingdom was founded 300 years ago by a powerful wizard-king.",
            "info_type": InformationType.LORE,
            "source_type": SourceType.DOCUMENT,
            "is_player_visible": True,
            "discovery_method": "Reading historical texts",
            "importance_level": 1
        },
        {
            "title": "Investigation Result",
            "content": "The tracks lead to an abandoned mine shaft north of the village.",
            "info_type": InformationType.FACT,
            "source_type": SourceType.INVESTIGATION,
            "is_player_visible": False,
            "discovery_method": "Player investigation",
            "importance_level": 4
        }
    ]
    
    for item_data in info_data:
        info = Information(
            workspace_id=workspace_id,
            **item_data,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        db_session.add(info)
        info_items.append(info)
    
    await db_session.commit()
    
    # Refresh all information to get their IDs and ensure all data is loaded
    for info in info_items:
        await db_session.refresh(info)
        # Access properties now to load them into the object while session is active
        _ = info.id
        _ = info.title
        _ = info.importance_level
        _ = info.updated_at
        _ = info.created_at
        _ = info.is_player_visible
    
    return info_items


class TestInformationController:
    """Test the InformationController functionality."""
    
    async def test_create_information(
        self, 
        db_session: AsyncSession,
        information_controller: InformationController,
        workspace_access: WorkspaceAccess
    ):
        """Test creating an information item."""
        info_data = InformationCreate(
            title="Test Secret",
            content="This is a test secret for unit testing.",
            info_type=InformationType.SECRET,
            source_type=SourceType.DOCUMENT,
            is_player_visible=False,
            discovery_method="Found in ancient texts",
            importance_level=4
        )
        
        info = await information_controller.create(db_session, info_data, workspace_access)
        
        assert info is not None
        assert info.title == "Test Secret"
        assert info.content == "This is a test secret for unit testing."
        assert info.info_type == InformationType.SECRET
        assert info.source_type == SourceType.DOCUMENT
        assert info.is_player_visible is False
        assert info.discovery_method == "Found in ancient texts"
        assert info.importance_level == 4
        assert info.workspace_id == workspace_access.workspace_id
        assert info.created_at is not None
        assert info.updated_at is not None
    
    async def test_create_player_visible_information(
        self, 
        db_session: AsyncSession,
        information_controller: InformationController,
        workspace_access: WorkspaceAccess
    ):
        """Test creating player-visible information."""
        info_data = InformationCreate(
            title="Public Lore",
            content="The kingdom has a rich history of magical traditions.",
            info_type=InformationType.LORE,
            source_type=SourceType.NPC,
            is_player_visible=True,
            discovery_method="Common knowledge",
            importance_level=2
        )
        
        info = await information_controller.create(db_session, info_data, workspace_access)
        
        assert info.is_player_visible is True
        assert info.info_type == InformationType.LORE
        assert info.source_type == SourceType.NPC
    
    async def test_get_by_id(self, information_controller: InformationController, sample_information,
                           db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test retrieving an information item by ID."""
        # Store the info ID to avoid lazy loading issues
        info_id = sample_information[0].id
        
        info = await information_controller.get(db_session, info_id, workspace_access)
        
        assert info is not None
        assert info.id == info_id
        assert info.title == "Secret of the Ancient Temple"
    
    async def test_get_by_id_not_found(self, information_controller: InformationController,
                                      db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test retrieving a non-existent information item."""
        fake_id = uuid4()
        
        info = await information_controller.get(db_session, fake_id, workspace_access)
        
        assert info is None
    
    async def test_update_information(self, information_controller: InformationController, sample_information,
                                    db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test updating an information item."""
        # Store the info ID to avoid lazy loading issues
        info_id = sample_information[0].id
        
        update_data = InformationUpdate(
            title="Updated Secret of the Temple",
            content="The temple contains a portal to the Feywild, not Shadowfell as previously thought.",
            info_type=InformationType.LORE,
            is_player_visible=True,
            importance_level=3,
            discovery_method="Players discovered this through investigation"
        )
        
        updated_info = await information_controller.update(db_session, info_id, update_data, workspace_access)
        
        assert updated_info is not None
        assert updated_info.title == "Updated Secret of the Temple"
        assert updated_info.content == "The temple contains a portal to the Feywild, not Shadowfell as previously thought."
        assert updated_info.info_type == InformationType.LORE
        assert updated_info.is_player_visible is True
        assert updated_info.importance_level == 3
        assert updated_info.updated_at > updated_info.created_at
    
    async def test_update_information_not_found(self, information_controller: InformationController,
                                              db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test updating a non-existent information item raises HTTPException."""
        fake_id = uuid4()
        update_data = InformationUpdate(title="Updated Title")
        
        with pytest.raises(HTTPException) as exc_info:
            await information_controller.update(db_session, fake_id, update_data, workspace_access)
        
        assert exc_info.value.status_code == 404
        assert "not found" in exc_info.value.detail.lower()
    
    async def test_delete_information(self, information_controller: InformationController, sample_information,
                                    db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test soft deleting an information item."""
        # Store the info ID to avoid lazy loading issues
        info_id = sample_information[0].id
        
        deleted_info = await information_controller.delete(db_session, info_id, workspace_access)
        
        assert deleted_info is not None
        
        # Verify the information is soft-deleted
        retrieved_info = await information_controller.get(db_session, info_id, workspace_access)
        assert retrieved_info is None
    
    async def test_delete_information_not_found(self, information_controller: InformationController,
                                              db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test deleting a non-existent information item raises HTTPException."""
        fake_id = uuid4()
        
        with pytest.raises(HTTPException) as exc_info:
            await information_controller.delete(db_session, fake_id, workspace_access)
        
        assert exc_info.value.status_code == 404
        assert "not found" in exc_info.value.detail.lower()
    
    async def test_list_with_pagination(
        self, 
        db_session: AsyncSession,
        information_controller: InformationController, 
        sample_information,
        workspace_access: WorkspaceAccess
    ):
        """Test listing information with pagination."""
        filter_obj = InformationFilter(limit=3, offset=0)
        result = await information_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert result["total"] == 5  # All sample information
        assert result["limit"] == 3
        assert result["offset"] == 0
        assert len(result["items"]) == 3
        
        # Check that we got the right number of items (ordering may vary)
        items = result["items"]
        assert len(items) == 3
    
    async def test_list_with_search(
        self,
        db_session: AsyncSession,
        information_controller: InformationController, 
        sample_information,
        workspace_access: WorkspaceAccess
    ):
        """Test searching information by title and content."""
        # Search by title
        filter_obj = InformationFilter(search="Temple")
        result = await information_controller.list(
            db_session, workspace_access, filter_obj
        )
        assert result["total"] == 1
        assert result["items"][0].title == "Secret of the Ancient Temple"
        
        # Search by content
        filter_obj = InformationFilter(search="dragon")
        result = await information_controller.list(
            db_session, workspace_access, filter_obj
        )
        assert result["total"] >= 1  # At least the dragon rumor
    
    async def test_filter_by_info_type(
        self,
        db_session: AsyncSession,
        information_controller: InformationController, 
        sample_information,
        workspace_access: WorkspaceAccess
    ):
        """Test filtering information by type."""
        filter_obj = InformationFilter(info_type=InformationType.SECRET)
        result = await information_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert result["total"] == 1  # Only the temple secret
        for info in result["items"]:
            assert info.info_type == InformationType.SECRET
    
    async def test_filter_by_source_type(
        self,
        db_session: AsyncSession,
        information_controller: InformationController, 
        sample_information,
        workspace_access: WorkspaceAccess
    ):
        """Test filtering information by source type."""
        filter_obj = InformationFilter(source_type=SourceType.NPC)
        result = await information_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert result["total"] == 2  # Tavern rumor and merchant's clue
        for info in result["items"]:
            assert info.source_type == SourceType.NPC
    
    async def test_filter_by_player_visibility(
        self,
        db_session: AsyncSession,
        information_controller: InformationController, 
        sample_information,
        workspace_access: WorkspaceAccess
    ):
        """Test filtering information by player visibility."""
        # Test player-visible information
        filter_obj = InformationFilter(is_player_visible=True)
        result = await information_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert result["total"] == 3  # Rumor, clue, and lore
        for info in result["items"]:
            assert info.is_player_visible is True
    
    async def test_filter_by_importance_level(
        self,
        db_session: AsyncSession,
        information_controller: InformationController, 
        sample_information,
        workspace_access: WorkspaceAccess
    ):
        """Test filtering information by importance level."""
        filter_obj = InformationFilter(importance_level=5)
        result = await information_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert result["total"] == 1  # Only the temple secret
        for info in result["items"]:
            assert info.importance_level == 5
    
    async def test_combined_filters(
        self,
        db_session: AsyncSession,
        information_controller: InformationController, 
        sample_information,
        workspace_access: WorkspaceAccess
    ):
        """Test combining multiple filters."""
        filter_obj = InformationFilter(
            info_type=InformationType.RUMOR,
            source_type=SourceType.NPC,
            is_player_visible=True
        )
        result = await information_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert result["total"] == 1  # Only the tavern rumor
        info = result["items"][0]
        assert info.title == "Tavern Rumor About Dragons"
        assert info.info_type == InformationType.RUMOR
        assert info.source_type == SourceType.NPC
        assert info.is_player_visible is True


class TestInformationWorkspaceIsolation:
    """Test workspace isolation for information."""
    
    async def test_workspace_isolation(self, db_session: AsyncSession, test_user: User):
        """Test that information is isolated by workspace."""
        # Store user ID to avoid lazy loading issues
        user_id = test_user.id
        
        # Create two workspaces
        workspace1 = Workspace(
            name="Workspace 1",
            description="First workspace",
            owner_id=user_id
        )
        workspace2 = Workspace(
            name="Workspace 2", 
            description="Second workspace",
            owner_id=user_id
        )
        db_session.add_all([workspace1, workspace2])
        await db_session.commit()
        await db_session.refresh(workspace1)
        await db_session.refresh(workspace2)
        
        # Store workspace IDs to avoid lazy loading issues
        workspace1_id = workspace1.id
        workspace2_id = workspace2.id
        
        # Create controllers 
        controller1 = InformationController()
        controller2 = InformationController()
        
        # Create workspace access objects
        workspace1_access = WorkspaceAccess(workspace=workspace1, role=WorkspaceRole.OWNER)
        workspace2_access = WorkspaceAccess(workspace=workspace2, role=WorkspaceRole.OWNER)
        
        # Create information in both workspaces
        info_data = InformationCreate(
            title="Test Information",
            content="Test information content",
            info_type=InformationType.CLUE
        )
        
        info1 = await controller1.create(db_session, info_data, workspace1_access)
        info2 = await controller2.create(db_session, info_data, workspace2_access)
        
        # Store info IDs to avoid lazy loading issues
        info1_id = info1.id
        info2_id = info2.id
        
        # Verify information is isolated
        assert info1.workspace_id == workspace1_id
        assert info2.workspace_id == workspace2_id
        
        # Controller 1 should only see information from workspace 1
        filter_obj1 = InformationFilter()
        result1 = await controller1.list(db_session, workspace1_access, filter_obj1)
        assert result1["total"] == 1
        assert result1["items"][0].id == info1_id
        
        # Controller 2 should only see information from workspace 2
        filter_obj2 = InformationFilter()
        result2 = await controller2.list(db_session, workspace2_access, filter_obj2)
        assert result2["total"] == 1
        assert result2["items"][0].id == info2_id
        
        # Cross-workspace access should not work
        info_from_other = await controller1.get(db_session, info2_id, workspace1_access)
        assert info_from_other is None


class TestInformationValidation:
    """Test information validation and business rules."""
    
    async def test_create_with_minimal_data(
        self,
        db_session: AsyncSession,
        information_controller: InformationController,
        workspace_access: WorkspaceAccess
    ):
        """Test creating information with minimal required data."""
        info_data = InformationCreate(
            title="Minimal Information",
            content="Just the basics."
        )
        
        info = await information_controller.create(db_session, info_data, workspace_access)
        
        assert info.title == "Minimal Information"
        assert info.content == "Just the basics."
        assert info.info_type == InformationType.CLUE  # Default
        assert info.source_type is None  # Optional
        assert info.is_player_visible is False  # Default
        assert info.importance_level == 1  # Default
        assert info.discovery_method is None  # Optional
    
    async def test_create_with_all_fields(
        self,
        db_session: AsyncSession,
        information_controller: InformationController,
        workspace_access: WorkspaceAccess
    ):
        """Test creating information with all fields specified."""
        info_data = InformationCreate(
            title="Complete Information",
            content="Full information with all fields.",
            info_type=InformationType.SECRET,
            source_type=SourceType.INVESTIGATION,
            is_player_visible=True,
            discovery_method="Thorough investigation by players",
            importance_level=5
        )
        
        info = await information_controller.create(db_session, info_data, workspace_access)
        
        assert info.title == "Complete Information"
        assert info.content == "Full information with all fields."
        assert info.info_type == InformationType.SECRET
        assert info.source_type == SourceType.INVESTIGATION
        assert info.is_player_visible is True
        assert info.discovery_method == "Thorough investigation by players"
        assert info.importance_level == 5
    
    async def test_update_partial_fields(self, information_controller: InformationController,
                                        db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test updating only some fields of information."""
        # Create information
        info_data = InformationCreate(
            title="Original Information",
            content="Original content",
            info_type=InformationType.CLUE,
            is_player_visible=False,
            importance_level=2
        )
        info = await information_controller.create(db_session, info_data, workspace_access)
        info_id = info.id
        
        # Update only the title and visibility
        update_data = InformationUpdate(
            title="Updated Information",
            is_player_visible=True
        )
        updated_info = await information_controller.update(db_session, info_id, update_data, workspace_access)
        
        assert updated_info.title == "Updated Information"
        assert updated_info.content == "Original content"  # Unchanged
        assert updated_info.info_type == InformationType.CLUE  # Unchanged
        assert updated_info.is_player_visible is True  # Changed
        assert updated_info.importance_level == 2  # Unchanged


class TestInformationTypes:
    """Test information type functionality."""
    
    async def test_create_all_information_types(
        self, 
        db_session: AsyncSession,
        information_controller: InformationController,
        workspace_access: WorkspaceAccess
    ):
        """Test creating information with all information types."""
        type_data = [
            (InformationType.CLUE, "Test Clue", "A test clue"),
            (InformationType.RUMOR, "Test Rumor", "A test rumor"),
            (InformationType.SECRET, "Test Secret", "A test secret"),
            (InformationType.LORE, "Test Lore", "Test lore information"),
            (InformationType.FACT, "Test Fact", "A factual piece of information")
        ]
        
        created_items = []
        for info_type, title, content in type_data:
            info_data = InformationCreate(
                title=title,
                content=content,
                info_type=info_type
            )
            info = await information_controller.create(db_session, info_data, workspace_access)
            created_items.append(info)
            assert info.info_type == info_type
        
        assert len(created_items) == 5
    
    def test_information_types_available(self):
        """Test that all information types are available."""
        available_types = [info_type.value for info_type in InformationType]
        
        expected_types = ["clue", "rumor", "secret", "lore", "fact"]
        for expected_type in expected_types:
            assert expected_type in available_types
    
    def test_information_type_values_are_strings(self):
        """Test that information type values are strings."""
        for info_type in InformationType:
            assert isinstance(info_type.value, str)
            assert len(info_type.value) > 0


class TestSourceTypes:
    """Test source type functionality."""
    
    async def test_create_all_source_types(
        self, 
        db_session: AsyncSession,
        information_controller: InformationController,
        workspace_access: WorkspaceAccess
    ):
        """Test creating information with all source types."""
        source_data = [
            (SourceType.NPC, "NPC Information", "Information from an NPC"),
            (SourceType.DOCUMENT, "Document Information", "Information from a document"),
            (SourceType.OBSERVATION, "Observed Information", "Information from observation"),
            (SourceType.INVESTIGATION, "Investigation Result", "Information from investigation")
        ]
        
        created_items = []
        for source_type, title, content in source_data:
            info_data = InformationCreate(
                title=title,
                content=content,
                info_type=InformationType.CLUE,
                source_type=source_type
            )
            info = await information_controller.create(db_session, info_data, workspace_access)
            created_items.append(info)
            assert info.source_type == source_type
        
        assert len(created_items) == 4
    
    def test_source_types_available(self):
        """Test that all source types are available."""
        available_sources = [source_type.value for source_type in SourceType]
        
        expected_sources = ["npc", "document", "observation", "investigation"]
        for expected_source in expected_sources:
            assert expected_source in available_sources
    
    def test_source_type_values_are_strings(self):
        """Test that source type values are strings."""
        for source_type in SourceType:
            assert isinstance(source_type.value, str)
            assert len(source_type.value) > 0


class TestInformationAdvancedFeatures:
    """Test advanced information features."""
    
    async def test_importance_level_validation(
        self,
        db_session: AsyncSession,
        information_controller: InformationController,
        workspace_access: WorkspaceAccess
    ):
        """Test that importance levels work correctly."""
        # Test all valid importance levels
        for level in range(1, 6):  # 1-5 are valid
            info_data = InformationCreate(
                title=f"Level {level} Information",
                content=f"Information with importance level {level}",
                importance_level=level
            )
            info = await information_controller.create(db_session, info_data, workspace_access)
            assert info.importance_level == level
    
    async def test_player_visibility_toggle(
        self,
        db_session: AsyncSession,
        information_controller: InformationController,
        workspace_access: WorkspaceAccess
    ):
        """Test toggling player visibility."""
        # Create GM-only information
        info_data = InformationCreate(
            title="GM Secret",
            content="This is for the GM only",
            is_player_visible=False
        )
        info = await information_controller.create(db_session, info_data, workspace_access)
        assert info.is_player_visible is False
        
        # Update to make it player-visible
        update_data = InformationUpdate(is_player_visible=True)
        updated_info = await information_controller.update(db_session, info.id, update_data, workspace_access)
        assert updated_info.is_player_visible is True
    
    async def test_discovery_method_tracking(
        self,
        db_session: AsyncSession,
        information_controller: InformationController,
        workspace_access: WorkspaceAccess
    ):
        """Test tracking how information is discovered."""
        info_data = InformationCreate(
            title="Quest Information",
            content="Key information for the quest",
            discovery_method="Players must speak with the village elder and complete a small task"
        )
        
        info = await information_controller.create(db_session, info_data, workspace_access)
        assert info.discovery_method == "Players must speak with the village elder and complete a small task"


class TestInformationPerformance:
    """Test information performance and edge cases."""
    
    async def test_large_pagination(
        self,
        db_session: AsyncSession,
        information_controller: InformationController,
        workspace_access: WorkspaceAccess
    ):
        """Test pagination with larger datasets."""
        # Create many information items
        for i in range(25):
            info_data = InformationCreate(
                title=f"Information {i:02d}",
                content=f"Content for information number {i}",
                info_type=InformationType.CLUE,
                importance_level=(i % 5) + 1
            )
            await information_controller.create(db_session, info_data, workspace_access)
        
        # Test first page
        filter_obj1 = InformationFilter(limit=10, offset=0)
        result1 = await information_controller.list(
            db_session, workspace_access, filter_obj1
        )
        assert result1["total"] == 25
        assert len(result1["items"]) == 10
        assert result1["offset"] == 0
        
        # Test second page
        filter_obj2 = InformationFilter(limit=10, offset=10)
        result2 = await information_controller.list(
            db_session, workspace_access, filter_obj2
        )
        assert len(result2["items"]) == 10
        assert result2["offset"] == 10
        
        # Test last page
        filter_obj3 = InformationFilter(limit=10, offset=20)
        result3 = await information_controller.list(
            db_session, workspace_access, filter_obj3
        )
        assert len(result3["items"]) == 5  # Remaining items
        assert result3["offset"] == 20
    
    async def test_empty_search_results(
        self,
        db_session: AsyncSession,
        information_controller: InformationController,
        workspace_access: WorkspaceAccess
    ):
        """Test handling of empty search results."""
        filter_obj = InformationFilter(search="nonexistent_information")
        result = await information_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert result["total"] == 0
        assert len(result["items"]) == 0
        assert result["offset"] == 0
    
    async def test_filter_with_no_matches(
        self,
        db_session: AsyncSession,
        information_controller: InformationController, 
        sample_information,
        workspace_access: WorkspaceAccess
    ):
        """Test filters that return no results."""
        filter_obj = InformationFilter(
            info_type=InformationType.LORE,
            source_type=SourceType.INVESTIGATION,
            importance_level=5  # No lore with investigation source at level 5
        )
        result = await information_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert result["total"] == 0
        assert len(result["items"]) == 0