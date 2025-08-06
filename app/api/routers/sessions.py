from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_session
from app.core.dependencies import get_workspace_access, WorkspaceAccess
from app.api.controllers.campaign import SessionController
from app.api.schemas_dir.campaign import (
    SessionCreate, SessionUpdate, SessionResponse, SessionListResponse, SessionFilter
)
from app.models.campaign import SessionStatus

router = APIRouter(prefix="/sessions", tags=["sessions"])


# Legacy dependency function - kept for potential backward compatibility
def get_session_controller(
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> SessionController:
    """Get a session controller instance (legacy)."""
    return SessionController(db, workspace_access.workspace.id)


@router.post("/", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
async def create_session(
    session_data: SessionCreate,
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> SessionResponse:
    """Create a new session."""
    controller = SessionController()
    session = await controller.create(db, session_data, workspace_access)
    return SessionResponse.model_validate(session)


@router.get("/", response_model=SessionListResponse)
async def list_sessions(
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(20, ge=1, le=100, description="Page size"),
    search: Optional[str] = Query(None, description="Search term"),
    status_filter: Optional[SessionStatus] = Query(None, alias="status", description="Filter by session status"),
    session_date_from: Optional[date] = Query(None, description="Filter sessions from this date"),
    session_date_to: Optional[date] = Query(None, description="Filter sessions up to this date"),
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> SessionListResponse:
    """List sessions with pagination and filtering."""
    controller = SessionController()
    
    # Create filter object
    filter_obj = SessionFilter(
        search=search,
        status=status_filter,
        session_date_from=session_date_from,
        session_date_to=session_date_to,
        limit=size,
        offset=(page - 1) * size
    )
    
    result = await controller.list(db, workspace_access, filter_obj)
    
    return SessionListResponse(
        sessions=[SessionResponse.model_validate(session) for session in result["items"]],
        total=result["total"],
        page=page,
        size=size
    )


@router.get("/{session_id}", response_model=SessionResponse)
async def get_session(
    session_id: UUID,
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> SessionResponse:
    """Get a specific session by ID."""
    controller = SessionController()
    session = await controller.get_required(db, session_id, workspace_access)
    return SessionResponse.model_validate(session)


@router.put("/{session_id}", response_model=SessionResponse)
async def update_session(
    session_id: UUID,
    session_data: SessionUpdate,
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> SessionResponse:
    """Update an existing session."""
    controller = SessionController()
    session = await controller.update(db, session_id, session_data, workspace_access)
    return SessionResponse.model_validate(session)


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(
    session_id: UUID,
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> None:
    """Delete a session (soft delete)."""
    controller = SessionController()
    await controller.delete(db, session_id, workspace_access, soft_delete=True)


@router.get("/status/{session_status}", response_model=List[SessionResponse])
async def get_sessions_by_status(
    session_status: SessionStatus,
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> List[SessionResponse]:
    """Get sessions filtered by status."""
    controller = SessionController()
    sessions = await controller.get_by_status(
        session_status.value, db, workspace_access.workspace_id
    )
    return [SessionResponse.model_validate(session) for session in sessions]


@router.get("/date-range/{start_date}/{end_date}", response_model=List[SessionResponse])
async def get_sessions_by_date_range(
    start_date: date,
    end_date: date,
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> List[SessionResponse]:
    """Get sessions within a date range."""
    controller = SessionController()
    sessions = await controller.get_by_date_range(
        start_date, end_date, db, workspace_access.workspace_id
    )
    return [SessionResponse.model_validate(session) for session in sessions]


@router.get("/upcoming", response_model=List[SessionResponse])
async def get_upcoming_sessions(
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> List[SessionResponse]:
    """Get sessions scheduled for today or later."""
    controller = SessionController()
    sessions = await controller.get_upcoming_sessions(db, workspace_access.workspace_id)
    return [SessionResponse.model_validate(session) for session in sessions]


@router.get("/ordered", response_model=List[SessionResponse])
async def get_sessions_ordered_by_number(
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> List[SessionResponse]:
    """Get sessions ordered by session number."""
    controller = SessionController()
    sessions = await controller.get_ordered_by_number(db, workspace_access.workspace_id)
    return [SessionResponse.model_validate(session) for session in sessions]


@router.get("/next-number", response_model=Dict[str, int])
async def get_next_session_number(
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> Dict[str, int]:
    """Get the next available session number."""
    controller = SessionController()
    next_number = await controller.get_next_session_number(db, workspace_access.workspace_id)
    return {"next_session_number": next_number}


@router.get("/status-types", response_model=List[str])
async def get_session_status_types() -> List[str]:
    """Get all available session status types."""
    return [status.value for status in SessionStatus]


@router.get("/stats", response_model=Dict[str, Any])
async def get_session_stats(
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> Dict[str, Any]:
    """Get session statistics for the workspace."""
    controller = SessionController()
    return await controller.get_session_stats(db, workspace_access)