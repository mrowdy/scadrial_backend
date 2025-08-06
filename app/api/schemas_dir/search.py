"""
Search-specific schemas and response models for unified search system.

This module defines Pydantic schemas for:
- Search request parameters and filtering
- Search result responses with relevance scoring
- Auto-complete/suggestion responses
- Search statistics and analytics
- Advanced search filters and options
"""

from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Dict, Any, Union
from datetime import datetime, date
from uuid import UUID
from enum import Enum

from app.models.campaign import EntityType, InformationType, SourceType


class SearchEntityType(str, Enum):
    """Entity types available for search filtering."""
    CHARACTER = "character"
    LOCATION = "location"
    SESSION = "session"
    JOURNAL = "journal"
    ITEM = "item"
    INFORMATION = "information"


class SearchSortBy(str, Enum):
    """Sort options for search results."""
    RELEVANCE = "relevance"
    DATE_CREATED = "date_created"
    DATE_UPDATED = "date_updated"
    ALPHABETICAL = "alphabetical"
    IMPORTANCE = "importance"


class SearchSortOrder(str, Enum):
    """Sort order for search results."""
    ASC = "asc"
    DESC = "desc"


class SearchRequest(BaseModel):
    """Base search request parameters."""
    query: str = Field(..., min_length=1, max_length=500, description="Search query string")
    entity_types: Optional[List[SearchEntityType]] = Field(
        None, 
        description="Filter results to specific entity types"
    )
    player_visible_only: bool = Field(
        False, 
        description="Only return player-visible Information entities"
    )
    limit: int = Field(20, ge=1, le=100, description="Maximum number of results")
    offset: int = Field(0, ge=0, description="Number of results to skip")
    sort_by: SearchSortBy = Field(SearchSortBy.RELEVANCE, description="Sort criteria")
    sort_order: SearchSortOrder = Field(SearchSortOrder.DESC, description="Sort order")
    
    @field_validator('query')
    @classmethod
    def validate_query(cls, v: str) -> str:
        """Validate and clean search query."""
        if not v or len(v.strip()) == 0:
            raise ValueError('Search query cannot be empty')
        
        # Clean the query string
        cleaned = v.strip()
        if len(cleaned) > 500:
            raise ValueError('Search query too long (max 500 characters)')
        
        return cleaned
    
    @field_validator('entity_types')
    @classmethod
    def validate_entity_types(cls, v: Optional[List[SearchEntityType]]) -> Optional[List[SearchEntityType]]:
        """Validate entity types list."""
        if v is not None:
            # Remove duplicates while preserving order
            seen = set()
            unique_types = []
            for entity_type in v:
                if entity_type not in seen:
                    seen.add(entity_type)
                    unique_types.append(entity_type)
            return unique_types
        return v


class AdvancedSearchRequest(SearchRequest):
    """Advanced search request with additional filtering options."""
    # Date range filtering
    date_from: Optional[date] = Field(None, description="Filter results from this date")
    date_to: Optional[date] = Field(None, description="Filter results to this date")
    
    # Information-specific filters
    min_importance: Optional[int] = Field(None, ge=1, le=5, description="Minimum importance level for Information entities")
    max_importance: Optional[int] = Field(None, ge=1, le=5, description="Maximum importance level for Information entities")
    info_types: Optional[List[InformationType]] = Field(None, description="Filter Information by type")
    source_types: Optional[List[SourceType]] = Field(None, description="Filter Information by source type")
    
    # Content filtering
    include_json_fields: bool = Field(
        True, 
        description="Include JSON attributes/properties in search"
    )
    exact_phrase: bool = Field(
        False, 
        description="Search for exact phrase instead of individual words"
    )
    case_sensitive: bool = Field(
        False, 
        description="Perform case-sensitive search"
    )
    
    @field_validator('date_from', 'date_to')
    @classmethod
    def validate_dates(cls, v: Optional[date]) -> Optional[date]:
        """Validate date ranges."""
        if v is not None and v > date.today():
            raise ValueError('Date cannot be in the future')
        return v
    
    def model_post_init(self) -> None:
        """Additional validation after model creation."""
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError('date_from cannot be after date_to')
        
        if (self.min_importance is not None and 
            self.max_importance is not None and 
            self.min_importance > self.max_importance):
            raise ValueError('min_importance cannot be greater than max_importance')


class SearchResultItem(BaseModel):
    """Individual search result item."""
    entity_type: SearchEntityType = Field(..., description="Type of entity found")
    entity_id: UUID = Field(..., description="Unique identifier of the entity")
    title: str = Field(..., description="Display title/name of the entity")
    snippet: str = Field(..., description="Preview text showing matched content")
    relevance_score: Optional[float] = Field(
        None, 
        ge=0.0, 
        le=1.0, 
        description="Relevance score (0.0 to 1.0)"
    )
    matched_fields: List[str] = Field(
        default_factory=list,
        description="Fields that contained the search terms"
    )
    created_at: datetime = Field(..., description="Entity creation timestamp")
    updated_at: datetime = Field(..., description="Entity last update timestamp")
    
    # Entity-specific metadata
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional entity-specific information"
    )


class SearchResponse(BaseModel):
    """Response for search queries."""
    results: List[SearchResultItem] = Field(..., description="Search result items")
    total: int = Field(..., ge=0, description="Total number of matching results")
    query: str = Field(..., description="Original search query")
    entity_types_searched: List[SearchEntityType] = Field(
        ..., 
        description="Entity types included in search"
    )
    limit: int = Field(..., description="Maximum results requested")
    offset: int = Field(..., description="Number of results skipped")
    search_duration_ms: Optional[float] = Field(
        None, 
        description="Search execution time in milliseconds"
    )
    suggestions: Optional[List[str]] = Field(
        None,
        description="Alternative search suggestions"
    )


