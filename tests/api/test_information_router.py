import pytest
from uuid import uuid4
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException

from app.models.user import User
from app.models.workspace import Workspace
from app.models.campaign import Information, InformationType, SourceType
from app.api.controllers.campaign import InformationController
from app.api.schemas_dir.campaign import InformationCreate, InformationUpdate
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
def information_controller(db_session: AsyncSession, test_workspace: Workspace):
    """Create an information controller."""
    return InformationController(db_session, test_workspace.id)


@pytest.fixture
def workspace_access(test_workspace: Workspace):
    """Create workspace access for testing."""
    return WorkspaceAccess(test_workspace, WorkspaceRole.OWNER)


class TestInformationCRUD:
    """Test Information CRUD operations."""
    
    async def test_create_information_basic(self, information_controller: InformationController):
        """Test basic information creation."""
        info_data = InformationCreate(
            title="The Lost Tomb Location",
            content="The ancient tomb lies hidden beneath the old oak tree near the village well.",
            info_type=InformationType.CLUE,
            source_type=SourceType.NPC,
            is_player_visible=False,
            discovery_method="Question the village elder",
            importance_level=3
        )
        
        info = await information_controller.create(info_data)
        assert info.title == "The Lost Tomb Location"
        assert info.info_type == InformationType.CLUE
        assert info.source_type == SourceType.NPC
        assert info.is_player_visible == False
        assert info.importance_level == 3
        assert info.discovery_method == "Question the village elder"
    
    async def test_create_information_minimal(self, information_controller: InformationController):
        """Test creating information with minimal required fields."""
        info_data = InformationCreate(
            title="Quick Note",
            content="The merchant seems nervous when asked about the missing caravan.",
            # info_type defaults to CLUE
            # source_type is optional
            # is_player_visible defaults to False
            # discovery_method is optional
            # importance_level defaults to 1
        )
        
        info = await information_controller.create(info_data)
        assert info.title == "Quick Note"
        assert info.content == "The merchant seems nervous when asked about the missing caravan."
        assert info.info_type == InformationType.CLUE
        assert info.source_type is None
        assert info.is_player_visible == False
        assert info.discovery_method is None
        assert info.importance_level == 1
    
    async def test_create_player_visible_secret(self, information_controller: InformationController):
        """Test creating a player-visible secret information."""
        info_data = InformationCreate(
            title="The Dragon's Weakness",
            content="Ancient texts reveal that the red dragon is vulnerable to cold iron weapons.",
            info_type=InformationType.SECRET,
            source_type=SourceType.DOCUMENT,
            is_player_visible=True,
            discovery_method="Decipher the ancient scroll in the library",
            importance_level=5
        )
        
        info = await information_controller.create(info_data)
        assert info.title == "The Dragon's Weakness"
        assert info.info_type == InformationType.SECRET
        assert info.source_type == SourceType.DOCUMENT
        assert info.is_player_visible == True
        assert info.importance_level == 5
    
    async def test_update_information(self, information_controller: InformationController):
        """Test updating information."""
        # Create information
        info_data = InformationCreate(
            title="Draft Information",
            content="Initial content",
            info_type=InformationType.RUMOR,
            importance_level=1
        )
        info = await information_controller.create(info_data)
        info_id = info.id
        
        # Update information
        update_data = InformationUpdate(
            title="Updated Information",
            content="Updated content with more details",
            info_type=InformationType.FACT,
            source_type=SourceType.INVESTIGATION,
            is_player_visible=True,
            importance_level=4,
            discovery_method="Thoroughly investigate the crime scene"
        )
        
        updated_info = await information_controller.update(info_id, update_data)
        assert updated_info.title == "Updated Information"
        assert updated_info.content == "Updated content with more details"
        assert updated_info.info_type == InformationType.FACT
        assert updated_info.source_type == SourceType.INVESTIGATION
        assert updated_info.is_player_visible == True
        assert updated_info.importance_level == 4
        assert updated_info.discovery_method == "Thoroughly investigate the crime scene"


