import pytest
from uuid import uuid4
from datetime import date, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException

from app.models.user import User
from app.models.workspace import Workspace
from app.models.campaign import JournalEntry, JournalEntryType
from app.api.controllers.campaign import JournalController
from app.api.schemas_dir.campaign import JournalEntryCreate, JournalEntryUpdate, JournalEntryFilter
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
def journal_controller():
    """Create a journal controller."""
    return JournalController()


@pytest.fixture
def workspace_access(test_workspace: Workspace):
    """Create workspace access for testing."""
    return WorkspaceAccess(test_workspace, WorkspaceRole.OWNER)


class TestJournalCRUD:
    """Test Journal CRUD operations."""
    
    async def test_create_journal_entry_basic(
        self, 
        db_session: AsyncSession,
        journal_controller: JournalController,
        workspace_access: WorkspaceAccess
    ):
        """Test basic journal entry creation."""
        entry_data = JournalEntryCreate(
            title="The Adventure Begins",
            content="The party met at the tavern and set off on their quest.",
            entry_type=JournalEntryType.GENERAL,
            entry_date=date.today(),
            is_major_event=False
        )
        
        entry = await journal_controller.create(db_session, entry_data, workspace_access)
        assert entry.title == "The Adventure Begins"
        assert entry.entry_type == JournalEntryType.GENERAL
        assert entry.is_major_event == False
        assert entry.entry_date == date.today()
    
    async def test_create_journal_entry_minimal(
        self, 
        db_session: AsyncSession,
        journal_controller: JournalController,
        workspace_access: WorkspaceAccess
    ):
        """Test creating journal entry with minimal required fields."""
        entry_data = JournalEntryCreate(
            title="Quick Note",
            content="Brief campaign note",
            # entry_type defaults to GENERAL
            # entry_date defaults to today
            # is_major_event defaults to False
        )
        
        entry = await journal_controller.create(db_session, entry_data, workspace_access)
        assert entry.title == "Quick Note"
        assert entry.content == "Brief campaign note"
        assert entry.entry_type == JournalEntryType.GENERAL
        assert entry.entry_date == date.today()
        assert entry.is_major_event == False
    
    async def test_create_major_event_entry(
        self, 
        db_session: AsyncSession,
        journal_controller: JournalController,
        workspace_access: WorkspaceAccess
    ):
        """Test creating a major event journal entry."""
        yesterday = date.today() - timedelta(days=1)
        entry_data = JournalEntryCreate(
            title="The Dragon's Fall",
            content="The ancient red dragon Pyraxes was finally defeated by the heroes.",
            entry_type=JournalEntryType.WORLD_EVENT,
            entry_date=yesterday,
            is_major_event=True
        )
        
        entry = await journal_controller.create(db_session, entry_data, workspace_access)
        assert entry.title == "The Dragon's Fall"
        assert entry.entry_type == JournalEntryType.WORLD_EVENT
        assert entry.is_major_event == True
        assert entry.entry_date == yesterday
    
    async def test_update_journal_entry(
        self, 
        db_session: AsyncSession,
        journal_controller: JournalController,
        workspace_access: WorkspaceAccess
    ):
        """Test updating journal entry."""
        # Create entry
        entry_data = JournalEntryCreate(
            title="Draft Entry",
            content="Initial content",
            entry_type=JournalEntryType.GENERAL
        )
        entry = await journal_controller.create(db_session, entry_data, workspace_access)
        entry_id = entry.id
        
        # Update entry
        update_data = JournalEntryUpdate(
            title="Updated Entry",
            content="Updated content with more details",
            entry_type=JournalEntryType.CAMPAIGN_NOTE,
            is_major_event=True
        )
        
        updated_entry = await journal_controller.update(db_session, entry_id, update_data, workspace_access)
        assert updated_entry.title == "Updated Entry"
        assert updated_entry.content == "Updated content with more details"
        assert updated_entry.entry_type == JournalEntryType.CAMPAIGN_NOTE
        assert updated_entry.is_major_event == True


