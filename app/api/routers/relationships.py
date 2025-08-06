from typing import List, Optional, Dict, Any
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query, Path
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_session
from app.core.dependencies import get_workspace_access, WorkspaceAccess
from app.api.controllers.campaign import RelationshipController
from app.api.schemas_dir.campaign import (
    EntityRelationshipCreate, EntityRelationshipResponse
)
from app.models.campaign import EntityType, CommonRelationshipTypes

router = APIRouter(prefix="/relationships", tags=["relationships"])


async def get_relationship_controller(
    db: AsyncSession = Depends(get_session),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access)
) -> RelationshipController:
    """Get a relationship controller instance."""
    # Access the workspace ID in an async context to avoid greenlet issues
    workspace_id = workspace_access.workspace_id
    return RelationshipController(db, workspace_id)


@router.post("/", response_model=EntityRelationshipResponse, status_code=status.HTTP_201_CREATED)
async def create_relationship(
    relationship_data: EntityRelationshipCreate,
    controller: RelationshipController = Depends(get_relationship_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> EntityRelationshipResponse:
    """Create a new relationship between entities."""
    relationship = await controller.create_relationship(
        db, relationship_data, workspace_access
    )
    return EntityRelationshipResponse.model_validate(relationship)


@router.get("/entity/{entity_type}/{entity_id}", response_model=List[EntityRelationshipResponse])
async def get_entity_relationships(
    entity_type: EntityType = Path(..., description="Type of the entity"),
    entity_id: UUID = Path(..., description="ID of the entity"),
    controller: RelationshipController = Depends(get_relationship_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> List[EntityRelationshipResponse]:
    """Get all relationships for a specific entity."""
    relationships = await controller.get_entity_relationships(
        db, entity_type.value, entity_id, workspace_access
    )
    return [EntityRelationshipResponse.model_validate(rel) for rel in relationships]


@router.get("/types", response_model=List[str])
async def get_available_entity_types() -> List[str]:
    """Get all available entity types for relationships."""
    return [entity_type.value for entity_type in EntityType]


@router.get("/relationship-types", response_model=List[str])
async def get_relationship_types(
    controller: RelationshipController = Depends(get_relationship_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> List[str]:
    """Get all unique relationship types used in the workspace."""
    return await controller.get_relationship_types(db, workspace_access)


@router.get("/by-type/{relationship_type}", response_model=List[EntityRelationshipResponse])
async def get_relationships_by_type(
    relationship_type: str = Path(..., description="Type of relationship to filter by"),
    controller: RelationshipController = Depends(get_relationship_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> List[EntityRelationshipResponse]:
    """Get all relationships of a specific type."""
    relationships = await controller.get_relationships_by_type(
        db, relationship_type, workspace_access
    )
    return [EntityRelationshipResponse.model_validate(rel) for rel in relationships]


@router.get("/stats", response_model=Dict[str, Any])
async def get_relationship_stats(
    controller: RelationshipController = Depends(get_relationship_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> Dict[str, Any]:
    """Get relationship statistics for the workspace."""
    return await controller.get_relationship_stats(db, workspace_access)


@router.get("/network/{entity_type}/{entity_id}", response_model=Dict[str, Any])
async def get_entity_network(
    entity_type: EntityType = Path(..., description="Type of the center entity"),
    entity_id: UUID = Path(..., description="ID of the center entity"),
    depth: int = Query(2, ge=1, le=4, description="Network depth to explore"),
    controller: RelationshipController = Depends(get_relationship_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> Dict[str, Any]:
    """Get the relationship network around an entity."""
    return await controller.get_entity_network(
        db, entity_type.value, entity_id, workspace_access, depth
    )


@router.get("/path/{from_type}/{from_id}/{to_type}/{to_id}", response_model=List[EntityRelationshipResponse])
async def find_shortest_path(
    from_type: EntityType = Path(..., description="Type of the source entity"),
    from_id: UUID = Path(..., description="ID of the source entity"),
    to_type: EntityType = Path(..., description="Type of the target entity"),
    to_id: UUID = Path(..., description="ID of the target entity"),
    max_depth: int = Query(6, ge=1, le=10, description="Maximum search depth"),
    controller: RelationshipController = Depends(get_relationship_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> List[EntityRelationshipResponse]:
    """Find the shortest relationship path between two entities."""
    path = await controller.find_shortest_path(
        db, from_type.value, from_id, to_type.value, to_id, 
        workspace_access, max_depth
    )
    return [EntityRelationshipResponse.model_validate(rel) for rel in path]


@router.post("/duplicate", response_model=List[EntityRelationshipResponse])
async def duplicate_entity_relationships(
    source_entity_type: EntityType = Query(..., description="Type of the source entity"),
    source_entity_id: UUID = Query(..., description="ID of the source entity"),
    target_entity_type: EntityType = Query(..., description="Type of the target entity"),
    target_entity_id: UUID = Query(..., description="ID of the target entity"),
    relationship_types: Optional[List[str]] = Query(None, description="Specific relationship types to duplicate"),
    controller: RelationshipController = Depends(get_relationship_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> List[EntityRelationshipResponse]:
    """Duplicate relationships from one entity to another."""
    relationships = await controller.duplicate_entity_relationships(
        db, source_entity_type.value, source_entity_id,
        target_entity_type.value, target_entity_id,
        workspace_access, relationship_types
    )
    return [EntityRelationshipResponse.model_validate(rel) for rel in relationships]


@router.get("/{relationship_id}", response_model=EntityRelationshipResponse)
async def get_relationship(
    relationship_id: UUID = Path(..., description="ID of the relationship"),
    controller: RelationshipController = Depends(get_relationship_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> EntityRelationshipResponse:
    """Get a specific relationship by ID."""
    from sqlmodel import select
    from app.models.campaign import EntityRelationship
    
    # Access workspace ID in async context
    workspace_id = workspace_access.workspace_id
    query = select(EntityRelationship).where(
        EntityRelationship.id == relationship_id,
        EntityRelationship.workspace_id == workspace_id
    )
    result = await db.execute(query)
    relationship = result.scalar_one_or_none()
    
    if not relationship:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Relationship not found"
        )
    
    return EntityRelationshipResponse.model_validate(relationship)


@router.delete("/{relationship_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_relationship(
    relationship_id: UUID = Path(..., description="ID of the relationship to delete"),
    controller: RelationshipController = Depends(get_relationship_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> None:
    """Delete a relationship."""
    success = await controller.delete_relationship(
        db, relationship_id, workspace_access
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Relationship not found"
        )


@router.get("/", response_model=Dict[str, Any])
async def list_all_relationships(
    limit: int = Query(100, ge=1, le=500, description="Maximum number of relationships to return"),
    offset: int = Query(0, ge=0, description="Number of relationships to skip"),
    controller: RelationshipController = Depends(get_relationship_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> Dict[str, Any]:
    """List all relationships in the workspace with pagination."""
    return await controller.list_all_relationships(
        db, workspace_access, limit, offset
    )


@router.get("/search", response_model=List[EntityRelationshipResponse])
async def search_relationships(
    q: str = Query(..., min_length=1, description="Search term for relationship types"),
    controller: RelationshipController = Depends(get_relationship_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> List[EntityRelationshipResponse]:
    """Search relationships by relationship type."""
    relationships = await controller.search_relationships(
        db, workspace_access, q
    )
    return [EntityRelationshipResponse.model_validate(rel) for rel in relationships]


@router.get("/common-types", response_model=List[Dict[str, Any]])
async def get_common_relationship_types(
    limit: int = Query(10, ge=1, le=50, description="Maximum number of types to return"),
    controller: RelationshipController = Depends(get_relationship_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> List[Dict[str, Any]]:
    """Get the most commonly used relationship types with their counts."""
    return await controller.get_common_relationship_types(
        db, workspace_access, limit
    )


@router.get("/entity/{entity_type}/{entity_id}/summary", response_model=Dict[str, Any])
async def get_entity_relationship_summary(
    entity_type: EntityType = Path(..., description="Type of the entity"),
    entity_id: UUID = Path(..., description="ID of the entity"),
    controller: RelationshipController = Depends(get_relationship_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> Dict[str, Any]:
    """Get a summary of relationships for a specific entity."""
    return await controller.get_entity_relationship_summary(
        db, entity_type.value, entity_id, workspace_access
    )


@router.delete("/bulk", response_model=Dict[str, int])
async def bulk_delete_relationships(
    relationship_ids: List[UUID] = Query(..., description="List of relationship IDs to delete"),
    controller: RelationshipController = Depends(get_relationship_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> Dict[str, int]:
    """Delete multiple relationships by their IDs."""
    deleted_count = await controller.bulk_delete_relationships(
        db, relationship_ids, workspace_access
    )
    return {"deleted_count": deleted_count}


@router.get("/bidirectional", response_model=List[Dict[str, Any]])
async def get_bidirectional_relationships(
    controller: RelationshipController = Depends(get_relationship_controller),
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> List[Dict[str, Any]]:
    """Find relationships that have bidirectional connections between entities."""
    return await controller.get_bidirectional_relationships(
        db, workspace_access
    )


@router.get("/common-relationship-types", response_model=Dict[str, List[str]])
async def get_common_relationship_types() -> Dict[str, List[str]]:
    """Get predefined common relationship types organized by category."""
    return {
        "all": CommonRelationshipTypes.get_all_types(),
        "character": CommonRelationshipTypes.get_character_types(),
        "location": CommonRelationshipTypes.get_location_types(),
        "bidirectional": CommonRelationshipTypes.get_bidirectional_types(),
        "hierarchical": CommonRelationshipTypes.get_hierarchical_types()
    }


@router.get("/suggested-types/{entity_type}", response_model=List[str])
async def get_suggested_relationship_types_for_entity(
    entity_type: EntityType = Path(..., description="Entity type to get suggestions for")
) -> List[str]:
    """Get suggested relationship types for a specific entity type."""
    if entity_type == EntityType.CHARACTER:
        return CommonRelationshipTypes.get_character_types()
    elif entity_type == EntityType.LOCATION:
        return CommonRelationshipTypes.get_location_types()
    else:
        # For other entity types, return a general set
        return [
            CommonRelationshipTypes.RELATED_TO,
            CommonRelationshipTypes.ASSOCIATED_WITH,
            CommonRelationshipTypes.MENTIONED_IN,
            CommonRelationshipTypes.APPEARS_IN,
            CommonRelationshipTypes.FEATURES,
            CommonRelationshipTypes.CONTAINS,
            CommonRelationshipTypes.PART_OF,
            CommonRelationshipTypes.INFLUENCED_BY,
            CommonRelationshipTypes.DEPENDS_ON
        ]