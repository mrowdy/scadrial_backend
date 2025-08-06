from typing import List, Optional, Dict, Any
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, get_workspace_access, WorkspaceAccess
from app.api.controllers.campaign import CharacterController
from app.api.schemas_dir.campaign import (
    CharacterCreate,
    CharacterUpdate,
    CharacterResponse,
    CharacterFilter,
    EntityListResponse
)
from app.models.campaign import CharacterType

router = APIRouter(prefix="/workspaces/{workspace_id}/characters", tags=["characters"])


@router.post("/", response_model=CharacterResponse, status_code=status.HTTP_201_CREATED)
async def create_character(
    character_data: CharacterCreate,
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Create a new character in the workspace.
    
    Creates a new character entity with the specified attributes.
    Character names must be unique within the same character type in a workspace.
    
    - **name**: Character name (required, max 255 characters)
    - **description**: Optional character description
    - **character_type**: Type of character (npc, pc, monster)
    - **attributes**: Flexible JSON attributes for stats, abilities, etc.
    """
    if not workspace_access.can_write():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Insufficient permissions to create characters"
        )
    
    controller = CharacterController()
    character = await controller.create(db, character_data, workspace_access)
    return character


@router.get("/", response_model=EntityListResponse)
async def list_characters(
    character_type: Optional[CharacterType] = Query(None, description="Filter by character type"),
    search: Optional[str] = Query(None, description="Search in character name and description"),
    limit: int = Query(20, ge=1, le=100, description="Number of items to return"),
    offset: int = Query(0, ge=0, description="Number of items to skip"),
    order_by: Optional[str] = Query("created_at", pattern="^(name|created_at|updated_at)$", description="Field to order by"),
    order_dir: Optional[str] = Query("desc", pattern="^(asc|desc)$", description="Order direction"),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """List characters in the workspace with filtering and pagination.
    
    Supports filtering by character type and text search across name and description.
    Results are paginated and can be ordered by various fields.
    
    - **character_type**: Filter by specific character type (npc, pc, monster)
    - **search**: Search text in character names and descriptions
    - **limit**: Maximum number of results to return (1-100)
    - **offset**: Number of results to skip for pagination
    - **order_by**: Field to sort by (name, created_at, updated_at)
    - **order_dir**: Sort direction (asc, desc)
    """
    controller = CharacterController()
    
    filters = CharacterFilter(
        character_type=character_type,
        search=search,
        limit=limit,
        offset=offset,
        order_by=order_by,
        order_dir=order_dir
    )
    
    result = await controller.list(db, workspace_access, filters)
    
    return EntityListResponse(
        items=[CharacterResponse.model_validate(char) for char in result["items"]],
        total=result["total"],
        limit=result["limit"],
        offset=result["offset"],
        has_more=result["has_more"]
    )


@router.get("/{character_id}", response_model=CharacterResponse)
async def get_character(
    character_id: UUID = Path(..., description="Unique identifier of the character"),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Get a specific character by ID.
    
    Retrieves detailed information about a character including all attributes.
    The character must exist in the current workspace.
    
    - **character_id**: UUID of the character to retrieve
    """
    controller = CharacterController()
    character = await controller.get_required(db, character_id, workspace_access)
    return CharacterResponse.model_validate(character)


@router.patch("/{character_id}", response_model=CharacterResponse)
async def update_character(
    character_id: UUID = Path(..., description="Unique identifier of the character"),
    character_data: CharacterUpdate = ...,
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Update a character's information.
    
    Partially updates a character's properties. Only provided fields will be updated.
    Character name uniqueness will be validated if the name is being changed.
    
    - **character_id**: UUID of the character to update
    - **name**: New character name (optional)
    - **description**: New character description (optional)
    - **character_type**: New character type (optional)
    - **attributes**: New or updated attributes (optional, merged with existing)
    """
    if not workspace_access.can_write():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Insufficient permissions to update characters"
        )
    
    controller = CharacterController()
    character = await controller.update(db, character_id, character_data, workspace_access)
    return CharacterResponse.model_validate(character)


@router.delete("/{character_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_character(
    character_id: UUID = Path(..., description="Unique identifier of the character"),
    hard_delete: bool = Query(False, description="Permanently delete instead of soft delete"),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Delete a character (soft delete by default).
    
    By default, characters are soft-deleted (marked as deleted but preserved in database).
    Use hard_delete=true to permanently remove the character.
    
    - **character_id**: UUID of the character to delete
    - **hard_delete**: If true, permanently delete; if false, soft delete (default)
    """
    if not workspace_access.can_write():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Insufficient permissions to delete characters"
        )
    
    controller = CharacterController()
    await controller.delete(db, character_id, workspace_access, soft_delete=not hard_delete)
    # 204 No Content response has no body


@router.get("/types", response_model=List[str])
async def get_character_types():
    """Get available character types.
    
    Returns a list of all valid character types that can be used when creating characters.
    
    Returns:
        List of character type values: ["npc", "pc", "monster"]
    """
    return [char_type.value for char_type in CharacterType]


@router.get("/by-type/{character_type}", response_model=List[CharacterResponse])
async def get_characters_by_type(
    character_type: str = Path(..., description="Character type to filter by", pattern="^(npc|pc|monster)$"),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Get all characters of a specific type.
    
    Retrieves all characters of the specified type in the workspace.
    Results are ordered alphabetically by character name.
    
    - **character_type**: Type of characters to retrieve (npc, pc, or monster)
    """
    controller = CharacterController()
    characters = await controller.get_by_type(
        character_type, db, workspace_access.workspace_id
    )
    return [CharacterResponse.model_validate(char) for char in characters]


@router.get("/stats", response_model=Dict[str, Any])
async def get_character_statistics(
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Get character statistics for the workspace.
    
    Returns statistical information about characters in the workspace including:
    - Total character count
    - Count by character type (npc, pc, monster)
    - Most recently created character
    
    Useful for dashboard displays and workspace overviews.
    """
    controller = CharacterController()
    stats = await controller.get_character_stats(db, workspace_access)
    return stats


@router.post("/search/attributes", response_model=List[CharacterResponse])
async def search_characters_by_attributes(
    attribute_filters: Dict[str, Any],
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Search characters by their attributes.
    
    Allows filtering characters based on their JSON attributes.
    Useful for finding characters with specific stats, classes, or other properties.
    
    - **attribute_filters**: Dictionary of attribute keys and values to match
    
    Example request body:
    ```json
    {
        "class": "wizard",
        "level": "5"
    }
    ```
    """
    controller = CharacterController()
    characters = await controller.search_by_attributes(db, workspace_access, attribute_filters)
    return [CharacterResponse.model_validate(char) for char in characters]


@router.post("/{character_id}/restore", response_model=CharacterResponse)
async def restore_character(
    character_id: UUID = Path(..., description="Unique identifier of the soft-deleted character"),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Restore a soft-deleted character.
    
    Restores a character that was previously soft-deleted, making it accessible again.
    Only works on soft-deleted characters, not hard-deleted ones.
    
    - **character_id**: UUID of the soft-deleted character to restore
    """
    if not workspace_access.can_write():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to restore characters"
        )
    
    controller = CharacterController()
    character = await controller.restore(db, character_id, workspace_access)
    return CharacterResponse.model_validate(character)