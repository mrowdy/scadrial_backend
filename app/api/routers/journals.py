from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_session
from app.core.dependencies import get_workspace_access, WorkspaceAccess
from app.api.controllers.campaign import JournalController
from app.api.schemas_dir.campaign import (
    JournalEntryCreate, JournalEntryUpdate, JournalEntryResponse, JournalEntryListResponse, JournalEntryFilter
)
from app.models.campaign import JournalEntryType

router = APIRouter(prefix="/journals", tags=["journals"])


def get_journal_controller(
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> JournalController:
    """Get a journal controller instance."""
    return JournalController(db, workspace_access.workspace.id)


@router.post("/", response_model=JournalEntryResponse, status_code=status.HTTP_201_CREATED)
async def create_journal_entry(
    entry_data: JournalEntryCreate,
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> JournalEntryResponse:
    """Create a new journal entry."""
    controller = JournalController(db, workspace_access.workspace.id)
    entry = await controller.create(db, entry_data, workspace_access)
    return JournalEntryResponse.model_validate(entry)


@router.get("/", response_model=JournalEntryListResponse)
async def list_journal_entries(
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(20, ge=1, le=100, description="Page size"),
    search: Optional[str] = Query(None, description="Search term"),
    entry_type: Optional[JournalEntryType] = Query(None, description="Filter by entry type"),
    entry_date_from: Optional[date] = Query(None, description="Filter entries from this date"),
    entry_date_to: Optional[date] = Query(None, description="Filter entries up to this date"),
    is_major_event: Optional[bool] = Query(None, description="Filter by major event status"),
    controller: JournalController = Depends(get_journal_controller)
) -> JournalEntryListResponse:
    """List journal entries with pagination and filtering."""
    filters = {}
    if entry_type:
        filters["entry_type"] = entry_type
    if entry_date_from:
        filters["entry_date_from"] = entry_date_from
    if entry_date_to:
        filters["entry_date_to"] = entry_date_to
    if is_major_event is not None:
        filters["is_major_event"] = is_major_event
    
    result = await controller.list_with_pagination(
        page=page,
        size=size,
        search=search,
        filters=filters
    )
    
    return JournalEntryListResponse(
        journal_entries=[JournalEntryResponse.model_validate(entry) for entry in result["items"]],
        total=result["total"],
        page=result["page"],
        size=result["size"]
    )


@router.get("/timeline", response_model=List[JournalEntryResponse])
async def get_journal_timeline(
    limit: int = Query(50, ge=1, le=200, description="Maximum number of entries to return"),
    controller: JournalController = Depends(get_journal_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> List[JournalEntryResponse]:
    """Get journal entries in chronological order (timeline view)."""
    entries = await controller.get_timeline(db, workspace_access, limit)
    return [JournalEntryResponse.model_validate(entry) for entry in entries]


@router.get("/major-events", response_model=List[JournalEntryResponse])
async def get_major_events(
    controller: JournalController = Depends(get_journal_controller)
) -> List[JournalEntryResponse]:
    """Get all journal entries marked as major events."""
    result = await controller.list_with_pagination(
        page=1,
        size=100,
        filters={"is_major_event": True}
    )
    return [JournalEntryResponse.model_validate(entry) for entry in result["items"]]


@router.get("/entry-types", response_model=List[str])
async def get_journal_entry_types() -> List[str]:
    """Get all available journal entry types."""
    return [entry_type.value for entry_type in JournalEntryType]


@router.get("/{entry_id}", response_model=JournalEntryResponse)
async def get_journal_entry(
    entry_id: UUID,
    controller: JournalController = Depends(get_journal_controller)
) -> JournalEntryResponse:
    """Get a specific journal entry by ID."""
    entry = await controller.get_by_id(entry_id)
    if not entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Journal entry not found"
        )
    return JournalEntryResponse.model_validate(entry)


@router.put("/{entry_id}", response_model=JournalEntryResponse)
async def update_journal_entry(
    entry_id: UUID,
    entry_data: JournalEntryUpdate,
    controller: JournalController = Depends(get_journal_controller)
) -> JournalEntryResponse:
    """Update an existing journal entry."""
    entry = await controller.update(entry_id, entry_data)
    if not entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Journal entry not found"
        )
    return JournalEntryResponse.model_validate(entry)


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_journal_entry(
    entry_id: UUID,
    controller: JournalController = Depends(get_journal_controller)
) -> None:
    """Delete a journal entry (soft delete)."""
    success = await controller.delete(entry_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Journal entry not found"
        )


@router.put("/{entry_id}/major-event", response_model=JournalEntryResponse)
async def mark_major_event(
    entry_id: UUID,
    is_major: bool = Query(..., description="Whether to mark as major event"),
    controller: JournalController = Depends(get_journal_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> JournalEntryResponse:
    """Mark or unmark a journal entry as a major event."""
    entry = await controller.mark_major_event(db, entry_id, is_major, workspace_access)
    return JournalEntryResponse.model_validate(entry)


@router.get("/types/{entry_type}", response_model=List[JournalEntryResponse])
async def get_entries_by_type(
    entry_type: JournalEntryType,
    controller: JournalController = Depends(get_journal_controller)
) -> List[JournalEntryResponse]:
    """Get journal entries filtered by type."""
    result = await controller.list_with_pagination(
        page=1,
        size=100,
        filters={"entry_type": entry_type}
    )
    return [JournalEntryResponse.model_validate(entry) for entry in result["items"]]


@router.get("/date-range/{start_date}/{end_date}", response_model=List[JournalEntryResponse])
async def get_entries_by_date_range(
    start_date: date,
    end_date: date,
    controller: JournalController = Depends(get_journal_controller)
) -> List[JournalEntryResponse]:
    """Get journal entries within a date range."""
    result = await controller.list_with_pagination(
        page=1,
        size=200,
        filters={"entry_date_from": start_date, "entry_date_to": end_date}
    )
    return [JournalEntryResponse.model_validate(entry) for entry in result["items"]]