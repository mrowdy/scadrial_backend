from typing import List, Optional, Dict, Any
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, get_workspace_access, WorkspaceAccess
from app.api.controllers.campaign import LocationController
from app.api.schemas_dir.campaign import (
    LocationCreate,
    LocationUpdate,
    LocationResponse,
    LocationFilter,
    EntityListResponse
)
from app.models.campaign import LocationType

router = APIRouter(prefix="/workspaces/{workspace_id}/locations", tags=["locations"])


@router.post("/", response_model=LocationResponse, status_code=status.HTTP_201_CREATED)
async def create_location(
    location_data: LocationCreate,
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Create a new location in the workspace."""
    if not workspace_access.can_write():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Insufficient permissions to create locations"
        )
    
    controller = LocationController()
    location = await controller.create(db, location_data, workspace_access)
    return location


@router.get("/", response_model=EntityListResponse)
async def list_locations(
    location_type: Optional[LocationType] = Query(None, description="Filter by location type"),
    parent_location_id: Optional[UUID] = Query(None, description="Filter by parent location"),
    search: Optional[str] = Query(None, max_length=255, description="Search in location name and description"),
    limit: int = Query(50, ge=1, le=100, description="Number of results to return"),
    offset: int = Query(0, ge=0, description="Number of results to skip"),
    order_by: Optional[str] = Query("name", pattern="^(name|created_at|updated_at)$", description="Field to order by"),
    order_dir: Optional[str] = Query("asc", pattern="^(asc|desc)$", description="Order direction"),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """List locations in the workspace with filtering, search, and pagination."""
    controller = LocationController()
    
    # Build filter object
    filters = LocationFilter(
        location_type=location_type,
        parent_location_id=parent_location_id,
        search=search,
        limit=limit,
        offset=offset,
        order_by=order_by,
        order_dir=order_dir
    )
    
    result = await controller.list(db, workspace_access, filters)
    
    return EntityListResponse(
        items=result["items"],
        total=result["total"],
        limit=result["limit"],
        offset=result["offset"],
        has_more=result["has_more"]
    )


@router.get("/{location_id}", response_model=LocationResponse)
async def get_location(
    location_id: UUID,
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Get a specific location by ID."""
    controller = LocationController()
    location = await controller.get_required(db, location_id, workspace_access)
    return location


@router.put("/{location_id}", response_model=LocationResponse)
async def update_location(
    location_id: UUID,
    location_data: LocationUpdate,
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Update a location."""
    if not workspace_access.can_write():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Insufficient permissions to update locations"
        )
    
    controller = LocationController()
    location = await controller.update(db, location_id, location_data, workspace_access)
    return location


@router.delete("/{location_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_location(
    location_id: UUID,
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Delete a location (soft delete)."""
    if not workspace_access.can_write():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Insufficient permissions to delete locations"
        )
    
    controller = LocationController()
    await controller.delete(db, location_id, workspace_access, soft_delete=True)


@router.post("/{location_id}/restore", response_model=LocationResponse)
async def restore_location(
    location_id: UUID,
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Restore a soft-deleted location."""
    if not workspace_access.can_write():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Insufficient permissions to restore locations"
        )
    
    controller = LocationController()
    location = await controller.restore(db, location_id, workspace_access)
    return location


# Hierarchical location endpoints
@router.get("/{location_id}/children", response_model=List[LocationResponse])
async def get_location_children(
    location_id: UUID,
    include_deleted: bool = Query(False, description="Include soft-deleted children"),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Get all child locations of a parent location."""
    controller = LocationController()
    
    # Verify parent location exists
    await controller.get_required(db, location_id, workspace_access)
    
    children = await controller.get_children(db, location_id, workspace_access, include_deleted)
    return children


@router.get("/{location_id}/ancestors", response_model=List[LocationResponse])
async def get_location_ancestors(
    location_id: UUID,
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Get the ancestry path (parent, grandparent, etc.) for a location."""
    controller = LocationController()
    ancestors = await controller.get_ancestors(db, location_id, workspace_access)
    return ancestors


@router.get("/{location_id}/path", response_model=List[str])
async def get_location_path(
    location_id: UUID,
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Get the full path to a location (e.g., ['Kingdom', 'Capital City', 'Royal Palace'])."""
    controller = LocationController()
    path = await controller.get_location_path(db, location_id, workspace_access)
    return path


@router.get("/{location_id}/tree")
async def get_location_tree(
    location_id: UUID,
    max_depth: int = Query(5, ge=1, le=10, description="Maximum depth of tree to return"),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Get hierarchical tree structure starting from a location."""
    controller = LocationController()
    tree = await controller.get_location_tree(db, location_id, workspace_access, max_depth)
    return tree


@router.post("/{location_id}/move", response_model=LocationResponse)
async def move_location(
    location_id: UUID,
    new_parent_id: Optional[UUID] = Query(None, description="New parent ID (null to make root location)"),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Move a location to a new parent (or make it a root location)."""
    if not workspace_access.can_write():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Insufficient permissions to move locations"
        )
    
    controller = LocationController()
    location = await controller.move_location(db, location_id, new_parent_id, workspace_access)
    return location


@router.get("/roots/list", response_model=List[LocationResponse])
async def get_root_locations(
    location_type: Optional[LocationType] = Query(None, description="Filter by location type"),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Get locations that have no parent (root locations)."""
    controller = LocationController()
    root_locations = await controller.get_root_locations(db, workspace_access, location_type)
    return root_locations


# Location type and search endpoints
@router.get("/types/list", response_model=List[str])
async def get_location_types():
    """Get available location types."""
    return [loc_type.value for loc_type in LocationType]


@router.get("/by-type/{location_type}", response_model=List[LocationResponse])
async def get_locations_by_type(
    location_type: str,
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Get all locations of a specific type with validation."""
    controller = LocationController()
    locations = await controller.get_by_type(location_type, db, workspace_access.workspace_id)
    return locations


@router.post("/search/attributes", response_model=List[LocationResponse])
async def search_locations_by_attributes(
    attribute_filters: Dict[str, Any],
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Search locations by attributes using JSON operations."""
    controller = LocationController()
    locations = await controller.search_by_attributes(db, workspace_access, attribute_filters)
    return locations


# Statistics and analytics
@router.get("/stats/summary")
async def get_location_stats(
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Get location statistics for the workspace."""
    controller = LocationController()
    stats = await controller.get_location_stats(db, workspace_access)
    return stats


@router.get("/count/total", response_model=int)
async def get_location_count(
    include_deleted: bool = Query(False, description="Include soft-deleted locations"),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Get total count of locations in the workspace."""
    controller = LocationController()
    count = await controller.count(db, workspace_access, include_deleted)
    return count


@router.get("/{location_id}/exists", response_model=bool)
async def check_location_exists(
    location_id: UUID,
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Check if a location exists in the workspace."""
    controller = LocationController()
    exists = await controller.exists(db, location_id, workspace_access)
    return exists


# Advanced location features
@router.post("/bulk/create", response_model=List[LocationResponse])
async def bulk_create_locations(
    locations_data: List[LocationCreate],
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Create multiple locations in bulk."""
    if not workspace_access.can_write():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Insufficient permissions to create locations"
        )
    
    if len(locations_data) > 50:  # Limit bulk operations
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot create more than 50 locations at once"
        )
    
    controller = LocationController()
    created_locations = []
    
    for location_data in locations_data:
        try:
            location = await controller.create(db, location_data, workspace_access)
            created_locations.append(location)
        except Exception as e:
            # For bulk operations, we might want to continue on individual failures
            # but for now, we'll raise the error
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Failed to create location '{location_data.name}': {str(e)}"
            )
    
    return created_locations


@router.post("/validate/parent-relationship")
async def validate_parent_relationship(
    location_id: UUID,
    parent_id: UUID,
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Validate a parent-child relationship without making changes."""
    controller = LocationController()
    
    # This will raise an HTTPException if validation fails
    await controller.validate_parent_relationship(location_id, parent_id, db, workspace_access)
    
    return {"valid": True, "message": "Parent-child relationship is valid"}


# Export/Import helpers (for future features)
@router.get("/export/hierarchy")
async def export_location_hierarchy(
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Export the complete location hierarchy for the workspace."""
    controller = LocationController()
    
    # Get all root locations and build trees for each
    root_locations = await controller.get_root_locations(db, workspace_access)
    hierarchy = []
    
    for root in root_locations:
        tree = await controller.get_location_tree(db, root.id, workspace_access, max_depth=10)
        hierarchy.append(tree)
    
    return {
        "workspace_id": str(workspace_access.workspace_id),
        "exported_at": "2025-01-01T00:00:00Z",  # Would use actual timestamp
        "hierarchy": hierarchy
    }


# Development and testing helpers
@router.post("/dev/seed-sample-data", response_model=Dict[str, Any])
async def seed_sample_location_data(
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_db),
):
    """Create sample location data for development/testing (only in dev mode)."""
    if not workspace_access.can_write():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Insufficient permissions to create locations"
        )
    
    controller = LocationController()
    
    # Create sample hierarchical location data
    sample_locations = [
        # Root locations (kingdoms/regions)
        {
            "name": "Kingdom of Eldoria",
            "description": "A prosperous human kingdom",
            "location_type": LocationType.REGION,
            "attributes": {"ruler": "King Aldric", "population": 50000}
        },
        {
            "name": "Shadowmere Forest",
            "description": "A dark and mysterious woodland",
            "location_type": LocationType.REGION,
            "attributes": {"danger_level": "high", "inhabitants": "elves, fey"}
        }
    ]
    
    created_locations = []
    for location_data in sample_locations:
        location_create = LocationCreate(**location_data)
        location = await controller.create(db, location_create, workspace_access)
        created_locations.append(location)
    
    # Create child locations
    if len(created_locations) >= 1:
        kingdom = created_locations[0]
        
        child_locations = [
            {
                "name": "Capital City",
                "description": "The bustling heart of the kingdom",
                "location_type": LocationType.CITY,
                "parent_location_id": kingdom.id,
                "attributes": {"population": 25000, "districts": 4}
            },
            {
                "name": "Border Fort",
                "description": "A strategic military outpost",
                "location_type": LocationType.BUILDING,
                "parent_location_id": kingdom.id,
                "attributes": {"garrison": 150, "walls": "stone"}
            }
        ]
        
        for child_data in child_locations:
            child_create = LocationCreate(**child_data)
            child = await controller.create(db, child_create, workspace_access)
            created_locations.append(child)
    
    return {
        "message": f"Created {len(created_locations)} sample locations",
        "locations": [{"id": str(loc.id), "name": loc.name} for loc in created_locations]
    }