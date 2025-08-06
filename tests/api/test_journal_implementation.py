"""
Comprehensive tests for Journal implementation - Task 6 completion tests.
Tests the complete journal functionality including CRUD, timeline features, filtering, and API endpoints.
"""
import pytest
from uuid import uuid4, UUID
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException
from datetime import datetime, timezone, date, timedelta

from app.models.user import User
from app.models.workspace import Workspace, WorkspaceMember, WorkspaceRole
from app.models.campaign import JournalEntry, JournalEntryType
from app.api.controllers.campaign import JournalController
from app.api.schemas_dir.campaign import (
    JournalEntryCreate, 
    JournalEntryUpdate, 
    JournalEntryFilter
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
def journal_controller():
    """Create a journal controller."""
    return JournalController()


@pytest.fixture
async def sample_journal_entries(db_session: AsyncSession, test_workspace: Workspace):
    """Create sample journal entries for testing."""
    # Store workspace ID to avoid lazy loading issues
    workspace_id = test_workspace.id
    
    entries = []
    
    # Create entries with different types and dates
    entries_data = [
        {
            "title": "Campaign Start",
            "content": "The adventure begins in the city of Waterdeep.",
            "entry_type": JournalEntryType.CAMPAIGN_NOTE,
            "entry_date": date(2024, 1, 1),
            "is_major_event": True
        },
        {
            "title": "Dragon Encounter",
            "content": "The party encounters a young red dragon in the mountains.",
            "entry_type": JournalEntryType.WORLD_EVENT,
            "entry_date": date(2024, 1, 15),
            "is_major_event": True
        },
        {
            "title": "Session Notes",
            "content": "Players explored the tavern and met the mysterious stranger.",
            "entry_type": JournalEntryType.GENERAL,
            "entry_date": date(2024, 1, 8),
            "is_major_event": False
        },
        {
            "title": "Political Intrigue",
            "content": "The king has been assassinated, throwing the kingdom into chaos.",
            "entry_type": JournalEntryType.WORLD_EVENT,
            "entry_date": date(2024, 2, 1),
            "is_major_event": True
        },
        {
            "title": "Character Development",
            "content": "Aelindra learned a new spell and gained insight into her past.",
            "entry_type": JournalEntryType.GENERAL,
            "entry_date": date(2024, 1, 22),
            "is_major_event": False
        }
    ]
    
    for entry_data in entries_data:
        entry = JournalEntry(
            workspace_id=workspace_id,
            **entry_data,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        db_session.add(entry)
        entries.append(entry)
    
    await db_session.commit()
    
    # Refresh all entries to get their IDs and ensure all data is loaded
    for entry in entries:
        await db_session.refresh(entry)
        # Access properties now to load them into the object while session is active
        _ = entry.id
        _ = entry.title
        _ = entry.is_major_event
        _ = entry.updated_at
        _ = entry.created_at
        _ = entry.entry_date
    
    return entries


class TestJournalController:
    """Test the JournalController functionality."""
    
    async def test_create_journal_entry(
        self, 
        db_session: AsyncSession,
        journal_controller: JournalController,
        workspace_access: WorkspaceAccess
    ):
        """Test creating a journal entry."""
        entry_data = JournalEntryCreate(
            title="Test Entry",
            content="This is a test journal entry.",
            entry_type=JournalEntryType.GENERAL,
            entry_date=date.today(),
            is_major_event=False
        )
        
        entry = await journal_controller.create(db_session, entry_data, workspace_access)
        
        assert entry is not None
        assert entry.title == "Test Entry"
        assert entry.content == "This is a test journal entry."
        assert entry.entry_type == JournalEntryType.GENERAL
        assert entry.entry_date == date.today()
        assert entry.is_major_event is False
        assert entry.workspace_id == workspace_access.workspace_id
        assert entry.created_at is not None
        assert entry.updated_at is not None
    
    async def test_create_major_event_entry(
        self, 
        db_session: AsyncSession,
        journal_controller: JournalController,
        workspace_access: WorkspaceAccess
    ):
        """Test creating a major event journal entry."""
        entry_data = JournalEntryCreate(
            title="Epic Battle",
            content="The final confrontation with the BBEG.",
            entry_type=JournalEntryType.WORLD_EVENT,
            entry_date=date.today(),
            is_major_event=True
        )
        
        entry = await journal_controller.create(db_session, entry_data, workspace_access)
        
        assert entry.is_major_event is True
        assert entry.entry_type == JournalEntryType.WORLD_EVENT
        assert entry.title == "Epic Battle"
    
    async def test_get_by_id(self, journal_controller: JournalController, sample_journal_entries,
                           db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test retrieving a journal entry by ID."""
        # Store the entry ID to avoid lazy loading issues
        entry_id = sample_journal_entries[0].id
        
        entry = await journal_controller.get(db_session, entry_id, workspace_access)
        
        assert entry is not None
        assert entry.id == entry_id
        assert entry.title == "Campaign Start"
    
    async def test_get_by_id_not_found(self, journal_controller: JournalController,
                                      db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test retrieving a non-existent journal entry."""
        fake_id = uuid4()
        
        entry = await journal_controller.get(db_session, fake_id, workspace_access)
        
        assert entry is None
    
    async def test_update_journal_entry(self, journal_controller: JournalController, sample_journal_entries,
                                       db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test updating a journal entry."""
        # Store the entry ID to avoid lazy loading issues
        entry_id = sample_journal_entries[0].id
        
        update_data = JournalEntryUpdate(
            title="Updated Campaign Start",
            content="Updated content for the campaign beginning.",
            is_major_event=False
        )
        
        updated_entry = await journal_controller.update(db_session, entry_id, update_data, workspace_access)
        
        assert updated_entry is not None
        assert updated_entry.title == "Updated Campaign Start"
        assert updated_entry.content == "Updated content for the campaign beginning."
        assert updated_entry.is_major_event is False
        assert updated_entry.updated_at > updated_entry.created_at
    
    async def test_update_entry_not_found(self, journal_controller: JournalController,
                                         db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test updating a non-existent journal entry raises HTTPException."""
        fake_id = uuid4()
        update_data = JournalEntryUpdate(title="Updated Title")
        
        with pytest.raises(HTTPException) as exc_info:
            await journal_controller.update(db_session, fake_id, update_data, workspace_access)
        
        assert exc_info.value.status_code == 404
        assert "not found" in exc_info.value.detail.lower()
    
    async def test_delete_journal_entry(self, journal_controller: JournalController, sample_journal_entries,
                                       db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test soft deleting a journal entry."""
        # Store the entry ID to avoid lazy loading issues
        entry_id = sample_journal_entries[0].id
        
        deleted_entry = await journal_controller.delete(db_session, entry_id, workspace_access)
        
        assert deleted_entry is not None
        
        # Verify the entry is soft-deleted
        retrieved_entry = await journal_controller.get(db_session, entry_id, workspace_access)
        assert retrieved_entry is None
    
    async def test_delete_entry_not_found(self, journal_controller: JournalController,
                                         db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test deleting a non-existent journal entry raises HTTPException."""
        fake_id = uuid4()
        
        with pytest.raises(HTTPException) as exc_info:
            await journal_controller.delete(db_session, fake_id, workspace_access)
        
        assert exc_info.value.status_code == 404
        assert "not found" in exc_info.value.detail.lower()
    
    async def test_list_with_pagination(
        self, 
        db_session: AsyncSession,
        journal_controller: JournalController, 
        sample_journal_entries,
        workspace_access: WorkspaceAccess
    ):
        """Test listing journal entries with pagination."""
        filter_obj = JournalEntryFilter(limit=3, offset=0)
        result = await journal_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert result["total"] == 5
        assert result["limit"] == 3
        assert result["offset"] == 0
        assert len(result["items"]) == 3
        
        # Check chronological ordering (newest first by entry_date, then created_at)
        items = result["items"]
        assert items[0].entry_date >= items[1].entry_date
    
    async def test_list_with_search(
        self,
        db_session: AsyncSession,
        journal_controller: JournalController, 
        sample_journal_entries,
        workspace_access: WorkspaceAccess
    ):
        """Test searching journal entries by title and content."""
        # Search by title
        filter_obj = JournalEntryFilter(search="Dragon")
        result = await journal_controller.list(
            db_session, workspace_access, filter_obj
        )
        assert result["total"] == 1
        assert result["items"][0].title == "Dragon Encounter"
        
        # Search by content
        filter_obj = JournalEntryFilter(search="tavern")
        result = await journal_controller.list(
            db_session, workspace_access, filter_obj
        )
        assert result["total"] == 1
        assert result["items"][0].content.lower().__contains__("tavern")
    
    async def test_filter_by_entry_type(
        self,
        db_session: AsyncSession,
        journal_controller: JournalController, 
        sample_journal_entries,
        workspace_access: WorkspaceAccess
    ):
        """Test filtering journal entries by type."""
        filter_obj = JournalEntryFilter(entry_type=JournalEntryType.WORLD_EVENT)
        result = await journal_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert result["total"] == 2
        for entry in result["items"]:
            assert entry.entry_type == JournalEntryType.WORLD_EVENT
    
    async def test_filter_by_major_event(
        self,
        db_session: AsyncSession,
        journal_controller: JournalController, 
        sample_journal_entries,
        workspace_access: WorkspaceAccess
    ):
        """Test filtering journal entries by major event status."""
        filter_obj = JournalEntryFilter(is_major_event=True)
        result = await journal_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert result["total"] == 3
        for entry in result["items"]:
            assert entry.is_major_event is True
    
    async def test_filter_by_date_range(
        self,
        db_session: AsyncSession,
        journal_controller: JournalController, 
        sample_journal_entries,
        workspace_access: WorkspaceAccess
    ):
        """Test filtering journal entries by date range."""
        filter_obj = JournalEntryFilter(
            entry_date_from=date(2024, 1, 1),
            entry_date_to=date(2024, 1, 31)
        )
        result = await journal_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert result["total"] == 4  # All entries except the February one
        for entry in result["items"]:
            assert date(2024, 1, 1) <= entry.entry_date <= date(2024, 1, 31)
    
    async def test_filter_from_date_only(
        self,
        db_session: AsyncSession,
        journal_controller: JournalController, 
        sample_journal_entries,
        workspace_access: WorkspaceAccess
    ):
        """Test filtering journal entries from a specific date."""
        filter_obj = JournalEntryFilter(entry_date_from=date(2024, 1, 20))
        result = await journal_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert result["total"] == 2  # Character Development and Political Intrigue
        for entry in result["items"]:
            assert entry.entry_date >= date(2024, 1, 20)
    
    async def test_filter_to_date_only(
        self,
        db_session: AsyncSession,
        journal_controller: JournalController, 
        sample_journal_entries,
        workspace_access: WorkspaceAccess
    ):
        """Test filtering journal entries up to a specific date."""
        filter_obj = JournalEntryFilter(entry_date_to=date(2024, 1, 15))
        result = await journal_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert result["total"] == 3  # Campaign Start, Dragon Encounter, Session Notes
        for entry in result["items"]:
            assert entry.entry_date <= date(2024, 1, 15)
    
    async def test_combined_filters(
        self,
        db_session: AsyncSession,
        journal_controller: JournalController, 
        sample_journal_entries,
        workspace_access: WorkspaceAccess
    ):
        """Test combining multiple filters."""
        filter_obj = JournalEntryFilter(
            entry_type=JournalEntryType.WORLD_EVENT,
            is_major_event=True,
            entry_date_from=date(2024, 1, 1),
            entry_date_to=date(2024, 1, 31)
        )
        result = await journal_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert result["total"] == 1  # Only Dragon Encounter
        entry = result["items"][0]
        assert entry.title == "Dragon Encounter"
        assert entry.entry_type == JournalEntryType.WORLD_EVENT
        assert entry.is_major_event is True
    
    async def test_get_timeline(self, journal_controller: JournalController, sample_journal_entries, 
                              db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test getting journal entries in chronological timeline order."""
        # Create a temporary controller with db and workspace_id for this legacy method
        temp_controller = JournalController(db_session, workspace_access.workspace_id)
        entries = await temp_controller.get_timeline(db_session, workspace_access, limit=10)
        
        assert len(entries) == 5
        
        # Verify chronological ordering (newest first)
        for i in range(len(entries) - 1):
            current_date = entries[i].entry_date
            next_date = entries[i + 1].entry_date
            assert current_date >= next_date
    
    async def test_get_timeline_with_limit(self, journal_controller: JournalController, sample_journal_entries,
                                         db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test getting timeline with a limit."""
        # Create a temporary controller with db and workspace_id for this legacy method
        temp_controller = JournalController(db_session, workspace_access.workspace_id)
        entries = await temp_controller.get_timeline(db_session, workspace_access, limit=3)
        
        assert len(entries) == 3
        # Should get the 3 most recent entries
        assert entries[0].entry_date == date(2024, 2, 1)  # Political Intrigue
    
    async def test_mark_major_event(self, journal_controller: JournalController, sample_journal_entries,
                                  db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test marking an entry as a major event."""
        # Find a non-major event entry and store its ID to avoid lazy loading issues
        general_entry = next(entry for entry in sample_journal_entries 
                           if not entry.is_major_event)
        general_entry_id = general_entry.id
        original_updated_at = general_entry.updated_at
        
        # Create a temporary controller with db and workspace_id for this legacy method
        temp_controller = JournalController(db_session, workspace_access.workspace_id)
        
        # Mark it as a major event
        updated_entry = await temp_controller.mark_major_event(
            db_session, general_entry_id, True, workspace_access
        )
        
        assert updated_entry.is_major_event is True
        assert updated_entry.updated_at > original_updated_at
    
    async def test_unmark_major_event(self, journal_controller: JournalController, sample_journal_entries,
                                    db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test unmarking an entry as a major event."""
        # Find a major event entry and store its ID to avoid lazy loading issues
        major_entry = next(entry for entry in sample_journal_entries 
                         if entry.is_major_event)
        major_entry_id = major_entry.id
        original_updated_at = major_entry.updated_at
        
        # Create a temporary controller with db and workspace_id for this legacy method
        temp_controller = JournalController(db_session, workspace_access.workspace_id)
        
        # Unmark it as a major event
        updated_entry = await temp_controller.mark_major_event(
            db_session, major_entry_id, False, workspace_access
        )
        
        assert updated_entry.is_major_event is False
        assert updated_entry.updated_at > original_updated_at
    
    async def test_mark_major_event_not_found(self, journal_controller: JournalController,
                                            db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test marking a non-existent entry as major event."""
        fake_id = uuid4()
        
        # Create a temporary controller with db and workspace_id for this legacy method
        temp_controller = JournalController(db_session, workspace_access.workspace_id)
        
        with pytest.raises(HTTPException) as exc_info:
            await temp_controller.mark_major_event(db_session, fake_id, True, workspace_access)
        
        assert exc_info.value.status_code == 404
        assert "Journal entry not found" in exc_info.value.detail


class TestJournalWorkspaceIsolation:
    """Test workspace isolation for journal entries."""
    
    async def test_workspace_isolation(self, db_session: AsyncSession, test_user: User):
        """Test that journal entries are isolated by workspace."""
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
        controller1 = JournalController()
        controller2 = JournalController()
        
        # Create workspace access objects
        workspace1_access = WorkspaceAccess(workspace=workspace1, role=WorkspaceRole.OWNER)
        workspace2_access = WorkspaceAccess(workspace=workspace2, role=WorkspaceRole.OWNER)
        
        # Create entries in both workspaces
        entry_data = JournalEntryCreate(
            title="Test Entry",
            content="Test content",
            entry_type=JournalEntryType.GENERAL
        )
        
        entry1 = await controller1.create(db_session, entry_data, workspace1_access)
        entry2 = await controller2.create(db_session, entry_data, workspace2_access)
        
        # Store entry IDs to avoid lazy loading issues
        entry1_id = entry1.id
        entry2_id = entry2.id
        
        # Verify entries are isolated
        assert entry1.workspace_id == workspace1_id
        assert entry2.workspace_id == workspace2_id
        
        # Controller 1 should only see entries from workspace 1
        filter_obj1 = JournalEntryFilter()
        result1 = await controller1.list(db_session, workspace1_access, filter_obj1)
        assert result1["total"] == 1
        assert result1["items"][0].id == entry1_id
        
        # Controller 2 should only see entries from workspace 2
        filter_obj2 = JournalEntryFilter()
        result2 = await controller2.list(db_session, workspace2_access, filter_obj2)
        assert result2["total"] == 1
        assert result2["items"][0].id == entry2_id
        
        # Cross-workspace access should not work
        entry_from_other = await controller1.get(db_session, entry2_id, workspace1_access)
        assert entry_from_other is None


class TestJournalValidation:
    """Test journal entry validation and business rules."""
    
    async def test_create_with_minimal_data(
        self,
        db_session: AsyncSession,
        journal_controller: JournalController,
        workspace_access: WorkspaceAccess
    ):
        """Test creating a journal entry with minimal required data."""
        entry_data = JournalEntryCreate(
            title="Minimal Entry",
            content="Just the basics."
        )
        
        entry = await journal_controller.create(db_session, entry_data, workspace_access)
        
        assert entry.title == "Minimal Entry"
        assert entry.content == "Just the basics."
        assert entry.entry_type == JournalEntryType.GENERAL  # Default
        assert entry.is_major_event is False  # Default
        assert entry.entry_date is not None  # Should default to today
    
    async def test_create_with_all_fields(
        self,
        db_session: AsyncSession,
        journal_controller: JournalController,
        workspace_access: WorkspaceAccess
    ):
        """Test creating a journal entry with all fields specified."""
        entry_data = JournalEntryCreate(
            title="Complete Entry",
            content="Full entry with all fields.",
            entry_type=JournalEntryType.CAMPAIGN_NOTE,
            entry_date=date(2024, 6, 15),
            is_major_event=True
        )
        
        entry = await journal_controller.create(db_session, entry_data, workspace_access)
        
        assert entry.title == "Complete Entry"
        assert entry.content == "Full entry with all fields."
        assert entry.entry_type == JournalEntryType.CAMPAIGN_NOTE
        assert entry.entry_date == date(2024, 6, 15)
        assert entry.is_major_event is True
    
    async def test_update_partial_fields(self, journal_controller: JournalController,
                                        db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test updating only some fields of a journal entry."""
        # Create an entry
        entry_data = JournalEntryCreate(
            title="Original Title",
            content="Original content",
            entry_type=JournalEntryType.GENERAL,
            is_major_event=False
        )
        entry = await journal_controller.create(db_session, entry_data, workspace_access)
        entry_id = entry.id
        
        # Update only the title and major event status
        update_data = JournalEntryUpdate(
            title="Updated Title",
            is_major_event=True
        )
        updated_entry = await journal_controller.update(db_session, entry_id, update_data, workspace_access)
        
        assert updated_entry.title == "Updated Title"
        assert updated_entry.content == "Original content"  # Unchanged
        assert updated_entry.entry_type == JournalEntryType.GENERAL  # Unchanged
        assert updated_entry.is_major_event is True  # Changed


class TestJournalTimelineFeatures:
    """Test journal timeline and chronological features."""
    
    async def test_chronological_ordering(
        self, 
        db_session: AsyncSession,
        journal_controller: JournalController, 
        sample_journal_entries,
        workspace_access: WorkspaceAccess
    ):
        """Test that entries are ordered chronologically."""
        filter_obj = JournalEntryFilter(limit=10, order_by="entry_date", order_dir="desc")
        result = await journal_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        entries = result["items"]
        assert len(entries) == 5
        
        # Should be ordered by entry_date desc, then created_at desc
        expected_order = [
            "Political Intrigue",  # 2024-02-01
            "Character Development",  # 2024-01-22
            "Dragon Encounter",  # 2024-01-15
            "Session Notes",  # 2024-01-08
            "Campaign Start"  # 2024-01-01
        ]
        
        actual_order = [entry.title for entry in entries]
        assert actual_order == expected_order
    
    async def test_timeline_with_same_dates(
        self,
        db_session: AsyncSession,
        journal_controller: JournalController,
        workspace_access: WorkspaceAccess
    ):
        """Test timeline ordering when entries have the same date."""
        same_date = date.today()
        
        # Create multiple entries with the same date
        for i in range(3):
            entry_data = JournalEntryCreate(
                title=f"Entry {i + 1}",
                content=f"Content for entry {i + 1}",
                entry_date=same_date
            )
            await journal_controller.create(db_session, entry_data, workspace_access)
            # Small delay to ensure different created_at times
            import asyncio
            await asyncio.sleep(0.01)
        
        filter_obj = JournalEntryFilter(order_by="created_at", order_dir="desc")
        result = await journal_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        # Should be ordered by created_at desc for same dates
        entries = result["items"]
        same_date_entries = [e for e in entries if e.entry_date == same_date]
        
        assert len(same_date_entries) == 3
        assert same_date_entries[0].title == "Entry 3"  # Most recent
        assert same_date_entries[1].title == "Entry 2"
        assert same_date_entries[2].title == "Entry 1"  # Oldest


class TestJournalAdvancedFeatures:
    """Test advanced journal features like tags and content search."""
    
    async def test_basic_content_preservation(
        self,
        db_session: AsyncSession,
        journal_controller: JournalController,
        workspace_access: WorkspaceAccess
    ):
        """Test that basic entry content is properly stored and retrieved."""
        entry_data = JournalEntryCreate(
            title="Content Entry",
            content="Entry with detailed content for preservation testing."
        )
        
        entry = await journal_controller.create(db_session, entry_data, workspace_access)
        
        # Test that all basic fields are preserved
        assert entry.title == "Content Entry"
        assert entry.content == "Entry with detailed content for preservation testing."
        assert entry.entry_type == JournalEntryType.GENERAL
        assert entry.is_major_event is False
        assert entry.workspace_id == workspace_access.workspace_id
    
    async def test_content_search_case_insensitive(
        self,
        db_session: AsyncSession,
        journal_controller: JournalController,
        workspace_access: WorkspaceAccess
    ):
        """Test that content search is case-insensitive."""
        entry_data = JournalEntryCreate(
            title="Search Test",
            content="This contains UPPERCASE and lowercase words."
        )
        await journal_controller.create(db_session, entry_data, workspace_access)
        
        # Search with different cases
        filter_obj1 = JournalEntryFilter(search="UPPERCASE")
        result1 = await journal_controller.list(
            db_session, workspace_access, filter_obj1
        )
        filter_obj2 = JournalEntryFilter(search="uppercase")
        result2 = await journal_controller.list(
            db_session, workspace_access, filter_obj2
        )
        filter_obj3 = JournalEntryFilter(search="UpPeRcAsE")
        result3 = await journal_controller.list(
            db_session, workspace_access, filter_obj3
        )
        
        assert result1["total"] == 1
        assert result2["total"] == 1
        assert result3["total"] == 1
    
    async def test_search_partial_matches(
        self,
        db_session: AsyncSession,
        journal_controller: JournalController,
        workspace_access: WorkspaceAccess
    ):
        """Test that search finds partial matches."""
        entry_data = JournalEntryCreate(
            title="Adventure Log",
            content="The party encountered a mysterious artifact."
        )
        await journal_controller.create(db_session, entry_data, workspace_access)
        
        # Search for partial words
        filter_obj1 = JournalEntryFilter(search="Advent")
        result1 = await journal_controller.list(
            db_session, workspace_access, filter_obj1
        )
        filter_obj2 = JournalEntryFilter(search="artifact")
        result2 = await journal_controller.list(
            db_session, workspace_access, filter_obj2
        )
        filter_obj3 = JournalEntryFilter(search="myster")
        result3 = await journal_controller.list(
            db_session, workspace_access, filter_obj3
        )
        
        assert result1["total"] == 1
        assert result2["total"] == 1 
        assert result3["total"] == 1


class TestJournalPerformance:
    """Test journal performance and edge cases."""
    
    async def test_large_pagination(
        self,
        db_session: AsyncSession,
        journal_controller: JournalController,
        workspace_access: WorkspaceAccess
    ):
        """Test pagination with larger datasets."""
        # Create many entries
        for i in range(25):
            entry_data = JournalEntryCreate(
                title=f"Entry {i:02d}",
                content=f"Content for entry number {i}",
                entry_date=date.today() - timedelta(days=i)
            )
            await journal_controller.create(db_session, entry_data, workspace_access)
        
        # Test first page
        filter_obj1 = JournalEntryFilter(limit=10, offset=0)
        result1 = await journal_controller.list(
            db_session, workspace_access, filter_obj1
        )
        assert result1["total"] == 25
        assert len(result1["items"]) == 10
        assert result1["offset"] == 0
        
        # Test second page
        filter_obj2 = JournalEntryFilter(limit=10, offset=10)
        result2 = await journal_controller.list(
            db_session, workspace_access, filter_obj2
        )
        assert len(result2["items"]) == 10
        assert result2["offset"] == 10
        
        # Test last page
        filter_obj3 = JournalEntryFilter(limit=10, offset=20)
        result3 = await journal_controller.list(
            db_session, workspace_access, filter_obj3
        )
        assert len(result3["items"]) == 5  # Remaining entries
        assert result3["offset"] == 20
    
    async def test_empty_search_results(
        self,
        db_session: AsyncSession,
        journal_controller: JournalController,
        workspace_access: WorkspaceAccess
    ):
        """Test handling of empty search results."""
        filter_obj = JournalEntryFilter(search="nonexistent")
        result = await journal_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert result["total"] == 0
        assert len(result["items"]) == 0
        assert result["offset"] == 0
    
    async def test_filter_with_no_matches(
        self,
        db_session: AsyncSession,
        journal_controller: JournalController, 
        sample_journal_entries,
        workspace_access: WorkspaceAccess
    ):
        """Test filters that return no results."""
        filter_obj = JournalEntryFilter(
            entry_type=JournalEntryType.GENERAL,
            is_major_event=True  # No general entries are major events
        )
        result = await journal_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert result["total"] == 0
        assert len(result["items"]) == 0