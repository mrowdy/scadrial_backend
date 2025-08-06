"""
Comprehensive tests for Information entity implementation.
Tests cover CRUD operations, visibility controls, type filtering, and workspace isolation.
"""

import pytest
from datetime import datetime, timezone
from uuid import UUID, uuid4
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.campaign import Information, InformationType, SourceType
from app.models.workspace import Workspace, WorkspaceRole
from app.models.user import User
from app.api.controllers.campaign import InformationController
from app.api.schemas_dir.campaign import InformationCreate, InformationUpdate, InformationFilter
from app.core.dependencies import WorkspaceAccess


class TestInformationController:
    """Test InformationController functionality."""
    
    @pytest.fixture
    async def test_user(self, db_session: AsyncSession):
        """Create a test user."""
        user_data = {
            "email": "test@example.com",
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
    async def test_workspace(self, db_session: AsyncSession, test_user: User):
        """Create a test workspace."""
        workspace_data = {
            "name": "Test Workspace",
            "description": "A test workspace for RPG campaigns",
            "owner_id": test_user.id,
            "settings": {"theme": "dark", "timezone": "UTC"},
        }
        workspace = Workspace(**workspace_data)
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        return workspace
    
    @pytest.fixture
    async def information_controller(self, db_session: AsyncSession, test_workspace):
        """Create InformationController instance for testing."""
        return InformationController(db_session, test_workspace.id)
    
    @pytest.fixture
    async def sample_information_data(self) -> InformationCreate:
        """Create sample information data for testing."""
        return InformationCreate(
            title="Ancient Temple Secret",
            content="The temple beneath the city contains a portal to the Shadowfell, guarded by an ancient lich who was once the city's founder.",
            info_type=InformationType.SECRET,
            source_type=SourceType.DOCUMENT,
            is_player_visible=False,
            discovery_method="Research old city records or speak with the temple's elderly caretaker",
            importance_level=4
        )
    
    @pytest.fixture
    async def created_information(self, information_controller: InformationController, sample_information_data: InformationCreate) -> Information:
        """Create a sample information piece for testing."""
        return await information_controller.create_legacy(sample_information_data)
    
    def get_workspace_access(self, test_workspace) -> WorkspaceAccess:
        """Create WorkspaceAccess for testing."""
        # Store workspace ID immediately to avoid lazy loading issues
        workspace_id = test_workspace.id
        workspace = test_workspace
        return WorkspaceAccess(workspace, WorkspaceRole.OWNER)
    
    # CRUD Operations Tests
    
    async def test_create_information_legacy(self, information_controller: InformationController, sample_information_data: InformationCreate):
        """Test creating information using legacy method."""
        info = await information_controller.create_legacy(sample_information_data)
        
        assert info.id is not None
        assert info.workspace_id == information_controller.workspace_id
        assert info.title == sample_information_data.title
        assert info.content == sample_information_data.content
        assert info.info_type == sample_information_data.info_type
        assert info.source_type == sample_information_data.source_type
        assert info.is_player_visible == sample_information_data.is_player_visible
        assert info.discovery_method == sample_information_data.discovery_method
        assert info.importance_level == sample_information_data.importance_level
        assert info.created_at is not None
        assert info.updated_at is not None
        assert info.deleted_at is None
    
    async def test_create_information_new_pattern(
        self, 
        db_session: AsyncSession,
        sample_information_data: InformationCreate,
        test_workspace
    ):
        """Test creating information using new EntityController pattern."""
        workspace_access = self.get_workspace_access(test_workspace)
        controller = InformationController(db_session, workspace_access.workspace_id)
        info = await controller.create(db_session, sample_information_data, workspace_access)
        
        assert info.id is not None
        assert info.workspace_id == workspace_access.workspace_id
        assert info.title == sample_information_data.title
        assert info.content == sample_information_data.content
        assert info.info_type == sample_information_data.info_type
        assert info.source_type == sample_information_data.source_type
        assert info.is_player_visible == sample_information_data.is_player_visible
        assert info.importance_level == sample_information_data.importance_level
    
    async def test_get_information_by_id(
        self, 
        db_session: AsyncSession, 
        created_information: Information, 
        test_workspace
    ):
        """Test retrieving information by ID."""
        workspace_access = self.get_workspace_access(test_workspace)
        controller = InformationController(db_session, workspace_access.workspace_id)
        retrieved_info = await controller.get_required(db_session, created_information.id, workspace_access)
        
        assert retrieved_info.id == created_information.id
        assert retrieved_info.title == created_information.title
        assert retrieved_info.content == created_information.content
        assert retrieved_info.info_type == created_information.info_type
        assert retrieved_info.source_type == created_information.source_type
        assert retrieved_info.is_player_visible == created_information.is_player_visible
    
    async def test_update_information(
        self, 
        db_session: AsyncSession, 
        created_information: Information, 
        workspace_access: WorkspaceAccess
    ):
        """Test updating information."""
        controller = InformationController(db_session, workspace_access.workspace_id)
        
        update_data = InformationUpdate(
            title="Updated Temple Secret",
            content="The temple beneath the city contains a portal to the Feywild, not the Shadowfell as previously thought.",
            info_type=InformationType.LORE,
            is_player_visible=True,
            importance_level=5,
            discovery_method="Players discover this by examining the portal's magical signature"
        )
        
        updated_info = await controller.update(db_session, created_information.id, update_data, workspace_access)
        
        assert updated_info.id == created_information.id
        assert updated_info.title == "Updated Temple Secret"
        assert updated_info.content == "The temple beneath the city contains a portal to the Feywild, not the Shadowfell as previously thought."
        assert updated_info.info_type == InformationType.LORE
        assert updated_info.is_player_visible == True
        assert updated_info.importance_level == 5
        assert updated_info.updated_at > created_information.updated_at
    
    async def test_soft_delete_information(
        self, 
        db_session: AsyncSession, 
        created_information: Information, 
        workspace_access: WorkspaceAccess
    ):
        """Test soft deleting information."""
        controller = InformationController(db_session, workspace_access.workspace_id)
        
        result = await controller.delete(db_session, created_information.id, workspace_access)
        assert result is True
        
        # Verify information is soft deleted
        with pytest.raises(HTTPException) as exc_info:
            await controller.get_required(db_session, created_information.id, workspace_access)
        assert exc_info.value.status_code == 404
    
    # Information-Specific Feature Tests
    
    @pytest.mark.parametrize("info_type", [
        InformationType.CLUE,
        InformationType.RUMOR,
        InformationType.SECRET,
        InformationType.LORE,
        InformationType.FACT
    ])
    async def test_get_by_type(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess,
        info_type: InformationType
    ):
        """Test filtering information by type."""
        controller = InformationController(db_session, workspace_access.workspace_id)
        
        # Create information of specific type
        info_data = InformationCreate(
            title=f"Test {info_type.value} Information",
            content=f"This is a {info_type.value} for testing",
            info_type=info_type,
            importance_level=3
        )
        await controller.create(db_session, info_data, workspace_access)
        
        # Create information of different type
        other_type = InformationType.LORE if info_type != InformationType.LORE else InformationType.CLUE
        other_info_data = InformationCreate(
            title=f"Other {other_type.value} Information",
            content=f"This is a {other_type.value} for testing",
            info_type=other_type,
            importance_level=2
        )
        await controller.create(db_session, other_info_data, workspace_access)
        
        # Test type filtering
        info_list = await controller.get_by_type(db_session, info_type, workspace_access)
        
        assert len(info_list) >= 1
        for info in info_list:
            assert info.info_type == info_type
    
    @pytest.mark.parametrize("source_type", [
        SourceType.NPC,
        SourceType.DOCUMENT,
        SourceType.OBSERVATION,
        SourceType.INVESTIGATION
    ])
    async def test_get_by_source_type(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess,
        source_type: SourceType
    ):
        """Test filtering information by source type."""
        controller = InformationController(db_session, workspace_access.workspace_id)
        
        # Create information with specific source type
        info_data = InformationCreate(
            title=f"Information from {source_type.value}",
            content=f"This information comes from {source_type.value}",
            info_type=InformationType.CLUE,
            source_type=source_type,
            importance_level=3
        )
        await controller.create(db_session, info_data, workspace_access)
        
        # Test source type filtering
        info_list = await controller.get_by_source_type(db_session, source_type, workspace_access)
        
        assert len(info_list) >= 1
        for info in info_list:
            assert info.source_type == source_type
    
    async def test_get_player_visible_information(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test filtering information by player visibility."""
        controller = InformationController(db_session, workspace_access.workspace_id)
        
        # Create player-visible information
        visible_info = InformationCreate(
            title="Player Visible Secret",
            content="This information is visible to players",
            info_type=InformationType.CLUE,
            is_player_visible=True,
            importance_level=3
        )
        await controller.create(db_session, visible_info, workspace_access)
        
        # Create GM-only information
        hidden_info = InformationCreate(
            title="GM Only Secret",
            content="This information is hidden from players",
            info_type=InformationType.SECRET,
            is_player_visible=False,
            importance_level=4
        )
        await controller.create(db_session, hidden_info, workspace_access)
        
        # Test player visible filtering
        player_visible = await controller.get_player_visible(db_session, workspace_access)
        
        assert len(player_visible["items"]) >= 1
        for info in player_visible["items"]:
            assert info.is_player_visible == True
    
    async def test_get_gm_only_information(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test filtering information for GM-only visibility."""
        controller = InformationController(db_session, workspace_access.workspace_id)
        
        # Create GM-only information
        gm_info = InformationCreate(
            title="GM Only Lore",
            content="This is sensitive campaign information",
            info_type=InformationType.SECRET,
            is_player_visible=False,
            importance_level=5
        )
        await controller.create(db_session, gm_info, workspace_access)
        
        # Create player-visible information
        player_info = InformationCreate(
            title="Public Lore",
            content="This is general campaign knowledge",
            info_type=InformationType.LORE,
            is_player_visible=True,
            importance_level=2
        )
        await controller.create(db_session, player_info, workspace_access)
        
        # Test GM-only filtering
        gm_only = await controller.get_gm_only(db_session, workspace_access)
        
        assert len(gm_only) >= 1
        for info in gm_only:
            assert info.is_player_visible == False
    
    async def test_get_by_importance_level(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test filtering information by importance level."""
        controller = InformationController(db_session, workspace_access.workspace_id)
        
        # Create information with different importance levels
        info_levels = [
            (1, "Low importance info"),
            (3, "Medium importance info"),
            (5, "High importance info")
        ]
        
        for level, title in info_levels:
            info_data = InformationCreate(
                title=title,
                content=f"Information with importance level {level}",
                info_type=InformationType.CLUE,
                importance_level=level
            )
            await controller.create(db_session, info_data, workspace_access)
        
        # Test importance filtering
        high_importance = await controller.get_by_importance(db_session, workspace_access, min_importance=4)
        
        assert len(high_importance) >= 1
        for info in high_importance:
            assert info.importance_level >= 4
    
    async def test_search_content(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test full-text search across title and content."""
        controller = InformationController(db_session, workspace_access.workspace_id)
        
        # Create searchable information
        searchable_info = [
            InformationCreate(
                title="Dragon's Hoard Location",
                content="The ancient red dragon Pyraxis keeps his treasure in the volcano's heart",
                info_type=InformationType.SECRET,
                importance_level=5
            ),
            InformationCreate(
                title="Village Rumors",
                content="Strange lights have been seen near the old dragon caves at night",
                info_type=InformationType.RUMOR,
                importance_level=2
            ),
            InformationCreate(
                title="Tavern Gossip",
                content="A mysterious stranger asked about ancient maps and volcanic regions",
                info_type=InformationType.CLUE,
                importance_level=3
            ),
        ]
        
        for info_data in searchable_info:
            await controller.create(db_session, info_data, workspace_access)
        
        # Search by keyword
        dragon_info = await controller.search_content(db_session, workspace_access, "dragon")
        assert len(dragon_info) >= 2
        for info in dragon_info:
            assert "dragon" in info.title.lower() or "dragon" in info.content.lower()
        
        # Search by partial match
        volcano_info = await controller.search_content(db_session, workspace_access, "volcano")
        assert len(volcano_info) >= 1
        for info in volcano_info:
            assert "volcano" in info.title.lower() or "volcano" in info.content.lower()
    
    async def test_get_information_stats(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test getting comprehensive information statistics."""
        controller = InformationController(db_session, workspace_access.workspace_id)
        
        # Create diverse information pieces
        info_data_list = [
            InformationCreate(
                title="Common Clue", 
                info_type=InformationType.CLUE, 
                is_player_visible=True, 
                importance_level=1,
                content="Basic clue content"
            ),
            InformationCreate(
                title="Secret Rumor", 
                info_type=InformationType.RUMOR, 
                is_player_visible=False, 
                importance_level=3,
                content="Secret rumor content"
            ),
            InformationCreate(
                title="Important Lore", 
                info_type=InformationType.LORE, 
                is_player_visible=True, 
                importance_level=5,
                content="Important lore content"
            ),
            InformationCreate(
                title="Critical Secret", 
                info_type=InformationType.SECRET, 
                is_player_visible=False, 
                importance_level=5,
                content="Critical secret content"
            ),
        ]
        
        for info_data in info_data_list:
            await controller.create(db_session, info_data, workspace_access)
        
        stats = await controller.get_information_stats(db_session, workspace_access)
        
        # Verify stats structure
        assert "total_information" in stats
        assert "by_type" in stats
        assert "by_source_type" in stats
        assert "by_importance" in stats
        assert "visibility_breakdown" in stats
        assert "average_importance" in stats
        assert "most_important" in stats
        assert "most_recent" in stats
        
        # Verify counts
        assert stats["total_information"] >= 4
        assert stats["by_type"][InformationType.CLUE.value] >= 1
        assert stats["by_type"][InformationType.LORE.value] >= 1
        assert stats["by_type"][InformationType.SECRET.value] >= 1
        assert stats["visibility_breakdown"]["player_visible"] >= 2
        assert stats["visibility_breakdown"]["gm_only"] >= 2
        
        # Verify importance statistics
        assert stats["average_importance"] > 0
        assert stats["by_importance"]["5"] >= 2  # Two level 5 items
    
    # Validation and Error Handling Tests
    
    async def test_information_title_validation(self):
        """Test information title validation."""
        from pydantic import ValidationError
        
        # Test empty title (should be caught by schema validation)
        with pytest.raises(ValidationError):
            InformationCreate(
                title="",
                content="Valid content",
                info_type=InformationType.CLUE
            )
        
        # Test title too long (should be caught by schema validation)
        with pytest.raises(ValidationError):
            InformationCreate(
                title="x" * 256,
                content="Valid content",
                info_type=InformationType.CLUE
            )
    
    async def test_information_content_validation(self):
        """Test information content validation."""
        from pydantic import ValidationError
        
        # Test empty content (should be caught by schema validation)
        with pytest.raises(ValidationError):
            InformationCreate(
                title="Valid Title",
                content="",
                info_type=InformationType.CLUE
            )
    
    async def test_importance_level_validation(self):
        """Test importance level validation."""
        from pydantic import ValidationError
        
        # Test importance level too low
        with pytest.raises(ValidationError):
            InformationCreate(
                title="Valid Title",
                content="Valid content",
                info_type=InformationType.CLUE,
                importance_level=0  # Below minimum
            )
        
        # Test importance level too high
        with pytest.raises(ValidationError):
            InformationCreate(
                title="Valid Title",
                content="Valid content",
                info_type=InformationType.CLUE,
                importance_level=6  # Above maximum
            )
    
    # Workspace Isolation Tests
    
    async def test_workspace_isolation(
        self, 
        db_session: AsyncSession, 
        test_workspace,
        created_information: Information
    ):
        """Test that information is properly isolated by workspace."""
        # Create controller for different workspace
        other_workspace_id = uuid4()
        other_controller = InformationController(db_session, other_workspace_id)
        # Create a mock workspace for the other workspace
        from app.models.workspace import Workspace
        other_workspace = Workspace(
            id=other_workspace_id,
            name="Other Workspace",
            description="Another workspace for testing",
            owner_id=uuid4()
        )
        other_workspace_access = WorkspaceAccess(other_workspace, WorkspaceRole.OWNER)
        
        # Try to get information from different workspace
        with pytest.raises(HTTPException) as exc_info:
            await other_controller.get_required(db_session, created_information.id, other_workspace_access)
        assert exc_info.value.status_code == 404
    
    async def test_list_pagination_workspace_isolation(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test that pagination respects workspace boundaries."""
        controller = InformationController(db_session, workspace_access.workspace_id)
        
        # Create information in test workspace
        for i in range(3):
            info_data = InformationCreate(
                title=f"Test Information {i}",
                content=f"Content for test information {i}",
                info_type=InformationType.CLUE
            )
            await controller.create(db_session, info_data, workspace_access)
        
        # Create information in different workspace
        other_workspace_id = uuid4()
        other_controller = InformationController(db_session, other_workspace_id)
        # Create a mock workspace for the other workspace
        from app.models.workspace import Workspace
        other_workspace = Workspace(
            id=other_workspace_id,
            name="Other Workspace",
            description="Another workspace for testing",
            owner_id=uuid4()
        )
        other_workspace_access = WorkspaceAccess(other_workspace, WorkspaceRole.OWNER)
        
        for i in range(2):
            info_data = InformationCreate(
                title=f"Other Information {i}",
                content=f"Content for other information {i}",
                info_type=InformationType.RUMOR
            )
            await other_controller.create(db_session, info_data, other_workspace_access)
        
        # List information - should only see information from test workspace
        result = await controller.list_with_pagination(
            db_session, workspace_access, page=1, size=10
        )
        
        # Should have at least our 3 test items, but not the 2 from other workspace
        assert result["total"] >= 3
        for info in result["items"]:
            assert info.workspace_id == workspace_access.workspace_id
    
    # Performance and Edge Case Tests
    
    async def test_large_content_handling(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test handling large content strings."""
        controller = InformationController(db_session, workspace_access.workspace_id)
        
        # Create information with large content
        large_content = "This is a very long piece of information content. " * 500
        
        info_data = InformationCreate(
            title="Large Content Information",
            content=large_content,
            info_type=InformationType.LORE,
            importance_level=3
        )
        
        info = await controller.create(db_session, info_data, workspace_access)
        assert info.content == large_content
        
        # Verify it can be retrieved
        retrieved = await controller.get_required(db_session, info.id, workspace_access)
        assert retrieved.content == large_content
    
    async def test_concurrent_information_creation(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test creating multiple information pieces with same titles (should be allowed)."""
        controller = InformationController(db_session, workspace_access.workspace_id)
        
        # Create multiple information pieces with same title
        info_data = InformationCreate(
            title="Duplicate Title",
            content="First piece of information",
            info_type=InformationType.CLUE
        )
        
        info1 = await controller.create(db_session, info_data, workspace_access)
        # Store IDs immediately to avoid lazy loading issues
        info1_id = info1.id
        info1_title = info1.title
        info1_content = info1.content
        
        info_data.content = "Second piece of information"
        info2 = await controller.create(db_session, info_data, workspace_access)
        # Store IDs immediately to avoid lazy loading issues
        info2_id = info2.id
        info2_title = info2.title
        info2_content = info2.content
        
        assert info1_id != info2_id
        assert info1_title == info2_title == "Duplicate Title"
        assert info1_content != info2_content
    
    # Filter and Search Tests
    
    async def test_advanced_filtering(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test advanced filtering with multiple criteria."""
        controller = InformationController(db_session, workspace_access.workspace_id)
        
        # Create diverse information pieces
        info_data_list = [
            InformationCreate(
                title="High Priority Secret", 
                content="Critical secret information",
                info_type=InformationType.SECRET, 
                source_type=SourceType.DOCUMENT,
                is_player_visible=False,
                importance_level=5
            ),
            InformationCreate(
                title="Public Lore", 
                content="General campaign knowledge",
                info_type=InformationType.LORE, 
                source_type=SourceType.DOCUMENT,
                is_player_visible=True,
                importance_level=2
            ),
            InformationCreate(
                title="NPC Secret", 
                content="Secret from an NPC",
                info_type=InformationType.SECRET, 
                source_type=SourceType.NPC,
                is_player_visible=False,
                importance_level=4
            ),
        ]
        
        for info_data in info_data_list:
            await controller.create(db_session, info_data, workspace_access)
        
        # Test multiple filter criteria
        filters = InformationFilter(
            info_type=InformationType.SECRET,
            source_type=SourceType.DOCUMENT,
            is_player_visible=False,
            importance_level=5
        )
        
        result = await controller.list_with_pagination(
            db_session, workspace_access, page=1, size=10, filters=filters
        )
        
        assert len(result["items"]) >= 1
        for info in result["items"]:
            assert info.info_type == InformationType.SECRET
            assert info.source_type == SourceType.DOCUMENT
            assert info.is_player_visible == False
            assert info.importance_level == 5
    
    async def test_search_functionality(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test search functionality across title and content."""
        controller = InformationController(db_session, workspace_access.workspace_id)
        
        # Create searchable information
        searchable_info = [
            InformationCreate(
                title="The Ancient Library",
                content="Contains forbidden knowledge about elemental magic and planar travel",
                info_type=InformationType.LORE,
                importance_level=4
            ),
            InformationCreate(
                title="Merchant's Warning",
                content="Strange creatures have been spotted near the ancient ruins",
                info_type=InformationType.CLUE,
                importance_level=3
            ),
            InformationCreate(
                title="Ritual Components",
                content="The spell requires rare herbs found only in the forbidden forest",
                info_type=InformationType.FACT,
                importance_level=2
            ),
        ]
        
        for info_data in searchable_info:
            await controller.create(db_session, info_data, workspace_access)
        
        # Search by keyword in title
        library_info = await controller.search_content(db_session, workspace_access, "library")
        assert len(library_info) >= 1
        assert any("library" in info.title.lower() for info in library_info)
        
        # Search by keyword in content
        ancient_info = await controller.search_content(db_session, workspace_access, "ancient")
        assert len(ancient_info) >= 2
        for info in ancient_info:
            assert "ancient" in info.title.lower() or "ancient" in info.content.lower()
        
        # Search by partial match
        magic_info = await controller.search_content(db_session, workspace_access, "magic")
        assert len(magic_info) >= 1
        for info in magic_info:
            assert "magic" in info.title.lower() or "magic" in info.content.lower()