class TestJournalEntryTypes:
    """Test journal entry type functionality."""
    
    async def test_create_all_entry_types(
        self, 
        db_session: AsyncSession,
        journal_controller: JournalController,
        workspace_access: WorkspaceAccess
    ):
        """Test creating entries with all entry types."""
        entry_types = [
            (JournalEntryType.GENERAL, "General Entry", "A general campaign note"),
            (JournalEntryType.WORLD_EVENT, "World Event", "Something happened in the world"),
            (JournalEntryType.CAMPAIGN_NOTE, "Campaign Note", "DM planning notes")
        ]
        
        created_entries = []
        for entry_type, title, content in entry_types:
            entry_data = JournalEntryCreate(
                title=title,
                content=content,
                entry_type=entry_type
            )
            entry = await journal_controller.create(db_session, entry_data, workspace_access)
            created_entries.append(entry)
            assert entry.entry_type == entry_type
        
        assert len(created_entries) == 3
    
    def test_journal_entry_types_available(self):
        """Test that all journal entry types are available."""
        available_types = [entry_type.value for entry_type in JournalEntryType]
        
        expected_types = ["general", "world_event", "campaign_note"]
        for expected_type in expected_types:
            assert expected_type in available_types
    
    def test_journal_entry_type_values_are_strings(self):
        """Test that journal entry type values are strings."""
        for entry_type in JournalEntryType:
            assert isinstance(entry_type.value, str)
            assert len(entry_type.value) > 0


