from typing import List, Optional, Dict, Any
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_session
from app.core.dependencies import get_workspace_access, WorkspaceAccess
from app.api.controllers.campaign import InformationController
from app.api.schemas_dir.campaign import (
    InformationCreate, InformationUpdate, InformationResponse, InformationListResponse, InformationFilter
)
from app.models.campaign import InformationType, SourceType

router = APIRouter(prefix="/information", tags=["information"])


def get_information_controller(
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> InformationController:
    """Get an information controller instance."""
    return InformationController(db, workspace_access.workspace.id)


@router.post("/", response_model=InformationResponse, status_code=status.HTTP_201_CREATED)
async def create_information(
    info_data: InformationCreate,
    controller: InformationController = Depends(get_information_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> InformationResponse:
    """Create a new information piece."""
    info = await controller.create(db, info_data, workspace_access)
    return InformationResponse.model_validate(info)


@router.get("/", response_model=InformationListResponse)
async def list_information(
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(20, ge=1, le=100, description="Page size"),
    search: Optional[str] = Query(None, description="Search term"),
    info_type: Optional[InformationType] = Query(None, description="Filter by information type"),
    source_type: Optional[SourceType] = Query(None, description="Filter by source type"),
    is_player_visible: Optional[bool] = Query(None, description="Filter by player visibility"),
    importance_level: Optional[int] = Query(None, ge=1, le=5, description="Filter by exact importance level"),
    player_visible_only: bool = Query(False, description="Show only player-visible information"),
    controller: InformationController = Depends(get_information_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> InformationListResponse:
    """List information with pagination and filtering."""
    filters = InformationFilter()
    if info_type:
        filters.info_type = info_type
    if source_type:
        filters.source_type = source_type
    if is_player_visible is not None:
        filters.is_player_visible = is_player_visible
    if importance_level is not None:
        filters.importance_level = importance_level
    if player_visible_only:
        filters.player_visible_only = True
    
    result = await controller.list_with_pagination(
        db, workspace_access, page=page, size=size, search=search, filters=filters
    )
    
    return InformationListResponse(
        information=[InformationResponse.model_validate(info) for info in result["items"]],
        total=result["total"],
        page=result["page"],
        size=result["size"]
    )


@router.get("/player-visible", response_model=List[InformationResponse])
async def get_player_visible_information(
    limit: int = Query(50, ge=1, le=200, description="Maximum number of entries to return"),
    offset: int = Query(0, ge=0, description="Number of entries to skip"),
    controller: InformationController = Depends(get_information_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> List[InformationResponse]:
    """Get information visible to players."""
    result = await controller.get_player_visible(db, workspace_access, limit, offset)
    return [InformationResponse.model_validate(info) for info in result["items"]]


@router.get("/types", response_model=List[str])
async def get_information_types() -> List[str]:
    """Get all available information types."""
    return [info_type.value for info_type in InformationType]


@router.get("/source-types", response_model=List[str])
async def get_source_types() -> List[str]:
    """Get all available source types."""
    return [source_type.value for source_type in SourceType]


@router.get("/importance/{min_importance}", response_model=List[InformationResponse])
async def get_information_by_importance(
    min_importance: int,
    controller: InformationController = Depends(get_information_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> List[InformationResponse]:
    """Get information filtered by minimum importance level."""
    information = await controller.filter_by_importance(db, min_importance, workspace_access)
    return [InformationResponse.model_validate(info) for info in information]


@router.get("/types/{info_type}", response_model=List[InformationResponse])
async def get_information_by_type(
    info_type: InformationType,
    controller: InformationController = Depends(get_information_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> List[InformationResponse]:
    """Get information filtered by type."""
    info_list = await controller.get_by_type(db, info_type, workspace_access)
    return [InformationResponse.model_validate(info) for info in info_list]


@router.get("/source-types/{source_type}", response_model=List[InformationResponse])
async def get_information_by_source_type(
    source_type: SourceType,
    controller: InformationController = Depends(get_information_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> List[InformationResponse]:
    """Get information filtered by source type."""
    info_list = await controller.get_by_source_type(db, source_type, workspace_access)
    return [InformationResponse.model_validate(info) for info in info_list]


@router.get("/search", response_model=List[InformationResponse])
async def search_information_content(
    search_term: str = Query(..., description="Search term to find in title and content"),
    controller: InformationController = Depends(get_information_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> List[InformationResponse]:
    """Search information by content."""
    info_list = await controller.search_content(db, workspace_access, search_term)
    return [InformationResponse.model_validate(info) for info in info_list]


@router.get("/gm-only", response_model=List[InformationResponse])
async def get_gm_only_information(
    controller: InformationController = Depends(get_information_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> List[InformationResponse]:
    """Get information that is only visible to GM."""
    info_list = await controller.get_gm_only(db, workspace_access)
    return [InformationResponse.model_validate(info) for info in info_list]


@router.get("/stats", response_model=Dict[str, Any])
async def get_information_statistics(
    controller: InformationController = Depends(get_information_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> Dict[str, Any]:
    """Get comprehensive information statistics."""
    return await controller.get_information_stats(db, workspace_access)


@router.get("/{info_id}", response_model=InformationResponse)
async def get_information(
    info_id: UUID,
    controller: InformationController = Depends(get_information_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> InformationResponse:
    """Get a specific information piece by ID."""
    info = await controller.get_required(db, info_id, workspace_access)
    return InformationResponse.model_validate(info)


@router.put("/{info_id}", response_model=InformationResponse)
async def update_information(
    info_id: UUID,
    info_data: InformationUpdate,
    controller: InformationController = Depends(get_information_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> InformationResponse:
    """Update an existing information piece."""
    info = await controller.update(db, info_id, info_data, workspace_access)
    return InformationResponse.model_validate(info)


@router.delete("/{info_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_information(
    info_id: UUID,
    controller: InformationController = Depends(get_information_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> None:
    """Delete an information piece (soft delete)."""
    await controller.delete(db, info_id, workspace_access)


@router.put("/{info_id}/mark-discovered", response_model=InformationResponse)
async def mark_information_discovered(
    info_id: UUID,
    player_id: UUID = Query(..., description="ID of the player who discovered this"),
    controller: InformationController = Depends(get_information_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> InformationResponse:
    """Mark information as discovered by a player."""
    info = await controller.mark_discovered_by_player(db, info_id, player_id, workspace_access)
    return InformationResponse.model_validate(info)