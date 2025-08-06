"""
Search API router for unified search across all campaign entities.

This router provides endpoints for:
- Unified search across multiple entity types
- Entity type filtering and advanced search options
- Player visibility filtering for Information entities
- Search auto-complete and suggestions
- Search statistics and analytics
- Search filter summaries
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional, Union
from uuid import UUID

from app.database.connection import get_session
from app.core.dependencies import WorkspaceAccess, get_workspace_access
from app.api.controllers.search import SearchController
from app.api.schemas_dir.search import (
    SearchRequest, AdvancedSearchRequest, SearchResponse,
    SearchSuggestionRequest, SearchSuggestionResponse,
    SearchStatsRequest, SearchStatsResponse,
    SearchFilterSummary, SearchEntityType, SearchSortBy, SearchSortOrder
)


router = APIRouter(prefix="/search", tags=["search"])


@router.get(
    "/",
    response_model=SearchResponse,
    summary="Search across all entity types",
    description="""
    Perform unified search across campaign entities (Characters, Locations, Sessions, Journals, Items, Information).
    
    Features:
    - Full-text search across multiple entity types
    - Entity type filtering
    - Player visibility filtering for Information entities
    - Relevance-based result ranking
    - Pagination support
    - Search term highlighting in snippets
    
    The search looks through primary text fields for each entity type:
    - Characters: name, description, attributes (JSON)
    - Locations: name, description, attributes (JSON)
    - Sessions: title, description, agenda, notes, summary
    - Journals: title, content
    - Items: name, description, properties (JSON)
    - Information: title, content, discovery_method
    """
)
async def search_entities(
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session),
    query: str = Query(..., description="Search query string", min_length=1, max_length=500),
    entity_types: Optional[str] = Query(
        None,
        description="Comma-separated entity types to search (character,location,session,journal,item,information)"
    ),
    player_visible_only: bool = Query(
        False,
        description="Only return player-visible Information entities (for player portal)"
    ),
    limit: int = Query(20, ge=1, le=100, description="Maximum number of results"),
    offset: int = Query(0, ge=0, description="Number of results to skip"),
    sort_by: SearchSortBy = Query(SearchSortBy.RELEVANCE, description="Sort criteria"),
    sort_order: SearchSortOrder = Query(SearchSortOrder.DESC, description="Sort order")
) -> SearchResponse:
    """Search across all campaign entities with basic filtering."""
    
    # Parse entity types
    parsed_entity_types = None
    if entity_types:
        type_strings = [t.strip() for t in entity_types.split(",") if t.strip()]
        parsed_entity_types = []
        for type_str in type_strings:
            try:
                parsed_entity_types.append(SearchEntityType(type_str))
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid entity type: {type_str}. Valid types: {', '.join([t.value for t in SearchEntityType])}"
                )
    
    # Create search request
    search_request = SearchRequest(
        query=query,
        entity_types=parsed_entity_types,
        player_visible_only=player_visible_only,
        limit=limit,
        offset=offset,
        sort_by=sort_by,
        sort_order=sort_order
    )
    
    # Execute search
    controller = SearchController()
    try:
        return await controller.search_all_entities(db, workspace_access, search_request)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Search failed: {str(e)}"
        )


@router.post(
    "/advanced",
    response_model=SearchResponse,
    summary="Advanced search with filters",
    description="""
    Perform advanced search with additional filtering options.
    
    Advanced features:
    - Date range filtering for Sessions and Journal entries
    - Importance level filtering for Information entities
    - Information type and source filtering
    - Exact phrase matching
    - Case-sensitive search
    - JSON field inclusion control
    
    All basic search features are also available (entity type filtering, pagination, etc.).
    """
)
async def advanced_search(
    request: AdvancedSearchRequest,
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> SearchResponse:
    """Perform advanced search with comprehensive filtering options."""
    
    controller = SearchController()
    try:
        return await controller.search_all_entities(db, workspace_access, request)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Advanced search failed: {str(e)}"
        )


@router.get(
    "/suggestions",
    response_model=SearchSuggestionResponse,
    summary="Get search auto-complete suggestions",
    description="""
    Get auto-complete suggestions based on partial query input.
    
    This endpoint analyzes existing entity names and titles to suggest
    completions for partial search queries. Useful for search-as-you-type
    functionality in user interfaces.
    
    Suggestions are ranked by:
    1. Prefix matches (highest priority)
    2. Length (shorter suggestions first)
    3. Alphabetical order
    """
)
async def get_search_suggestions(
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session),
    partial_query: str = Query(..., description="Partial search query", min_length=1, max_length=100),
    max_suggestions: int = Query(10, ge=1, le=20, description="Maximum number of suggestions"),
    entity_types: Optional[str] = Query(
        None,
        description="Comma-separated entity types to get suggestions from"
    )
) -> SearchSuggestionResponse:
    """Get search auto-complete suggestions."""
    
    # Parse entity types
    parsed_entity_types = None
    if entity_types:
        type_strings = [t.strip() for t in entity_types.split(",") if t.strip()]
        parsed_entity_types = []
        for type_str in type_strings:
            try:
                parsed_entity_types.append(SearchEntityType(type_str))
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid entity type: {type_str}"
                )
    
    # Create suggestion request
    suggestion_request = SearchSuggestionRequest(
        partial_query=partial_query,
        max_suggestions=max_suggestions,
        entity_types=parsed_entity_types
    )
    
    controller = SearchController()
    try:
        return await controller.get_search_suggestions(db, workspace_access, suggestion_request)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Suggestion generation failed: {str(e)}"
        )


@router.get(
    "/stats",
    response_model=SearchStatsResponse,
    summary="Get search statistics",
    description="""
    Get search analytics and usage statistics for the workspace.
    
    Note: This endpoint returns mock data in the current implementation.
    In a production system, search queries would be logged to a separate
    table for proper analytics tracking.
    
    Statistics include:
    - Total number of searches performed
    - Most popular search queries
    - Search distribution across entity types
    - Recent search activity
    - Performance metrics
    """
)
async def get_search_stats(
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session),
    date_from: Optional[str] = Query(None, description="Statistics from date (YYYY-MM-DD)"),
    date_to: Optional[str] = Query(None, description="Statistics to date (YYYY-MM-DD)")
) -> SearchStatsResponse:
    """Get search statistics and analytics."""
    
    from datetime import date
    
    # Parse dates
    parsed_date_from = None
    parsed_date_to = None
    
    if date_from:
        try:
            parsed_date_from = date.fromisoformat(date_from)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid date_from format. Use YYYY-MM-DD"
            )
    
    if date_to:
        try:
            parsed_date_to = date.fromisoformat(date_to)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid date_to format. Use YYYY-MM-DD"
            )
    
    # Create stats request
    stats_request = SearchStatsRequest(
        date_from=parsed_date_from,
        date_to=parsed_date_to
    )
    
    controller = SearchController()
    try:
        return await controller.get_search_stats(db, workspace_access, stats_request)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Stats retrieval failed: {str(e)}"
        )


@router.get(
    "/filters",
    response_model=SearchFilterSummary,
    summary="Get available search filters",
    description="""
    Get summary of available search filters for the workspace.
    
    This endpoint provides information about:
    - Available entity types and their counts
    - Date ranges available for filtering
    - Information importance level ranges
    - Available Information types and sources
    
    Useful for building dynamic search filter UIs that adapt to
    the actual data in each workspace.
    """
)
async def get_search_filters(
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session)
) -> SearchFilterSummary:
    """Get summary of available search filters for the workspace."""
    
    controller = SearchController()
    try:
        return await controller.get_search_filter_summary(db, workspace_access)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Filter summary retrieval failed: {str(e)}"
        )


# Additional convenience endpoints for specific search patterns

@router.get(
    "/characters",
    response_model=SearchResponse,
    summary="Search characters only",
    description="Convenience endpoint to search only Character entities."
)
async def search_characters(
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session),
    query: str = Query(..., description="Search query string", min_length=1),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0)
) -> SearchResponse:
    """Search characters only."""
    
    search_request = SearchRequest(
        query=query,
        entity_types=[SearchEntityType.CHARACTER],
        limit=limit,
        offset=offset
    )
    
    controller = SearchController()
    return await controller.search_all_entities(db, workspace_access, search_request)


@router.get(
    "/locations",
    response_model=SearchResponse,
    summary="Search locations only",
    description="Convenience endpoint to search only Location entities."
)
async def search_locations(
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session),
    query: str = Query(..., description="Search query string", min_length=1),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0)
) -> SearchResponse:
    """Search locations only."""
    
    search_request = SearchRequest(
        query=query,
        entity_types=[SearchEntityType.LOCATION],
        limit=limit,
        offset=offset
    )
    
    controller = SearchController()
    return await controller.search_all_entities(db, workspace_access, search_request)


@router.get(
    "/information",
    response_model=SearchResponse,
    summary="Search information with player visibility",
    description="""
    Convenience endpoint to search Information entities with player visibility filtering.
    
    This endpoint is particularly useful for player portals where only
    player-visible information should be returned.
    """
)
async def search_information(
    workspace_access: WorkspaceAccess = Depends(get_workspace_access),
    db: AsyncSession = Depends(get_session),
    query: str = Query(..., description="Search query string", min_length=1),
    player_visible_only: bool = Query(True, description="Only return player-visible information"),
    importance_min: Optional[int] = Query(None, ge=1, le=5, description="Minimum importance level"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0)
) -> SearchResponse:
    """Search information with player visibility filtering."""
    
    # Build advanced request for importance filtering
    if importance_min is not None:
        search_request = AdvancedSearchRequest(
            query=query,
            entity_types=[SearchEntityType.INFORMATION],
            player_visible_only=player_visible_only,
            min_importance=importance_min,
            limit=limit,
            offset=offset
        )
    else:
        search_request = SearchRequest(
            query=query,
            entity_types=[SearchEntityType.INFORMATION],
            player_visible_only=player_visible_only,
            limit=limit,
            offset=offset
        )
    
    controller = SearchController()
    return await controller.search_all_entities(db, workspace_access, search_request)