class TestJournalTimeline:
    """Test journal timeline functionality."""
    
    async def test_timeline_chronological_order(
        self, 
        journal_controller: JournalController, 
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test that timeline entries are returned in chronological order."""
        today = date.today()
        yesterday = today - timedelta(days=1)
        tomorrow = today + timedelta(days=1)
        
        # Create entries in random order
        entries_data = [
            ("Future Event", "Something in the future", tomorrow),
            ("Past Event", "Something in the past", yesterday),
            ("Today Event", "Something today", today)
        ]
        
        for title, content, entry_date in entries_data:
            entry_data = JournalEntryCreate(
                title=title,
                content=content,
                entry_date=entry_date
            )
            await journal_controller.create(db_session, entry_data, workspace_access)
        
        # Get timeline using a temporary controller with db and workspace_id
        temp_controller = JournalController(db_session, workspace_access.workspace_id)
        timeline = await temp_controller.get_timeline(db_session, workspace_access)
        
        assert len(timeline) == 3
        # Check dates are in descending order
        assert timeline[0].entry_date == tomorrow  # Future Event
        assert timeline[1].entry_date == today     # Today Event
        assert timeline[2].entry_date == yesterday # Past Event
    
    async def test_timeline_with_limit(
        self, 
        journal_controller: JournalController, 
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test timeline respects limit parameter."""
        # Create 5 entries
        for i in range(5):
            entry_data = JournalEntryCreate(
                title=f"Entry {i}",
                content=f"Content for entry {i}",
                entry_date=date.today() - timedelta(days=i)
            )
            await journal_controller.create(db_session, entry_data, workspace_access)
        
        # Get timeline with limit of 3 using a temporary controller
        temp_controller = JournalController(db_session, workspace_access.workspace_id)
        timeline = await temp_controller.get_timeline(db_session, workspace_access, limit=3)
        
        assert len(timeline) == 3
        # Should get the most recent 3 entries
        assert timeline[0].title == "Entry 0"
        assert timeline[1].title == "Entry 1"
        assert timeline[2].title == "Entry 2"


class TestMajorEventManagement:
    """Test major event marking functionality."""
    
    async def test_mark_entry_as_major_event(
        self, 
        journal_controller: JournalController, 
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test marking journal entry as major event."""
        # Create regular entry
        entry_data = JournalEntryCreate(
            title="Regular Event",
            content="Just a normal event",
            is_major_event=False
        )
        entry = await journal_controller.create(db_session, entry_data, workspace_access)
        entry_id = entry.id
        
        assert entry.is_major_event == False
        
        # Mark as major event using temporary controller
        temp_controller = JournalController(db_session, workspace_access.workspace_id)
        updated_entry = await temp_controller.mark_major_event(
            db_session, entry_id, True, workspace_access
        )
        
        assert updated_entry.is_major_event == True
        assert updated_entry.id == entry_id
    
    async def test_unmark_major_event(
        self, 
        journal_controller: JournalController, 
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test unmarking journal entry as major event."""
        # Create major event entry
        entry_data = JournalEntryCreate(
            title="Major Event",
            content="This is important!",
            is_major_event=True
        )
        entry = await journal_controller.create(db_session, entry_data, workspace_access)
        entry_id = entry.id
        
        assert entry.is_major_event == True
        
        # Unmark as major event using temporary controller
        temp_controller = JournalController(db_session, workspace_access.workspace_id)
        updated_entry = await temp_controller.mark_major_event(
            db_session, entry_id, False, workspace_access
        )
        
        assert updated_entry.is_major_event == False
        assert updated_entry.id == entry_id
    
    async def test_mark_nonexistent_entry_raises_error(
        self, 
        journal_controller: JournalController, 
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test that marking non-existent entry raises error."""
        fake_entry_id = uuid4()
        
        # Use temporary controller for this legacy method
        temp_controller = JournalController(db_session, workspace_access.workspace_id)
        
        with pytest.raises(HTTPException) as exc_info:
            await temp_controller.mark_major_event(
                db_session, fake_entry_id, True, workspace_access
            )
        
        assert exc_info.value.status_code == 404
        assert "not found" in exc_info.value.detail.lower()


class TestJournalDateFiltering:
    """Test journal date range filtering functionality."""
    
    async def test_get_entries_by_date_range(
        self, 
        db_session: AsyncSession,
        journal_controller: JournalController,
        workspace_access: WorkspaceAccess
    ):
        """Test filtering journal entries by date range."""
        today = date.today()
        yesterday = today - timedelta(days=1)
        tomorrow = today + timedelta(days=1)
        
        # Create entries on different dates
        entries_data = [
            ("Past Entry", "In the past", yesterday),
            ("Today Entry", "Happening today", today),
            ("Future Entry", "In the future", tomorrow)
        ]
        
        for title, content, entry_date in entries_data:
            entry_data = JournalEntryCreate(
                title=title,
                content=content,
                entry_date=entry_date
            )
            await journal_controller.create(db_session, entry_data, workspace_access)
        
        # Test date range filtering through pagination with filters
        filter_obj = JournalEntryFilter(
            entry_date_from=today,
            entry_date_to=today,
            limit=10,
            offset=0
        )
        result = await journal_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert result["total"] == 1
        assert result["items"][0].title == "Today Entry"
        
        # Test broader date range
        filter_obj_all = JournalEntryFilter(
            entry_date_from=yesterday,
            entry_date_to=tomorrow,
            limit=10,
            offset=0
        )
        result_all = await journal_controller.list(
            db_session, workspace_access, filter_obj_all
        )
        
        assert result_all["total"] == 3


class TestJournalPagination:
    """Test journal pagination and search."""
    
    async def test_list_with_pagination(
        self, 
        db_session: AsyncSession,
        journal_controller: JournalController,
        workspace_access: WorkspaceAccess
    ):
        """Test paginated listing of journal entries."""
        # Create multiple entries
        for i in range(7):
            entry_data = JournalEntryCreate(
                title=f"Journal Entry {i}",
                content=f"Content for entry {i}",
                entry_date=date.today() - timedelta(days=i)
            )
            await journal_controller.create(db_session, entry_data, workspace_access)
        
        # Test pagination
        filter_obj = JournalEntryFilter(limit=3, offset=0)
        result = await journal_controller.list(db_session, workspace_access, filter_obj)
        assert result["total"] == 7
        assert len(result["items"]) == 3
        assert result["limit"] == 3
        assert result["offset"] == 0
        
        # Test second page
        filter_obj_page2 = JournalEntryFilter(limit=3, offset=3)
        result_page2 = await journal_controller.list(db_session, workspace_access, filter_obj_page2)
        assert len(result_page2["items"]) == 3
        assert result_page2["offset"] == 3
    
    async def test_list_with_search(
        self, 
        db_session: AsyncSession,
        journal_controller: JournalController,
        workspace_access: WorkspaceAccess
    ):
        """Test searching journal entries."""
        # Create entries with different titles and content
        entries_data = [
            ("Dragon Attack", "The red dragon attacked the village"),
            ("Dragon Negotiations", "Attempted to negotiate with the dragon"),
            ("Tavern Meeting", "Met with the contact at the tavern")
        ]
        
        for title, content in entries_data:
            entry_data = JournalEntryCreate(title=title, content=content)
            await journal_controller.create(db_session, entry_data, workspace_access)
        
        # Search for "Dragon"
        filter_obj = JournalEntryFilter(search="Dragon", limit=10, offset=0)
        result = await journal_controller.list(db_session, workspace_access, filter_obj)
        
        assert result["total"] == 2
        entry_titles = [entry.title for entry in result["items"]]
        assert "Dragon Attack" in entry_titles
        assert "Dragon Negotiations" in entry_titles
        assert "Tavern Meeting" not in entry_titles
    
    async def test_list_with_type_filter(
        self, 
        db_session: AsyncSession,
        journal_controller: JournalController,
        workspace_access: WorkspaceAccess
    ):
        """Test filtering journal entries by type."""
        # Create entries of different types
        entries_data = [
            ("General Note", "general note", JournalEntryType.GENERAL),
            ("World Event", "world event", JournalEntryType.WORLD_EVENT),
            ("Campaign Note", "campaign note", JournalEntryType.CAMPAIGN_NOTE)
        ]
        
        for title, content, entry_type in entries_data:
            entry_data = JournalEntryCreate(
                title=title,
                content=content,
                entry_type=entry_type
            )
            await journal_controller.create(db_session, entry_data, workspace_access)
        
        # Filter by WORLD_EVENT type
        filter_obj = JournalEntryFilter(
            entry_type=JournalEntryType.WORLD_EVENT,
            limit=10,
            offset=0
        )
        result = await journal_controller.list(db_session, workspace_access, filter_obj)
        
        assert result["total"] == 1
        assert result["items"][0].entry_type == JournalEntryType.WORLD_EVENT
        assert result["items"][0].title == "World Event"
    
    async def test_list_with_major_event_filter(
        self, 
        db_session: AsyncSession,
        journal_controller: JournalController,
        workspace_access: WorkspaceAccess
    ):
        """Test filtering journal entries by major event status."""
        # Create mix of major and regular events
        entries_data = [
            ("Regular Event", False),
            ("Major Event 1", True),
            ("Another Regular", False),
            ("Major Event 2", True)
        ]
        
        for title, is_major in entries_data:
            entry_data = JournalEntryCreate(
                title=title,
                content=f"Content for {title}",
                is_major_event=is_major
            )
            await journal_controller.create(db_session, entry_data, workspace_access)
        
        # Filter for major events only
        filter_obj = JournalEntryFilter(is_major_event=True, limit=10, offset=0)
        result = await journal_controller.list(db_session, workspace_access, filter_obj)
        
        assert result["total"] == 2
        major_titles = [entry.title for entry in result["items"]]
        assert "Major Event 1" in major_titles
        assert "Major Event 2" in major_titles
        
        # Filter for non-major events
        filter_obj_regular = JournalEntryFilter(is_major_event=False, limit=10, offset=0)
        result_regular = await journal_controller.list(db_session, workspace_access, filter_obj_regular)
        
        assert result_regular["total"] == 2
        regular_titles = [entry.title for entry in result_regular["items"]]
        assert "Regular Event" in regular_titles
        assert "Another Regular" in regular_titles