from typing import List, Optional, Dict, Any
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_session
from app.core.dependencies import get_workspace_access, WorkspaceAccess
from app.api.controllers.campaign import ItemController
from app.api.schemas_dir.campaign import (
    ItemCreate, ItemUpdate, ItemResponse, ItemListResponse, ItemFilter
)
from app.models.campaign import ItemType, ItemRarity

router = APIRouter(prefix="/items", tags=["items"])


def get_item_controller(
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> ItemController:
    """Get an item controller instance."""
    return ItemController(db, workspace_access.workspace_id)


@router.post("/", response_model=ItemResponse, status_code=status.HTTP_201_CREATED)
async def create_item(
    item_data: ItemCreate,
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> ItemResponse:
    """Create a new item."""
    controller = ItemController(db, workspace_access.workspace_id)
    item = await controller.create(db, item_data, workspace_access)
    return ItemResponse.model_validate(item)


@router.get("/", response_model=ItemListResponse)
async def list_items(
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(20, ge=1, le=100, description="Page size"),
    search: Optional[str] = Query(None, description="Search term"),
    item_type: Optional[ItemType] = Query(None, description="Filter by item type"),
    rarity: Optional[ItemRarity] = Query(None, description="Filter by rarity"),
    min_value: Optional[int] = Query(None, ge=0, description="Minimum value in gold pieces"),
    max_value: Optional[int] = Query(None, ge=0, description="Maximum value in gold pieces"),
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> ItemListResponse:
    """List items with pagination and filtering."""
    controller = ItemController(db, workspace_access.workspace_id)
    
    filters = {}
    if item_type:
        filters["item_type"] = item_type
    if rarity:
        filters["rarity"] = rarity
    if min_value is not None:
        filters["min_value"] = min_value
    if max_value is not None:
        filters["max_value"] = max_value
    
    result = await controller.list_with_pagination(
        db=db,
        workspace_access=workspace_access,
        page=page,
        size=size,
        search=search,
        filters=filters
    )
    
    return ItemListResponse(
        items=[ItemResponse.model_validate(item) for item in result["items"]],
        total=result["total"],
        page=result["page"],
        size=result["size"]
    )


@router.get("/types", response_model=List[str])
async def get_item_types() -> List[str]:
    """Get all available item types."""
    return [item_type.value for item_type in ItemType]


@router.get("/rarities", response_model=List[str])
async def get_item_rarities() -> List[str]:
    """Get all available item rarities."""
    return [rarity.value for rarity in ItemRarity]


@router.get("/stats", response_model=Dict[str, Any])
async def get_item_stats(
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> Dict[str, Any]:
    """Get comprehensive item statistics for the workspace."""
    controller = ItemController(db, workspace_access.workspace_id)
    return await controller.get_item_stats(db, workspace_access)


@router.get("/total-value", response_model=int)
async def get_total_value(
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> int:
    """Get total value of all items in workspace."""
    controller = ItemController(db, workspace_access.workspace_id)
    return await controller.calculate_total_value(db, workspace_access)


@router.get("/most-valuable", response_model=List[ItemResponse])
async def get_most_valuable_items(
    limit: int = Query(10, ge=1, le=50, description="Number of items to return"),
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> List[ItemResponse]:
    """Get the most valuable items in the workspace."""
    controller = ItemController(db, workspace_access.workspace_id)
    items = await controller.get_most_valuable(db, workspace_access, limit=limit)
    return [ItemResponse.model_validate(item) for item in items]


@router.get("/search", response_model=List[ItemResponse])
async def search_items(
    q: str = Query(..., min_length=1, description="Search term"),
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> List[ItemResponse]:
    """Search items by name and description."""
    controller = ItemController(db, workspace_access.workspace_id)
    items = await controller.search(db, workspace_access, q)
    return [ItemResponse.model_validate(item) for item in items]


@router.get("/search/properties", response_model=List[ItemResponse])
async def search_items_by_properties(
    properties: str = Query(..., description="JSON string of property filters"),
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> List[ItemResponse]:
    """Search items by properties using JSON operations."""
    import json
    
    try:
        property_filters = json.loads(properties)
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON in properties parameter"
        )
    
    controller = ItemController(db, workspace_access.workspace_id)
    items = await controller.search_by_properties(db, workspace_access, property_filters)
    return [ItemResponse.model_validate(item) for item in items]


@router.get("/types/{item_type}", response_model=List[ItemResponse])
async def get_items_by_type(
    item_type: ItemType,
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> List[ItemResponse]:
    """Get items filtered by type."""
    controller = ItemController(db, workspace_access.workspace_id)
    items = await controller.get_by_type(db, item_type.value, workspace_access)
    return [ItemResponse.model_validate(item) for item in items]


@router.get("/rarities/{rarity}", response_model=List[ItemResponse])
async def get_items_by_rarity(
    rarity: ItemRarity,
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> List[ItemResponse]:
    """Get items filtered by rarity."""
    controller = ItemController(db, workspace_access.workspace_id)
    items = await controller.get_by_rarity(db, rarity, workspace_access)
    return [ItemResponse.model_validate(item) for item in items]


@router.get("/value-range", response_model=List[ItemResponse])
async def get_items_by_value_range(
    min_value: Optional[int] = Query(None, ge=0, description="Minimum value in gold pieces"),
    max_value: Optional[int] = Query(None, ge=0, description="Maximum value in gold pieces"),
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> List[ItemResponse]:
    """Get items within a value range."""
    if min_value is None and max_value is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one of min_value or max_value must be specified"
        )
    
    controller = ItemController(db, workspace_access.workspace_id)
    items = await controller.get_by_value_range(db, min_value, max_value, workspace_access)
    return [ItemResponse.model_validate(item) for item in items]


@router.get("/weight-range", response_model=List[ItemResponse])
async def get_items_by_weight_range(
    min_weight: Optional[float] = Query(None, ge=0, description="Minimum weight in pounds"),
    max_weight: Optional[float] = Query(None, ge=0, description="Maximum weight in pounds"),
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> List[ItemResponse]:
    """Get items within a weight range."""
    if min_weight is None and max_weight is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one of min_weight or max_weight must be specified"
        )
    
    controller = ItemController(db, workspace_access.workspace_id)
    items = await controller.get_by_weight_range(db, min_weight, max_weight, workspace_access)
    return [ItemResponse.model_validate(item) for item in items]


@router.get("/{item_id}", response_model=ItemResponse)
async def get_item(
    item_id: UUID,
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> ItemResponse:
    """Get a specific item by ID."""
    controller = ItemController(db, workspace_access.workspace_id)
    item = await controller.get_required(db, item_id, workspace_access)
    return ItemResponse.model_validate(item)


@router.put("/{item_id}", response_model=ItemResponse)
async def update_item(
    item_id: UUID,
    item_data: ItemUpdate,
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> ItemResponse:
    """Update an existing item."""
    controller = ItemController(db, workspace_access.workspace_id)
    item = await controller.update(db, item_id, item_data, workspace_access)
    return ItemResponse.model_validate(item)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item(
    item_id: UUID,
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> None:
    """Delete an item (soft delete)."""
    controller = ItemController(db, workspace_access.workspace_id)
    await controller.delete(db, item_id, workspace_access)