class SearchSuggestionRequest(BaseModel):
    """Request for search auto-complete suggestions."""
    partial_query: str = Field(
        ..., 
        min_length=1, 
        max_length=100,
        description="Partial search query for suggestions"
    )
    max_suggestions: int = Field(10, ge=1, le=20, description="Maximum number of suggestions")
    entity_types: Optional[List[SearchEntityType]] = Field(
        None,
        description="Limit suggestions to specific entity types"
    )
    
    @field_validator('partial_query')
    @classmethod
    def validate_partial_query(cls, v: str) -> str:
        """Validate partial query."""
        if not v or len(v.strip()) == 0:
            raise ValueError('Partial query cannot be empty')
        return v.strip()


class SearchSuggestionResponse(BaseModel):
    """Response for search suggestions."""
    suggestions: List[str] = Field(..., description="Suggested search terms")
    partial_query: str = Field(..., description="Original partial query")
    entity_types: List[SearchEntityType] = Field(
        ..., 
        description="Entity types used for suggestions"
    )


class SearchStatsRequest(BaseModel):
    """Request for search statistics."""
    date_from: Optional[date] = Field(None, description="Statistics from this date")
    date_to: Optional[date] = Field(None, description="Statistics to this date")
    
    @field_validator('date_from', 'date_to')
    @classmethod
    def validate_dates(cls, v: Optional[date]) -> Optional[date]:
        """Validate date ranges."""
        if v is not None and v > date.today():
            raise ValueError('Date cannot be in the future')
        return v


class PopularQuery(BaseModel):
    """Popular search query information."""
    query: str = Field(..., description="Search query text")
    count: int = Field(..., ge=0, description="Number of times searched")
    last_searched: datetime = Field(..., description="Most recent search timestamp")


class EntityTypeStats(BaseModel):
    """Statistics for entity type search distribution."""
    entity_type: SearchEntityType = Field(..., description="Entity type")
    search_count: int = Field(..., ge=0, description="Number of searches")
    result_count: int = Field(..., ge=0, description="Total results returned")
    avg_results_per_search: float = Field(..., ge=0.0, description="Average results per search")


class SearchStatsResponse(BaseModel):
    """Response for search statistics."""
    total_searches: int = Field(..., ge=0, description="Total number of searches performed")
    unique_queries: int = Field(..., ge=0, description="Number of unique search queries")
    popular_queries: List[PopularQuery] = Field(
        ..., 
        description="Most popular search queries"
    )
    entity_type_distribution: List[EntityTypeStats] = Field(
        ...,
        description="Search distribution across entity types"
    )
    recent_searches: List[str] = Field(
        ...,
        description="Recent search queries (anonymized)"
    )
    date_from: Optional[date] = Field(None, description="Statistics period start")
    date_to: Optional[date] = Field(None, description="Statistics period end")
    avg_search_duration_ms: Optional[float] = Field(
        None,
        description="Average search execution time"
    )


class SearchError(BaseModel):
    """Search error response."""
    error: str = Field(..., description="Error type")
    message: str = Field(..., description="Human-readable error message")
    details: Optional[Dict[str, Any]] = Field(None, description="Additional error details")


class BulkSearchRequest(BaseModel):
    """Request for bulk search operations."""
    queries: List[str] = Field(
        ..., 
        min_length=1, 
        max_length=10,
        description="Multiple search queries to execute"
    )
    entity_types: Optional[List[SearchEntityType]] = Field(
        None,
        description="Entity types to search across all queries"
    )
    limit_per_query: int = Field(10, ge=1, le=50, description="Max results per query")
    
    @field_validator('queries')
    @classmethod
    def validate_queries(cls, v: List[str]) -> List[str]:
        """Validate bulk search queries."""
        if not v:
            raise ValueError('At least one query is required')
        
        cleaned_queries = []
        for query in v:
            if not query or len(query.strip()) == 0:
                raise ValueError('All queries must be non-empty')
            cleaned_queries.append(query.strip())
        
        return cleaned_queries


class BulkSearchResponse(BaseModel):
    """Response for bulk search operations."""
    results: Dict[str, SearchResponse] = Field(
        ...,
        description="Search results keyed by query"
    )
    total_queries: int = Field(..., description="Number of queries processed")
    successful_queries: int = Field(..., description="Number of successful queries")
    failed_queries: List[str] = Field(
        default_factory=list,
        description="Queries that failed to execute"
    )


class SearchFilterSummary(BaseModel):
    """Summary of available search filters for the workspace."""
    available_entity_types: List[SearchEntityType] = Field(
        ...,
        description="Entity types available in this workspace"
    )
    entity_counts: Dict[SearchEntityType, int] = Field(
        ...,
        description="Count of entities by type"
    )
    date_range: Dict[str, Optional[date]] = Field(
        ...,
        description="Available date range (earliest/latest)"
    )
    information_importance_range: Dict[str, int] = Field(
        ...,
        description="Available importance levels for Information entities"
    )
    available_info_types: List[InformationType] = Field(
        default_factory=list,
        description="Available Information types"
    )
    available_source_types: List[SourceType] = Field(
        default_factory=list,
        description="Available Information source types"
    )


# Export commonly used schemas
__all__ = [
    "SearchRequest",
    "AdvancedSearchRequest", 
    "SearchResultItem",
    "SearchResponse",
    "SearchSuggestionRequest",
    "SearchSuggestionResponse",
    "SearchStatsRequest",
    "SearchStatsResponse",
    "SearchError",
    "BulkSearchRequest",
    "BulkSearchResponse",
    "SearchFilterSummary",
    "SearchEntityType",
    "SearchSortBy",
    "SearchSortOrder",
    "PopularQuery",
    "EntityTypeStats"
]