class TestInformationTypes:
    """Test information type functionality."""
    
    async def test_create_all_information_types(self, information_controller: InformationController):
        """Test creating information with all info types."""
        info_types_data = [
            (InformationType.CLUE, "Missing Person Clue", "The victim was last seen near the docks"),
            (InformationType.RUMOR, "Dragon Sighting", "Travelers speak of a dragon in the mountains"),
            (InformationType.SECRET, "Noble's Secret", "The baron is secretly funding bandits"),
            (InformationType.LORE, "Ancient History", "The kingdom was founded by dragon riders"),
            (InformationType.FACT, "Confirmed Truth", "The merchant guild controls the port taxes")
        ]
        
        created_infos = []
        for info_type, title, content in info_types_data:
            info_data = InformationCreate(
                title=title,
                content=content,
                info_type=info_type
            )
            info = await information_controller.create(info_data)
            created_infos.append(info)
            assert info.info_type == info_type
        
        assert len(created_infos) == 5
    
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
    
    async def test_create_all_source_types(self, information_controller: InformationController):
        """Test creating information with all source types."""
        source_types_data = [
            (SourceType.NPC, "NPC Information", "The innkeeper mentioned strange noises"),
            (SourceType.DOCUMENT, "Document Information", "The journal reveals the truth"),
            (SourceType.OBSERVATION, "Observed Information", "We witnessed the ritual firsthand"),
            (SourceType.INVESTIGATION, "Investigated Information", "Careful examination revealed clues")
        ]
        
        created_infos = []
        for source_type, title, content in source_types_data:
            info_data = InformationCreate(
                title=title,
                content=content,
                source_type=source_type
            )
            info = await information_controller.create(info_data)
            created_infos.append(info)
            assert info.source_type == source_type
        
        assert len(created_infos) == 4
    
    def test_source_types_available(self):
        """Test that all source types are available."""
        available_types = [source_type.value for source_type in SourceType]
        
        expected_types = ["npc", "document", "observation", "investigation"]
        for expected_type in expected_types:
            assert expected_type in available_types
    
    def test_source_type_values_are_strings(self):
        """Test that source type values are strings."""
        for source_type in SourceType:
            assert isinstance(source_type.value, str)
            assert len(source_type.value) > 0


