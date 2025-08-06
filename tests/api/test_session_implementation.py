"""
Comprehensive tests for Session implementation - Task 5 completion tests.
Tests the complete session functionality including CRUD, status management, date filtering, and API endpoints.
"""
import pytest
from uuid import uuid4, UUID
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException
from datetime import datetime, timezone, date, timedelta

from app.models.user import User
from app.models.workspace import Workspace, WorkspaceRole
from app.models.campaign import Session, SessionStatus, EntityRelationship, EntityType
from app.api.controllers.campaign import SessionController
from app.api.schemas_dir.campaign import (
    SessionCreate, 
    SessionUpdate, 
    SessionFilter,
    EntityRelationshipCreate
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
async def workspace_access(test_workspace: Workspace):
    """Create a workspace access object with correct structure."""
    return WorkspaceAccess(
        workspace=test_workspace,
        role=WorkspaceRole.OWNER
    )


@pytest.fixture
def session_controller():
    """Create a session controller."""
    return SessionController()


class TestSessionCRUDOperations:
    """Test Session CRUD operations using new EntityController patterns."""
    
    async def test_create_session_with_workspace_access(
        self, 
        db_session: AsyncSession, 
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test session creation using new EntityController pattern."""
        session_data = SessionCreate(
            title="Test Session", 
            description="A test game session",
            status=SessionStatus.PLANNED,
            session_date=date.today() + timedelta(days=7),
            agenda="Test the new characters",
            session_number=1
        )
        
        session = await session_controller.create(
            db_session, session_data, workspace_access
        )
        
        assert session.title == "Test Session"
        assert session.status == SessionStatus.PLANNED
        assert session.workspace_id == workspace_access.workspace_id
        assert session.session_date == date.today() + timedelta(days=7)
        assert session.agenda == "Test the new characters"
        assert session.session_number == 1
        assert session.created_at is not None
        assert session.updated_at is not None
        assert session.deleted_at is None
    
    async def test_get_session_by_id(
        self, 
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test retrieving session by ID."""
        # Create a session first
        session_data = SessionCreate(
            title="The Dragon's Lair",
            description="A dangerous dungeon crawl",
            status=SessionStatus.PLANNED,
            session_date=date.today() + timedelta(days=3),
            session_number=5
        )
        
        created_session = await session_controller.create(
            db_session, session_data, workspace_access
        )
        
        # Retrieve the session
        retrieved_session = await session_controller.get(
            db_session, created_session.id, workspace_access
        )
        
        assert retrieved_session is not None
        assert retrieved_session.id == created_session.id
        assert retrieved_session.title == "The Dragon's Lair"
        assert retrieved_session.status == SessionStatus.PLANNED
        assert retrieved_session.session_number == 5
    
    async def test_get_nonexistent_session(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test retrieving nonexistent session returns None."""
        nonexistent_id = uuid4()
        session = await session_controller.get(
            db_session, nonexistent_id, workspace_access
        )
        assert session is None
    
    async def test_get_required_session_not_found(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test get_required raises HTTPException for nonexistent session."""
        nonexistent_id = uuid4()
        
        with pytest.raises(HTTPException) as exc_info:
            await session_controller.get_required(
                db_session, nonexistent_id, workspace_access
            )
        
        assert exc_info.value.status_code == 404
        assert "not found" in exc_info.value.detail.lower()
    
    async def test_update_session(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test updating session."""
        # Create session
        session_data = SessionCreate(
            title="Original Title",
            description="Original description",
            status=SessionStatus.PLANNED,
            session_date=date.today(),
            session_number=1
        )
        
        session = await session_controller.create(
            db_session, session_data, workspace_access
        )
        original_updated_at = session.updated_at
        
        # Update session
        update_data = SessionUpdate(
            title="Updated Title",
            description="Updated description",
            status=SessionStatus.IN_PROGRESS,
            agenda="Updated agenda",
            notes="Some session notes"
        )
        
        updated_session = await session_controller.update(
            db_session, session.id, update_data, workspace_access
        )
        
        assert updated_session.title == "Updated Title"
        assert updated_session.description == "Updated description"
        assert updated_session.status == SessionStatus.IN_PROGRESS
        assert updated_session.agenda == "Updated agenda"
        assert updated_session.notes == "Some session notes"
        assert updated_session.session_number == 1  # Unchanged
        assert updated_session.updated_at > original_updated_at
    
    async def test_soft_delete_session(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test soft deleting session."""
        # Create session
        session_data = SessionCreate(
            title="To Be Deleted",
            status=SessionStatus.COMPLETED,
            session_number=99
        )
        
        session = await session_controller.create(
            db_session, session_data, workspace_access
        )
        session_id = session.id  # Store ID before delete operation
        
        # Soft delete
        result = await session_controller.delete(
            db_session, session_id, workspace_access, soft_delete=True
        )
        
        assert result is True
        
        # Verify session is soft deleted (not retrievable normally)
        retrieved = await session_controller.get(
            db_session, session_id, workspace_access
        )
        assert retrieved is None
    
    async def test_hard_delete_session(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test hard deleting session."""
        # Create session
        session_data = SessionCreate(
            title="To Be Hard Deleted",
            status=SessionStatus.PLANNED,
            session_number=100
        )
        
        session = await session_controller.create(
            db_session, session_data, workspace_access
        )
        session_id = session.id  # Store ID before delete operation
        
        # Hard delete
        result = await session_controller.delete(
            db_session, session_id, workspace_access, soft_delete=False
        )
        
        assert result is True
        
        # Verify session is completely gone
        retrieved = await session_controller.get(
            db_session, session_id, workspace_access
        )
        assert retrieved is None


class TestSessionStatusManagement:
    """Test session status management and transitions."""
    
    async def test_create_session_with_default_status(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test that new sessions default to PLANNED status."""
        session_data = SessionCreate(
            title="Default Status Session"
            # No status specified - should default to PLANNED
        )
        
        session = await session_controller.create(
            db_session, session_data, workspace_access
        )
        
        assert session.status == SessionStatus.PLANNED
    
    async def test_status_transitions(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test typical session status transitions."""
        # Create planned session
        session_data = SessionCreate(
            title="Status Transition Test",
            status=SessionStatus.PLANNED
        )
        
        session = await session_controller.create(
            db_session, session_data, workspace_access
        )
        assert session.status == SessionStatus.PLANNED
        
        # Transition to IN_PROGRESS
        update_data = SessionUpdate(status=SessionStatus.IN_PROGRESS)
        session = await session_controller.update(
            db_session, session.id, update_data, workspace_access
        )
        assert session.status == SessionStatus.IN_PROGRESS
        
        # Transition to COMPLETED
        update_data = SessionUpdate(
            status=SessionStatus.COMPLETED,
            summary="Session completed successfully"
        )
        session = await session_controller.update(
            db_session, session.id, update_data, workspace_access
        )
        assert session.status == SessionStatus.COMPLETED
        assert session.summary == "Session completed successfully"
    
    async def test_get_by_status_method(
        self, 
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test get_by_status method for session filtering."""
        # Create sessions with different statuses
        planned_data = SessionCreate(title="Planned Session", status=SessionStatus.PLANNED)
        in_progress_data = SessionCreate(title="Active Session", status=SessionStatus.IN_PROGRESS)
        completed_data = SessionCreate(title="Finished Session", status=SessionStatus.COMPLETED)
        
        await session_controller.create(db_session, planned_data, workspace_access)
        await session_controller.create(db_session, in_progress_data, workspace_access)
        await session_controller.create(db_session, completed_data, workspace_access)
        
        # Get planned sessions only using method parameter
        planned_sessions = await session_controller.get_by_status(
            SessionStatus.PLANNED.value, 
            db_session, 
            workspace_access.workspace_id
        )
        assert len(planned_sessions) == 1
        assert planned_sessions[0].title == "Planned Session"
        assert planned_sessions[0].status == SessionStatus.PLANNED
        
        # Get completed sessions
        completed_sessions = await session_controller.get_by_status(
            SessionStatus.COMPLETED.value,
            db_session,
            workspace_access.workspace_id
        )
        assert len(completed_sessions) == 1
        assert completed_sessions[0].title == "Finished Session"
    
    async def test_invalid_session_status_handling(
        self, 
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test handling of invalid session status in get_by_status."""
        with pytest.raises(HTTPException) as exc_info:
            await session_controller.get_by_status(
                "invalid_status", 
                db_session, 
                workspace_access.workspace_id
            )
        
        assert exc_info.value.status_code == 400
        assert "Invalid session status" in exc_info.value.detail
    
    async def test_all_session_statuses_supported(
        self, 
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test that all session statuses can be created."""
        for status in SessionStatus:
            session_data = SessionCreate(
                title=f"Test {status.value} Session",
                status=status
            )
            
            session = await session_controller.create(db_session, session_data, workspace_access)
            assert session.status == status


class TestSessionDateFiltering:
    """Test session date-based filtering and ordering."""
    
    async def test_get_by_date_range(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test filtering sessions by date range."""
        today = date.today()
        yesterday = today - timedelta(days=1)
        tomorrow = today + timedelta(days=1)
        next_week = today + timedelta(days=7)
        
        # Create sessions on different dates
        past_session = SessionCreate(
            title="Past Session",
            session_date=yesterday
        )
        today_session = SessionCreate(
            title="Today Session", 
            session_date=today
        )
        future_session = SessionCreate(
            title="Future Session",
            session_date=tomorrow
        )
        far_future_session = SessionCreate(
            title="Far Future Session",
            session_date=next_week
        )
        
        await session_controller.create(db_session, past_session, workspace_access)
        await session_controller.create(db_session, today_session, workspace_access)
        await session_controller.create(db_session, future_session, workspace_access)
        await session_controller.create(db_session, far_future_session, workspace_access)
        
        # Get sessions for this week (today to tomorrow)
        this_week_sessions = await session_controller.get_by_date_range(
            today, tomorrow, db_session, workspace_access.workspace_id
        )
        
        assert len(this_week_sessions) == 2
        titles = [session.title for session in this_week_sessions]
        assert "Today Session" in titles
        assert "Future Session" in titles
        assert "Past Session" not in titles
        assert "Far Future Session" not in titles
    
    async def test_get_upcoming_sessions(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test getting upcoming sessions (today and later)."""
        today = date.today()
        yesterday = today - timedelta(days=1)
        tomorrow = today + timedelta(days=1)
        
        # Create sessions on different dates
        past_session = SessionCreate(title="Past Session", session_date=yesterday)
        today_session = SessionCreate(title="Today Session", session_date=today)
        future_session = SessionCreate(title="Future Session", session_date=tomorrow)
        
        await session_controller.create(db_session, past_session, workspace_access)
        await session_controller.create(db_session, today_session, workspace_access)
        await session_controller.create(db_session, future_session, workspace_access)
        
        # Get upcoming sessions
        upcoming = await session_controller.get_upcoming_sessions(
            db_session, workspace_access.workspace_id
        )
        
        assert len(upcoming) == 2
        titles = [session.title for session in upcoming]
        assert "Today Session" in titles
        assert "Future Session" in titles
        assert "Past Session" not in titles
    
    async def test_sessions_without_dates(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test handling sessions without dates in date filtering."""
        # Create session without date
        no_date_session = SessionCreate(
            title="No Date Session"
            # session_date not specified (None)
        )
        
        # Create session with date
        dated_session = SessionCreate(
            title="Dated Session",
            session_date=date.today()
        )
        
        await session_controller.create(db_session, no_date_session, workspace_access)
        await session_controller.create(db_session, dated_session, workspace_access)
        
        # Date range filtering should only return sessions with dates
        today = date.today()
        sessions_in_range = await session_controller.get_by_date_range(
            today, today, db_session, workspace_access.workspace_id
        )
        
        assert len(sessions_in_range) == 1
        assert sessions_in_range[0].title == "Dated Session"
    
    async def test_chronological_ordering(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test that date-filtered sessions are ordered chronologically."""
        today = date.today()
        tomorrow = today + timedelta(days=1)
        day_after = today + timedelta(days=2)
        
        # Create sessions in reverse chronological order
        future_session = SessionCreate(title="Day After", session_date=day_after)
        today_session = SessionCreate(title="Today", session_date=today)
        tomorrow_session = SessionCreate(title="Tomorrow", session_date=tomorrow)
        
        await session_controller.create(db_session, future_session, workspace_access)
        await session_controller.create(db_session, today_session, workspace_access)
        await session_controller.create(db_session, tomorrow_session, workspace_access)
        
        # Get all sessions in date range - should be chronologically ordered
        sessions = await session_controller.get_by_date_range(
            today, day_after, db_session, workspace_access.workspace_id
        )
        
        assert len(sessions) == 3
        assert sessions[0].title == "Today"
        assert sessions[1].title == "Tomorrow" 
        assert sessions[2].title == "Day After"


class TestSessionNumbering:
    """Test session numbering functionality."""
    
    async def test_session_number_assignment(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test explicit session number assignment."""
        session_data = SessionCreate(
            title="Session 5",
            session_number=5
        )
        
        session = await session_controller.create(
            db_session, session_data, workspace_access
        )
        
        assert session.session_number == 5
    
    async def test_get_next_session_number(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test getting next available session number."""
        # Initially, next number should be 1
        next_number = await session_controller.get_next_session_number(
            db_session, workspace_access.workspace_id
        )
        assert next_number == 1
        
        # Create sessions with specific numbers
        session1 = SessionCreate(title="Session 1", session_number=1)
        session3 = SessionCreate(title="Session 3", session_number=3)
        session5 = SessionCreate(title="Session 5", session_number=5)
        
        await session_controller.create(db_session, session1, workspace_access)
        await session_controller.create(db_session, session3, workspace_access)
        await session_controller.create(db_session, session5, workspace_access)
        
        # Next number should be 6 (max + 1)
        next_number = await session_controller.get_next_session_number(
            db_session, workspace_access.workspace_id
        )
        assert next_number == 6
    
    async def test_get_ordered_by_number(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test getting sessions ordered by session number."""
        # Create sessions with numbers out of order
        session3 = SessionCreate(title="Session 3", session_number=3)
        session1 = SessionCreate(title="Session 1", session_number=1)
        session_none = SessionCreate(title="No Number")  # session_number=None
        session2 = SessionCreate(title="Session 2", session_number=2)
        
        await session_controller.create(db_session, session3, workspace_access)
        await session_controller.create(db_session, session1, workspace_access)
        await session_controller.create(db_session, session_none, workspace_access)
        await session_controller.create(db_session, session2, workspace_access)
        
        # Get sessions ordered by number
        ordered_sessions = await session_controller.get_ordered_by_number(
            db_session, workspace_access.workspace_id
        )
        
        # Should be ordered by session_number (nulls last)
        assert len(ordered_sessions) == 4
        assert ordered_sessions[0].session_number == 1
        assert ordered_sessions[1].session_number == 2
        assert ordered_sessions[2].session_number == 3
        assert ordered_sessions[3].session_number is None
        assert ordered_sessions[3].title == "No Number"
    
    async def test_sessions_without_numbers(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test handling sessions without numbers in numbering logic."""
        # Create sessions without numbers
        session_a = SessionCreate(title="Session A")
        session_b = SessionCreate(title="Session B")
        
        await session_controller.create(db_session, session_a, workspace_access)
        await session_controller.create(db_session, session_b, workspace_access)
        
        # Next number should still be 1 since no numbered sessions exist
        next_number = await session_controller.get_next_session_number(
            db_session, workspace_access.workspace_id
        )
        assert next_number == 1


class TestSessionFiltering:
    """Test session filtering and pagination functionality."""
    
    async def test_list_sessions_with_pagination(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test listing sessions with pagination."""
        # Create multiple sessions
        sessions_data = [
            SessionCreate(title=f"Session {i}", session_number=i)
            for i in range(1, 6)  # Sessions 1-5
        ]
        
        for session_data in sessions_data:
            await session_controller.create(db_session, session_data, workspace_access)
        
        # Test pagination
        filter_obj = SessionFilter(limit=3, offset=0)
        result = await session_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert len(result["items"]) == 3
        assert result["total"] == 5
        assert result["has_more"] is True
        assert result["limit"] == 3
        assert result["offset"] == 0
    
    async def test_filter_by_status(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test filtering sessions by status."""
        # Create sessions with different statuses
        planned_session = SessionCreate(title="Planned", status=SessionStatus.PLANNED)
        active_session = SessionCreate(title="Active", status=SessionStatus.IN_PROGRESS)
        completed_session = SessionCreate(title="Completed", status=SessionStatus.COMPLETED)
        
        await session_controller.create(db_session, planned_session, workspace_access)
        await session_controller.create(db_session, active_session, workspace_access)
        await session_controller.create(db_session, completed_session, workspace_access)
        
        # Filter by PLANNED status
        filter_obj = SessionFilter(status=SessionStatus.PLANNED)
        result = await session_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert len(result["items"]) == 1
        assert result["items"][0].status == SessionStatus.PLANNED
        assert result["items"][0].title == "Planned"
    
    async def test_filter_by_date_range_in_list(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test date range filtering in list method."""
        today = date.today()
        yesterday = today - timedelta(days=1)
        tomorrow = today + timedelta(days=1)
        
        # Create sessions on different dates
        past_session = SessionCreate(title="Past", session_date=yesterday)
        present_session = SessionCreate(title="Present", session_date=today)
        future_session = SessionCreate(title="Future", session_date=tomorrow)
        
        await session_controller.create(db_session, past_session, workspace_access)
        await session_controller.create(db_session, present_session, workspace_access)
        await session_controller.create(db_session, future_session, workspace_access)
        
        # Filter by date range (today to tomorrow)
        filter_obj = SessionFilter(
            session_date_from=today,
            session_date_to=tomorrow
        )
        result = await session_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert len(result["items"]) == 2
        titles = [session.title for session in result["items"]]
        assert "Present" in titles
        assert "Future" in titles
        assert "Past" not in titles
    
    async def test_search_sessions(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test searching sessions by title and description."""
        # Create sessions with different titles and descriptions
        dragon_session = SessionCreate(
            title="The Dragon's Lair", 
            description="Face the ancient red dragon",
            session_number=1
        )
        treasure_session = SessionCreate(
            title="Treasure Hunt", 
            description="Search for the dragon's hoard",
            session_number=2
        )
        tavern_session = SessionCreate(
            title="The Sleepy Tavern", 
            description="Meet the local contacts",
            session_number=3
        )
        
        await session_controller.create(db_session, dragon_session, workspace_access)
        await session_controller.create(db_session, treasure_session, workspace_access)
        await session_controller.create(db_session, tavern_session, workspace_access)
        
        # Search for "dragon" (should match title and description)
        filter_obj = SessionFilter(search="dragon")
        result = await session_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert len(result["items"]) == 2  # Dragon's Lair and Treasure Hunt
        titles = [session.title for session in result["items"]]
        assert "The Dragon's Lair" in titles
        assert "Treasure Hunt" in titles
        assert "The Sleepy Tavern" not in titles
    
    async def test_session_ordering(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test session ordering options."""
        # Create sessions with different titles and dates
        session_z = SessionCreate(title="Zebra Session", session_date=date.today())
        session_a = SessionCreate(title="Alpha Session", session_date=date.today() + timedelta(days=1))
        
        await session_controller.create(db_session, session_z, workspace_access)
        await session_controller.create(db_session, session_a, workspace_access)
        
        # Test alphabetical ordering
        filter_obj = SessionFilter(order_by="title", order_dir="asc")
        result = await session_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert len(result["items"]) == 2
        assert result["items"][0].title == "Alpha Session"
        assert result["items"][1].title == "Zebra Session"


class TestSessionStatsAndSpecialMethods:
    """Test session statistics and special controller methods."""
    
    async def test_get_session_stats(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test get_session_stats method."""
        # Create sessions with different statuses
        planned_session1 = SessionCreate(title="Planned 1", status=SessionStatus.PLANNED)
        planned_session2 = SessionCreate(title="Planned 2", status=SessionStatus.PLANNED)
        active_session = SessionCreate(title="Active", status=SessionStatus.IN_PROGRESS)
        completed_session = SessionCreate(title="Completed", status=SessionStatus.COMPLETED)
        
        await session_controller.create(db_session, planned_session1, workspace_access)
        await session_controller.create(db_session, planned_session2, workspace_access)
        await session_controller.create(db_session, active_session, workspace_access)
        completed = await session_controller.create(db_session, completed_session, workspace_access)
        
        # Get stats
        stats = await session_controller.get_session_stats(db_session, workspace_access)
        
        assert stats["total_sessions"] == 4
        assert stats["by_status"]["planned"] == 2
        assert stats["by_status"]["in_progress"] == 1
        assert stats["by_status"]["completed"] == 1
        
        # Check most recent session structure
        most_recent = stats["most_recent"]
        assert most_recent is not None
        assert "title" in most_recent
        assert "status" in most_recent
        assert "id" in most_recent
        assert "created_at" in most_recent
        assert most_recent["title"] in ["Planned 1", "Planned 2", "Active", "Completed"]
    
    async def test_get_session_summary(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess  
    ):
        """Test getting session summary information."""
        today = date.today()
        tomorrow = today + timedelta(days=1)
        
        # Create sessions for summary
        upcoming_session = SessionCreate(
            title="Upcoming Session",
            status=SessionStatus.PLANNED,
            session_date=tomorrow,
            session_number=5
        )
        current_session = SessionCreate(
            title="Current Session", 
            status=SessionStatus.IN_PROGRESS,
            session_date=today,
            session_number=4
        )
        
        await session_controller.create(db_session, upcoming_session, workspace_access)
        await session_controller.create(db_session, current_session, workspace_access)
        
        # Get current and upcoming sessions
        current_sessions = await session_controller.get_by_status(
            SessionStatus.IN_PROGRESS.value, db_session, workspace_access.workspace_id
        )
        upcoming_sessions = await session_controller.get_upcoming_sessions(
            db_session, workspace_access.workspace_id
        )
        
        assert len(current_sessions) == 1
        assert current_sessions[0].title == "Current Session"
        
        # Upcoming should include both today and tomorrow sessions
        assert len(upcoming_sessions) >= 1
        titles = [session.title for session in upcoming_sessions]
        assert "Upcoming Session" in titles


class TestSessionWorkspaceIsolation:
    """Test session workspace isolation and access control."""
    
    async def test_session_workspace_isolation(
        self,
        db_session: AsyncSession,
        test_user: User
    ):
        """Test that sessions are isolated by workspace."""
        # Create two workspaces
        workspace1 = Workspace(name="Workspace 1", owner_id=test_user.id, settings={})
        workspace2 = Workspace(name="Workspace 2", owner_id=test_user.id, settings={})
        
        db_session.add(workspace1)
        db_session.add(workspace2)
        await db_session.commit()
        await db_session.refresh(workspace1)
        await db_session.refresh(workspace2) 
        
        # Create workspace access objects
        access1 = WorkspaceAccess(workspace=workspace1, role=WorkspaceRole.OWNER)
        access2 = WorkspaceAccess(workspace=workspace2, role=WorkspaceRole.OWNER)
        
        controller = SessionController()
        
        # Create session in workspace 1
        session_data = SessionCreate(title="Isolated Session", status=SessionStatus.PLANNED)
        session1 = await controller.create(db_session, session_data, access1)
        
        # Try to access from workspace 2 - should not find it
        retrieved = await controller.get(db_session, session1.id, access2)
        assert retrieved is None
    
    async def test_count_sessions(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test counting sessions in workspace."""
        # Initially no sessions
        count = await session_controller.count(db_session, workspace_access)
        assert count == 0
        
        # Create some sessions
        for i in range(3):
            session_data = SessionCreate(
                title=f"Session {i}", 
                status=SessionStatus.PLANNED,
                session_number=i+1
            )
            await session_controller.create(db_session, session_data, workspace_access)
        
        # Count should be 3
        count = await session_controller.count(db_session, workspace_access)
        assert count == 3
        
        # Soft delete one session
        session_data = SessionCreate(title="To Delete", status=SessionStatus.COMPLETED)
        session_to_delete = await session_controller.create(db_session, session_data, workspace_access)
        await session_controller.delete(db_session, session_to_delete.id, workspace_access, soft_delete=True)
        
        # Count should still be 3 (excluding deleted)
        count = await session_controller.count(db_session, workspace_access)
        assert count == 3
        
        # Count with deleted included should be 4
        count_with_deleted = await session_controller.count(db_session, workspace_access, include_deleted=True)
        assert count_with_deleted == 4
    
    async def test_restore_soft_deleted_session(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test restoring a soft-deleted session."""
        # Create and soft delete session
        session_data = SessionCreate(title="To Restore", status=SessionStatus.PLANNED)
        session = await session_controller.create(db_session, session_data, workspace_access)
        session_id = session.id  # Store ID before delete operation
        
        await session_controller.delete(db_session, session_id, workspace_access, soft_delete=True)
        
        # Verify it's deleted
        retrieved = await session_controller.get(db_session, session_id, workspace_access)
        assert retrieved is None
        
        # Restore it
        restored = await session_controller.restore(db_session, session_id, workspace_access)
        assert restored.title == "To Restore"
        assert restored.deleted_at is None
        
        # Should be retrievable again
        retrieved_after_restore = await session_controller.get(db_session, session_id, workspace_access)
        assert retrieved_after_restore is not None
        assert retrieved_after_restore.title == "To Restore"


class TestSessionEnumValidation:
    """Test session status enum validation and values."""
    
    def test_session_status_enum_values(self):
        """Test that session status enum has expected values."""
        assert SessionStatus.PLANNED.value == "planned"
        assert SessionStatus.IN_PROGRESS.value == "in_progress"
        assert SessionStatus.COMPLETED.value == "completed"
        
        # Test all statuses are strings
        for status in SessionStatus:
            assert isinstance(status.value, str)
            assert len(status.value) > 0
    
    def test_session_title_validation_in_schema(self):
        """Test session title validation in schema."""
        # Test valid titles
        valid_data = SessionCreate(
            title="Valid Title",
            status=SessionStatus.PLANNED
        )
        assert valid_data.title == "Valid Title"
        
        # Test title length validation via Pydantic
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            SessionCreate(
                title="",  # Empty title should fail
                status=SessionStatus.PLANNED
            )


class TestSessionComplexScenarios:
    """Test complex session scenarios and edge cases."""
    
    async def test_session_lifecycle_complete(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test complete session lifecycle from planning to completion."""
        # Create planned session
        session_data = SessionCreate(
            title="Complete Lifecycle Session",
            description="Test complete session workflow",
            status=SessionStatus.PLANNED,
            session_date=date.today() + timedelta(days=1),
            agenda="1. Review characters\n2. Start adventure\n3. Combat encounter",
            session_number=1
        )
        
        session = await session_controller.create(db_session, session_data, workspace_access)
        assert session.status == SessionStatus.PLANNED
        assert session.notes is None
        assert session.summary is None
        
        # Start session (transition to IN_PROGRESS)
        start_update = SessionUpdate(
            status=SessionStatus.IN_PROGRESS,
            notes="Session started at 7 PM. All players present."
        )
        session = await session_controller.update(db_session, session.id, start_update, workspace_access)
        assert session.status == SessionStatus.IN_PROGRESS
        assert "Session started" in session.notes
        
        # Complete session
        complete_update = SessionUpdate(
            status=SessionStatus.COMPLETED,
            notes=session.notes + "\nSession ended at 10 PM.",
            summary="Players successfully navigated the first dungeon level. " +
                   "Defeated goblin guards and found the entrance to level 2."
        )
        session = await session_controller.update(db_session, session.id, complete_update, workspace_access)
        assert session.status == SessionStatus.COMPLETED
        assert "Session ended" in session.notes
        assert "first dungeon level" in session.summary
    
    async def test_session_date_edge_cases(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test edge cases with session dates."""
        today = date.today()
        
        # Session exactly today
        today_session = SessionCreate(title="Today Exact", session_date=today)
        session_today = await session_controller.create(db_session, today_session, workspace_access)
        
        # Session without date
        no_date_session = SessionCreate(title="No Date Session")
        session_no_date = await session_controller.create(db_session, no_date_session, workspace_access)
        
        # Get upcoming sessions - should include today's session
        upcoming = await session_controller.get_upcoming_sessions(
            db_session, workspace_access.workspace_id
        )
        
        # Should find today's session but not the one without a date
        titles = [s.title for s in upcoming]
        assert "Today Exact" in titles
        assert "No Date Session" not in titles
        
        # Date range that includes today should find today's session
        today_range = await session_controller.get_by_date_range(
            today, today, db_session, workspace_access.workspace_id
        )
        assert len(today_range) == 1
        assert today_range[0].title == "Today Exact"
    
    async def test_session_number_gaps(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test session numbering with gaps."""
        # Create sessions with gaps in numbering
        session1 = SessionCreate(title="Session 1", session_number=1)
        session5 = SessionCreate(title="Session 5", session_number=5) 
        session10 = SessionCreate(title="Session 10", session_number=10)
        
        await session_controller.create(db_session, session1, workspace_access)
        await session_controller.create(db_session, session5, workspace_access)
        await session_controller.create(db_session, session10, workspace_access)
        
        # Next number should be 11 (max + 1), not filling gaps
        next_number = await session_controller.get_next_session_number(
            db_session, workspace_access.workspace_id
        )
        assert next_number == 11
        
        # Ordered sessions should still be in correct order
        ordered = await session_controller.get_ordered_by_number(
            db_session, workspace_access.workspace_id
        )
        
        assert len(ordered) == 3
        assert ordered[0].session_number == 1
        assert ordered[1].session_number == 5
        assert ordered[2].session_number == 10
    
    async def test_combined_filters(
        self,
        db_session: AsyncSession,
        session_controller: SessionController,
        workspace_access: WorkspaceAccess
    ):
        """Test combining multiple filters."""
        today = date.today()
        tomorrow = today + timedelta(days=1)
        
        # Create sessions with different combinations of attributes
        session1 = SessionCreate(
            title="Planned Future Session",
            status=SessionStatus.PLANNED,
            session_date=tomorrow
        )
        session2 = SessionCreate(
            title="Planned Past Session", 
            status=SessionStatus.PLANNED,
            session_date=today - timedelta(days=1)
        )
        session3 = SessionCreate(
            title="Active Future Session",
            status=SessionStatus.IN_PROGRESS,
            session_date=tomorrow
        )
        
        await session_controller.create(db_session, session1, workspace_access)
        await session_controller.create(db_session, session2, workspace_access)
        await session_controller.create(db_session, session3, workspace_access)
        
        # Filter by status AND date range
        filter_obj = SessionFilter(
            status=SessionStatus.PLANNED,
            session_date_from=today,
            session_date_to=tomorrow + timedelta(days=1)
        )
        result = await session_controller.list(db_session, workspace_access, filter_obj)
        
        # Should only get the planned future session
        assert len(result["items"]) == 1
        assert result["items"][0].title == "Planned Future Session"
        assert result["items"][0].status == SessionStatus.PLANNED
        assert result["items"][0].session_date == tomorrow