class TestPlayerVisibility:
    """Test player visibility functionality."""
    
    async def test_player_visible_information(
        self, 
        information_controller: InformationController, 
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test getting player-visible information."""
        # Create mix of visible and hidden information
        infos_data = [
            ("Public Clue", "Everyone knows this", True, 3),
            ("Secret DM Note", "Only for DM eyes", False, 2),
            ("Player Discovery", "Players found this out", True, 4),
            ("Hidden Plot", "Secret plot information", False, 5)
        ]
        
        for title, content, is_visible, importance in infos_data:
            info_data = InformationCreate(
                title=title,
                content=content,
                is_player_visible=is_visible,
                importance_level=importance
            )
            await information_controller.create(info_data)
        
        # Get player-visible information
        player_info = await information_controller.get_player_visible(
            db_session, workspace_access, limit=10
        )
        
        assert player_info["total"] == 2
        visible_titles = [info.title for info in player_info["items"]]
        assert "Public Clue" in visible_titles
        assert "Player Discovery" in visible_titles
        assert "Secret DM Note" not in visible_titles
        assert "Hidden Plot" not in visible_titles
    
    async def test_mark_discovered_by_player(
        self, 
        information_controller: InformationController, 
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test marking information as discovered by player."""
        # Create hidden information
        info_data = InformationCreate(
            title="Hidden Secret",
            content="This was hidden from players",
            is_player_visible=False
        )
        info = await information_controller.create(info_data)
        info_id = info.id
        
        assert info.is_player_visible == False
        
        # Mark as discovered by player
        player_id = uuid4()
        updated_info = await information_controller.mark_discovered_by_player(
            db_session, info_id, player_id, workspace_access
        )
        
        assert updated_info.is_player_visible == True
        assert updated_info.id == info_id


class TestImportanceLevels:
    """Test importance level functionality."""
    
    async def test_create_all_importance_levels(self, information_controller: InformationController):
        """Test creating information with all importance levels."""
        importance_data = [
            (1, "Minor Detail", "A small, unimportant note"),
            (2, "Minor Information", "Somewhat relevant information"),
            (3, "Moderate Information", "Moderately important clue"),
            (4, "Important Information", "Very important plot point"),
            (5, "Critical Information", "Campaign-changing revelation")
        ]
        
        created_infos = []
        for importance, title, content in importance_data:
            info_data = InformationCreate(
                title=title,
                content=content,
                importance_level=importance
            )
            info = await information_controller.create(info_data)
            created_infos.append(info)
            assert info.importance_level == importance
        
        assert len(created_infos) == 5
    
    async def test_filter_by_importance(
        self, 
        information_controller: InformationController, 
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test filtering information by minimum importance level."""
        # Create information with different importance levels
        infos_data = [
            ("Minor", "Low importance", 1),
            ("Moderate", "Medium importance", 3),
            ("Critical", "High importance", 5),
            ("Important", "High importance too", 4)
        ]
        
        for title, content, importance in infos_data:
            info_data = InformationCreate(
                title=title,
                content=content,
                importance_level=importance
            )
            await information_controller.create(info_data)
        
        # Filter by minimum importance level 4
        important_info = await information_controller.filter_by_importance(
            db_session, min_importance=4, workspace_access=workspace_access
        )
        
        assert len(important_info) == 2
        important_titles = [info.title for info in important_info]
        assert "Critical" in important_titles
        assert "Important" in important_titles
        assert "Minor" not in important_titles
        assert "Moderate" not in important_titles


class TestInformationFiltering:
    """Test information filtering functionality."""
    
    async def test_filter_by_type(
        self, 
        information_controller: InformationController, 
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test filtering information by type."""
        # Create information of different types
        info_data_list = [
            ("Important Clue", "This is a clue", InformationType.CLUE),
            ("Village Rumor", "This is a rumor", InformationType.RUMOR),
            ("Hidden Secret", "This is a secret", InformationType.SECRET)
        ]
        
        for title, content, info_type in info_data_list:
            info_data = InformationCreate(
                title=title,
                content=content,
                info_type=info_type
            )
            await information_controller.create(info_data)
        
        # Test filtering through pagination with filters
        result = await information_controller.list_with_pagination(
            page=1, 
            size=10, 
            filters={"info_type": InformationType.CLUE.value}
        )
        
        assert result["total"] == 1
        assert result["items"][0].title == "Important Clue"
        assert result["items"][0].info_type == InformationType.CLUE
    
    async def test_filter_by_source_type(self, information_controller: InformationController):
        """Test filtering information by source type."""
        # Create information with different source types
        info_data_list = [
            ("NPC Info", "From an NPC", SourceType.NPC),
            ("Document Info", "From a document", SourceType.DOCUMENT),
            ("Observation Info", "From observation", SourceType.OBSERVATION)
        ]
        
        for title, content, source_type in info_data_list:
            info_data = InformationCreate(
                title=title,
                content=content,
                source_type=source_type
            )
            await information_controller.create(info_data)
        
        # Test filtering through pagination
        result = await information_controller.list_with_pagination(
            page=1, 
            size=10, 
            filters={"source_type": SourceType.DOCUMENT.value}
        )
        
        assert result["total"] == 1
        assert result["items"][0].title == "Document Info"
        assert result["items"][0].source_type == SourceType.DOCUMENT
    
    async def test_filter_player_visible_only(self, information_controller: InformationController):
        """Test filtering for player-visible information only."""
        # Create mix of visible and hidden information
        info_data_list = [
            ("Public Info", "Everyone can see", True),
            ("Secret Info", "Hidden from players", False),
            ("Discovered Info", "Players discovered this", True)
        ]
        
        for title, content, is_visible in info_data_list:
            info_data = InformationCreate(
                title=title,
                content=content,
                is_player_visible=is_visible
            )
            await information_controller.create(info_data)
        
        # Filter for player-visible only
        result = await information_controller.list_with_pagination(
            page=1, 
            size=10, 
            filters={"player_visible_only": True}
        )
        
        assert result["total"] == 2
        visible_titles = [info.title for info in result["items"]]
        assert "Public Info" in visible_titles
        assert "Discovered Info" in visible_titles
        assert "Secret Info" not in visible_titles


class TestInformationPagination:
    """Test information pagination and search."""
    
    async def test_list_with_pagination(self, information_controller: InformationController):
        """Test paginated listing of information."""
        # Create multiple information pieces
        for i in range(7):
            info_data = InformationCreate(
                title=f"Information {i}",
                content=f"Content for information {i}",
                importance_level=(i % 5) + 1
            )
            await information_controller.create(info_data)
        
        # Test pagination
        result = await information_controller.list_with_pagination(page=1, size=3)
        assert result["total"] == 7
        assert len(result["items"]) == 3
        assert result["page"] == 1
        assert result["size"] == 3
        
        # Test second page
        result_page2 = await information_controller.list_with_pagination(page=2, size=3)
        assert len(result_page2["items"]) == 3
        assert result_page2["page"] == 2
    
    async def test_list_with_search(self, information_controller: InformationController):
        """Test searching information."""
        # Create information with different titles and content
        infos_data = [
            ("Dragon Attack", "The dragon attacked the village center"),
            ("Dragon Negotiation", "Attempted to negotiate with the ancient dragon"),
            ("Tavern Meeting", "Met with the mysterious contact at the tavern")
        ]
        
        for title, content in infos_data:
            info_data = InformationCreate(title=title, content=content)
            await information_controller.create(info_data)
        
        # Search for "Dragon"
        result = await information_controller.list_with_pagination(
            page=1, size=10, search="Dragon"
        )
        
        assert result["total"] == 2
        info_titles = [info.title for info in result["items"]]
        assert "Dragon Attack" in info_titles
        assert "Dragon Negotiation" in info_titles
        assert "Tavern Meeting" not in info_titles
    
    async def test_list_with_combined_filters(self, information_controller: InformationController):
        """Test combining multiple filters."""
        # Create information with different properties
        infos_data = [
            ("Public Clue", InformationType.CLUE, True, 3),
            ("Secret Clue", InformationType.CLUE, False, 3),
            ("Public Rumor", InformationType.RUMOR, True, 2),
            ("Secret Rumor", InformationType.RUMOR, False, 4)
        ]
        
        for title, info_type, is_visible, importance in infos_data:
            info_data = InformationCreate(
                title=title,
                content=f"Content for {title}",
                info_type=info_type,
                is_player_visible=is_visible,
                importance_level=importance
            )
            await information_controller.create(info_data)
        
        # Filter for public clues only
        result = await information_controller.list_with_pagination(
            page=1, 
            size=10, 
            filters={
                "info_type": InformationType.CLUE.value,
                "is_player_visible": True
            }
        )
        
        assert result["total"] == 1
        assert result["items"][0].title == "Public Clue"
        assert result["items"][0].info_type == InformationType.CLUE
        assert result["items"][0].is_player_visible == True


class TestInformationDiscovery:
    """Test information discovery methods functionality."""
    
    async def test_information_with_discovery_method(self, information_controller: InformationController):
        """Test information with discovery methods."""
        info_data = InformationCreate(
            title="Hidden Treasure Location",
            content="The treasure is buried under the old oak tree",
            info_type=InformationType.SECRET,
            discovery_method="Search the library for ancient maps, then decipher the cryptic symbols",
            importance_level=5
        )
        
        info = await information_controller.create(info_data)
        assert info.discovery_method == "Search the library for ancient maps, then decipher the cryptic symbols"
        assert info.info_type == InformationType.SECRET
        assert info.importance_level == 5
    
    async def test_information_without_discovery_method(self, information_controller: InformationController):
        """Test information without discovery methods."""
        info_data = InformationCreate(
            title="Common Knowledge",
            content="The king rules from the capital city",
            info_type=InformationType.FACT,
            # discovery_method is None
        )
        
        info = await information_controller.create(info_data)
        assert info.discovery_method is None
        assert info.info_type == InformationType.FACT