"""
SearchController for unified search across all campaign entities.

This controller provides comprehensive search functionality including:
- Full-text search across multiple entity types
- Player visibility filtering for Information entities
- Search result ranking and relevance scoring
- Auto-complete and suggestion features
- Search statistics and analytics
- Advanced filtering and sorting options
"""

from typing import List, Dict, Any, Optional, Set, Tuple, Union
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_, and_, case, cast, String, text
from sqlalchemy.sql import Select
from sqlalchemy.orm import selectinload
from datetime import datetime, date, timezone
import re
import time
from collections import defaultdict, Counter
import asyncio

from app.core.dependencies import WorkspaceAccess
from app.models.campaign import (
    Character, Location, Session, JournalEntry, Item, Information,
    EntityType, CharacterType, LocationType, SessionStatus,
    JournalEntryType, ItemType, ItemRarity, InformationType, SourceType
)
from app.api.schemas_dir.search import (
    SearchRequest, AdvancedSearchRequest, SearchResultItem, SearchResponse,
    SearchSuggestionRequest, SearchSuggestionResponse,
    SearchStatsRequest, SearchStatsResponse, PopularQuery, EntityTypeStats,
    BulkSearchRequest, BulkSearchResponse, SearchFilterSummary,
    SearchEntityType, SearchSortBy, SearchSortOrder
)


class SearchController:
    """Controller for unified search operations across campaign entities."""
    
    # Entity type mappings
    ENTITY_MODEL_MAP = {
        SearchEntityType.CHARACTER: Character,
        SearchEntityType.LOCATION: Location,
        SearchEntityType.SESSION: Session,
        SearchEntityType.JOURNAL: JournalEntry,
        SearchEntityType.ITEM: Item,
        SearchEntityType.INFORMATION: Information
    }
    
    # Primary search fields for each entity type
    SEARCH_FIELDS_MAP = {
        SearchEntityType.CHARACTER: ['name', 'description'],
        SearchEntityType.LOCATION: ['name', 'description'],
        SearchEntityType.SESSION: ['title', 'description', 'agenda', 'notes', 'summary'],
        SearchEntityType.JOURNAL: ['title', 'content'],
        SearchEntityType.ITEM: ['name', 'description'],
        SearchEntityType.INFORMATION: ['title', 'content', 'discovery_method']
    }
    
    # JSON fields that can be searched
    JSON_SEARCH_FIELDS = {
        SearchEntityType.CHARACTER: 'attributes',
        SearchEntityType.LOCATION: 'attributes',
        SearchEntityType.ITEM: 'properties'
    }
    
    def __init__(self):
        """Initialize the search controller."""
        pass
    
    async def search_all_entities(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        request: Union[SearchRequest, AdvancedSearchRequest]
    ) -> SearchResponse:
        """
        Perform unified search across all specified entity types.
        
        Args:
            db: Database session
            workspace_access: Workspace access control
            request: Search request parameters
            
        Returns:
            SearchResponse with mixed entity results
        """
        start_time = time.time()
        
        # Determine which entity types to search
        entity_types = request.entity_types or list(self.ENTITY_MODEL_MAP.keys())
        
        # Execute searches for each entity type
        all_results = []
        total_count = 0
        
        # Use asyncio.gather for concurrent searches if needed
        search_tasks = []
        for entity_type in entity_types:
            task = self._search_entity_type(
                db, workspace_access, entity_type, request
            )
            search_tasks.append(task)
        
        # Execute all searches concurrently
        entity_results = await asyncio.gather(*search_tasks)
        
        # Combine and process results
        for results, count in entity_results:
            all_results.extend(results)
            total_count += count
        
        # Sort results by relevance or specified criteria
        sorted_results = self._sort_search_results(all_results, request)
        
        # Apply pagination
        paginated_results = sorted_results[request.offset:request.offset + request.limit]
        
        # Calculate search duration
        search_duration = (time.time() - start_time) * 1000  # Convert to milliseconds
        
        # Generate suggestions if few results found
        suggestions = []
        if len(all_results) < 3:
            suggestions = await self._generate_search_suggestions(
                db, workspace_access, request.query
            )
        
        return SearchResponse(
            results=paginated_results,
            total=total_count,
            query=request.query,
            entity_types_searched=entity_types,
            limit=request.limit,
            offset=request.offset,
            search_duration_ms=search_duration,
            suggestions=suggestions
        )
    
    async def _search_entity_type(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        entity_type: SearchEntityType,
        request: Union[SearchRequest, AdvancedSearchRequest]
    ) -> Tuple[List[SearchResultItem], int]:
        """
        Search within a specific entity type.
        
        Args:
            db: Database session
            workspace_access: Workspace access control
            entity_type: Type of entity to search
            request: Search request parameters
            
        Returns:
            Tuple of (search results, total count)
        """
        model = self.ENTITY_MODEL_MAP[entity_type]
        search_fields = self.SEARCH_FIELDS_MAP[entity_type]
        
        # Build base query
        query = select(model).where(
            and_(
                model.workspace_id == workspace_access.workspace_id,
                model.deleted_at.is_(None)
            )
        )
        
        # Apply text search
        search_conditions = self._build_search_conditions(
            model, entity_type, request.query, search_fields, request
        )
        if search_conditions:
            query = query.where(or_(*search_conditions))
        
        # Apply entity-specific filters
        query = await self._apply_entity_filters(query, model, entity_type, request)
        
        # Apply player visibility filtering for Information entities
        if entity_type == SearchEntityType.INFORMATION and request.player_visible_only:
            query = query.where(model.is_player_visible == True)
        
        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        count_result = await db.execute(count_query)
        total = count_result.scalar()
        
        # Execute main query with reasonable limit for sorting
        # We'll sort across all entities later, so get more results here
        search_limit = min(request.limit * len(request.entity_types or [1]) * 2, 1000)
        results = await db.execute(query.limit(search_limit))
        entities = results.scalars().all()
        
        # Convert to search result items
        search_results = []
        for entity in entities:
            result_item = await self._entity_to_search_result(
                entity, entity_type, request.query, search_fields
            )
            search_results.append(result_item)
        
        return search_results, total
    
    def _build_search_conditions(
        self,
        model,
        entity_type: SearchEntityType,
        query: str,
        search_fields: List[str],
        request: Union[SearchRequest, AdvancedSearchRequest]
    ) -> List:
        """
        Build search conditions for text fields.
        
        Args:
            model: SQLModel class
            entity_type: Type of entity
            query: Search query string
            search_fields: Fields to search in
            request: Search request for additional options
            
        Returns:
            List of search conditions
        """
        conditions = []
        
        # Prepare search terms
        if isinstance(request, AdvancedSearchRequest) and request.exact_phrase:
            search_terms = [query]
        else:
            # Split query into individual terms
            search_terms = [term.strip() for term in query.split() if term.strip()]
        
        # Case sensitivity handling
        case_sensitive = (
            isinstance(request, AdvancedSearchRequest) and 
            request.case_sensitive
        )
        
        for search_term in search_terms:
            term_conditions = []
            
            # Search in primary text fields
            for field_name in search_fields:
                if hasattr(model, field_name):
                    field = getattr(model, field_name)
                    if case_sensitive:
                        term_conditions.append(field.like(f"%{search_term}%"))
                    else:
                        term_conditions.append(field.ilike(f"%{search_term}%"))
            
            # Search in JSON fields if enabled
            if (isinstance(request, AdvancedSearchRequest) and 
                request.include_json_fields and 
                entity_type in self.JSON_SEARCH_FIELDS):
                
                json_field_name = self.JSON_SEARCH_FIELDS[entity_type]
                if hasattr(model, json_field_name):
                    json_field = getattr(model, json_field_name)
                    
                    # Search in JSON field using PostgreSQL operators
                    json_search = cast(json_field, String)
                    if case_sensitive:
                        term_conditions.append(json_search.like(f"%{search_term}%"))
                    else:
                        term_conditions.append(json_search.ilike(f"%{search_term}%"))
            
            if term_conditions:
                conditions.append(or_(*term_conditions))
        
        return conditions
    
    async def _apply_entity_filters(
        self,
        query: Select,
        model,
        entity_type: SearchEntityType,
        request: Union[SearchRequest, AdvancedSearchRequest]
    ) -> Select:
        """
        Apply entity-specific filters to the query.
        
        Args:
            query: Base SQLAlchemy query
            model: Entity model class
            entity_type: Type of entity
            request: Search request with filters
            
        Returns:
            Modified query with filters applied
        """
        if not isinstance(request, AdvancedSearchRequest):
            return query
        
        # Date range filtering
        if request.date_from or request.date_to:
            date_field = None
            if entity_type == SearchEntityType.SESSION and hasattr(model, 'session_date'):
                date_field = model.session_date
            elif entity_type == SearchEntityType.JOURNAL and hasattr(model, 'entry_date'):
                date_field = model.entry_date
            elif hasattr(model, 'created_at'):
                date_field = func.date(model.created_at)
            
            if date_field is not None:
                if request.date_from:
                    query = query.where(date_field >= request.date_from)
                if request.date_to:
                    query = query.where(date_field <= request.date_to)
        
        # Information-specific filters
        if entity_type == SearchEntityType.INFORMATION:
            if request.min_importance is not None:
                query = query.where(model.importance_level >= request.min_importance)
            if request.max_importance is not None:
                query = query.where(model.importance_level <= request.max_importance)
            if request.info_types:
                query = query.where(model.info_type.in_(request.info_types))
            if request.source_types:
                query = query.where(model.source_type.in_(request.source_types))
        
        return query
    
    async def _entity_to_search_result(
        self,
        entity,
        entity_type: SearchEntityType,
        query: str,
        search_fields: List[str]
    ) -> SearchResultItem:
        """
        Convert an entity to a search result item.
        
        Args:
            entity: Database entity
            entity_type: Type of entity
            query: Original search query
            search_fields: Fields that were searched
            
        Returns:
            SearchResultItem with entity information
        """
        # Get title/name
        title = ""
        if hasattr(entity, 'name'):
            title = entity.name
        elif hasattr(entity, 'title'):
            title = entity.title
        
        # Generate snippet with search term highlighting
        snippet = self._generate_snippet(entity, query, search_fields)
        
        # Calculate relevance score
        relevance_score = self._calculate_relevance_score(entity, query, search_fields)
        
        # Determine which fields matched
        matched_fields = self._get_matched_fields(entity, query, search_fields)
        
        # Build metadata
        metadata = self._build_entity_metadata(entity, entity_type)
        
        return SearchResultItem(
            entity_type=entity_type,
            entity_id=entity.id,
            title=title,
            snippet=snippet,
            relevance_score=relevance_score,
            matched_fields=matched_fields,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            metadata=metadata
        )
    
    def _generate_snippet(
        self, 
        entity, 
        query: str, 
        search_fields: List[str],
        max_length: int = 200
    ) -> str:
        """
        Generate a snippet showing search term context.
        
        Args:
            entity: Database entity
            query: Search query
            search_fields: Fields to extract snippet from
            max_length: Maximum snippet length
            
        Returns:
            Snippet string with highlighted context
        """
        search_terms = [term.strip().lower() for term in query.split() if term.strip()]
        snippet_parts = []
        
        # Look for search terms in each field
        for field_name in search_fields:
            if hasattr(entity, field_name):
                field_value = getattr(entity, field_name)
                if field_value:
                    field_str = str(field_value).strip()
                    
                    # Find the best match location
                    best_match_pos = -1
                    for term in search_terms:
                        pos = field_str.lower().find(term)
                        if pos != -1:
                            best_match_pos = pos
                            break
                    
                    if best_match_pos != -1:
                        # Extract context around the match
                        start = max(0, best_match_pos - 50)
                        end = min(len(field_str), best_match_pos + 100)
                        context = field_str[start:end]
                        
                        # Add ellipsis if truncated
                        if start > 0:
                            context = "..." + context
                        if end < len(field_str):
                            context = context + "..."
                        
                        snippet_parts.append(context)
                        break
        
        # If no specific matches found, use description or first available field
        if not snippet_parts:
            for field_name in ['description', 'content'] + search_fields:
                if hasattr(entity, field_name):
                    field_value = getattr(entity, field_name)
                    if field_value:
                        field_str = str(field_value).strip()
                        if len(field_str) > max_length:
                            snippet_parts.append(field_str[:max_length-3] + "...")
                        else:
                            snippet_parts.append(field_str)
                        break
        
        # Join and truncate final snippet
        final_snippet = " | ".join(snippet_parts)
        if len(final_snippet) > max_length:
            final_snippet = final_snippet[:max_length-3] + "..."
        
        return final_snippet or "No preview available"
    
    def _calculate_relevance_score(
        self, 
        entity, 
        query: str, 
        search_fields: List[str]
    ) -> float:
        """
        Calculate relevance score for search result.
        
        Args:
            entity: Database entity
            query: Search query
            search_fields: Fields that were searched
            
        Returns:
            Relevance score between 0.0 and 1.0
        """
        if not query.strip():
            return 0.0
        
        search_terms = [term.strip().lower() for term in query.split() if term.strip()]
        score = 0.0
        max_possible_score = 0.0
        
        # Field weights (higher = more important)
        field_weights = {
            'name': 1.0,
            'title': 1.0,
            'description': 0.7,
            'content': 0.7,
            'agenda': 0.5,
            'notes': 0.5,
            'summary': 0.5,
            'discovery_method': 0.3
        }
        
        for field_name in search_fields:
            if hasattr(entity, field_name):
                field_value = getattr(entity, field_name)
                if field_value and field_name in field_weights:
                    field_str = str(field_value).lower()
                    field_weight = field_weights[field_name]
                    max_possible_score += field_weight
                    
                    # Check for exact matches (higher score)
                    if query.lower() in field_str:
                        score += field_weight * 0.8
                    
                    # Check for individual term matches
                    term_matches = sum(1 for term in search_terms if term in field_str)
                    if term_matches > 0:
                        score += field_weight * (term_matches / len(search_terms)) * 0.6
                    
                    # Bonus for matches in title/name fields
                    if field_name in ['name', 'title'] and any(term in field_str for term in search_terms):
                        score += 0.2
        
        # Normalize score
        if max_possible_score > 0:
            normalized_score = min(1.0, score / max_possible_score)
        else:
            normalized_score = 0.0
        
        return round(normalized_score, 3)
    
    def _get_matched_fields(
        self, 
        entity, 
        query: str, 
        search_fields: List[str]
    ) -> List[str]:
        """
        Determine which fields contained search matches.
        
        Args:
            entity: Database entity
            query: Search query
            search_fields: Fields to check
            
        Returns:
            List of field names that contained matches
        """
        search_terms = [term.strip().lower() for term in query.split() if term.strip()]
        matched_fields = []
        
        for field_name in search_fields:
            if hasattr(entity, field_name):
                field_value = getattr(entity, field_name)
                if field_value:
                    field_str = str(field_value).lower()
                    if any(term in field_str for term in search_terms):
                        matched_fields.append(field_name)
        
        return matched_fields
    
    def _build_entity_metadata(
        self, 
        entity, 
        entity_type: SearchEntityType
    ) -> Dict[str, Any]:
        """
        Build entity-specific metadata for search results.
        
        Args:
            entity: Database entity
            entity_type: Type of entity
            
        Returns:
            Metadata dictionary
        """
        metadata = {}
        
        # Common metadata
        if hasattr(entity, 'workspace_id'):
            metadata['workspace_id'] = str(entity.workspace_id)
        
        # Entity-specific metadata
        if entity_type == SearchEntityType.CHARACTER:
            metadata['character_type'] = entity.character_type.value if entity.character_type else None
        elif entity_type == SearchEntityType.LOCATION:
            metadata['location_type'] = entity.location_type.value if entity.location_type else None
            if hasattr(entity, 'parent_location_id') and entity.parent_location_id:
                metadata['parent_location_id'] = str(entity.parent_location_id)
        elif entity_type == SearchEntityType.SESSION:
            metadata['status'] = entity.status.value if entity.status else None
            metadata['session_date'] = entity.session_date.isoformat() if entity.session_date else None
        elif entity_type == SearchEntityType.JOURNAL:
            metadata['entry_type'] = entity.entry_type.value if entity.entry_type else None
            metadata['entry_date'] = entity.entry_date.isoformat() if entity.entry_date else None
            metadata['is_major_event'] = entity.is_major_event
        elif entity_type == SearchEntityType.ITEM:
            metadata['item_type'] = entity.item_type.value if entity.item_type else None
            metadata['rarity'] = entity.rarity.value if entity.rarity else None
            metadata['value_gp'] = entity.value_gp
        elif entity_type == SearchEntityType.INFORMATION:
            metadata['info_type'] = entity.info_type.value if entity.info_type else None
            metadata['source_type'] = entity.source_type.value if entity.source_type else None
            metadata['is_player_visible'] = entity.is_player_visible
            metadata['importance_level'] = entity.importance_level
        
        return metadata
    
    def _sort_search_results(
        self, 
        results: List[SearchResultItem], 
        request: Union[SearchRequest, AdvancedSearchRequest]
    ) -> List[SearchResultItem]:
        """
        Sort search results according to request criteria.
        
        Args:
            results: List of search results
            request: Search request with sorting preferences
            
        Returns:
            Sorted list of search results
        """
        if not results:
            return results
        
        reverse_order = (request.sort_order == SearchSortOrder.DESC)
        
        if request.sort_by == SearchSortBy.RELEVANCE:
            # Sort by relevance score, then by created_at for ties
            results.sort(
                key=lambda x: (
                    x.relevance_score or 0.0,
                    x.created_at
                ),
                reverse=reverse_order
            )
        elif request.sort_by == SearchSortBy.DATE_CREATED:
            results.sort(key=lambda x: x.created_at, reverse=reverse_order)
        elif request.sort_by == SearchSortBy.DATE_UPDATED:
            results.sort(key=lambda x: x.updated_at, reverse=reverse_order)
        elif request.sort_by == SearchSortBy.ALPHABETICAL:
            results.sort(key=lambda x: x.title.lower(), reverse=reverse_order)
        elif request.sort_by == SearchSortBy.IMPORTANCE:
            # Sort by importance (Information entities), then relevance
            results.sort(
                key=lambda x: (
                    x.metadata.get('importance_level', 0),
                    x.relevance_score or 0.0
                ),
                reverse=reverse_order
            )
        
        return results
    
    async def get_search_suggestions(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        request: SearchSuggestionRequest
    ) -> SearchSuggestionResponse:
        """
        Get search auto-complete suggestions.
        
        Args:
            db: Database session
            workspace_access: Workspace access control
            request: Suggestion request parameters
            
        Returns:
            SearchSuggestionResponse with suggestions
        """
        suggestions = await self._generate_search_suggestions(
            db, workspace_access, request.partial_query, 
            request.max_suggestions, request.entity_types
        )
        
        return SearchSuggestionResponse(
            suggestions=suggestions,
            partial_query=request.partial_query,
            entity_types=request.entity_types or list(self.ENTITY_MODEL_MAP.keys())
        )
    
    async def _generate_search_suggestions(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        partial_query: str,
        max_suggestions: int = 10,
        entity_types: Optional[List[SearchEntityType]] = None
    ) -> List[str]:
        """
        Generate search suggestions based on partial query.
        
        Args:
            db: Database session
            workspace_access: Workspace access control
            partial_query: Partial search string
            max_suggestions: Maximum suggestions to return
            entity_types: Limit to specific entity types
            
        Returns:
            List of suggestion strings
        """
        suggestions = set()
        entity_types = entity_types or list(self.ENTITY_MODEL_MAP.keys())
        
        for entity_type in entity_types:
            model = self.ENTITY_MODEL_MAP[entity_type]
            search_fields = self.SEARCH_FIELDS_MAP[entity_type]
            
            # Query for entities with fields starting with or containing partial query
            for field_name in search_fields[:2]:  # Limit to primary fields for performance
                if hasattr(model, field_name):
                    field = getattr(model, field_name)
                    
                    # Build suggestion query
                    query = select(field).where(
                        and_(
                            model.workspace_id == workspace_access.workspace_id,
                            model.deleted_at.is_(None),
                            field.ilike(f"%{partial_query}%")
                        )
                    ).limit(20)  # Get more than needed for filtering
                    
                    try:
                        result = await db.execute(query)
                        values = result.scalars().all()
                        
                        # Extract relevant suggestions
                        for value in values:
                            if value:
                                value_str = str(value).strip()
                                
                                # Add full value if it contains partial query
                                if partial_query.lower() in value_str.lower():
                                    suggestions.add(value_str)
                                
                                # Extract words that start with partial query
                                words = re.findall(r'\b\w+', value_str)
                                for word in words:
                                    if word.lower().startswith(partial_query.lower()) and len(word) > len(partial_query):
                                        suggestions.add(word)
                                
                                if len(suggestions) >= max_suggestions * 2:
                                    break
                    except Exception:
                        # Continue with other fields if this one fails
                        continue
            
            if len(suggestions) >= max_suggestions:
                break
        
        # Sort suggestions by relevance and length
        sorted_suggestions = sorted(
            suggestions,
            key=lambda x: (
                0 if x.lower().startswith(partial_query.lower()) else 1,  # Prefix matches first
                len(x),  # Shorter suggestions first
                x.lower()  # Alphabetical
            )
        )
        
        return sorted_suggestions[:max_suggestions]
    
    async def get_search_stats(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        request: SearchStatsRequest
    ) -> SearchStatsResponse:
        """
        Get search statistics and analytics.
        
        Note: This is a simplified implementation. In production, you would
        typically store search logs in a separate table for proper analytics.
        
        Args:
            db: Database session
            workspace_access: Workspace access control
            request: Stats request parameters
            
        Returns:
            SearchStatsResponse with analytics data
        """
        # For now, return mock data since we don't have search logging implemented
        # In production, you would query a search_logs table
        
        return SearchStatsResponse(
            total_searches=0,
            unique_queries=0,
            popular_queries=[],
            entity_type_distribution=[],
            recent_searches=[],
            date_from=request.date_from,
            date_to=request.date_to,
            avg_search_duration_ms=None
        )
    
    async def get_search_filter_summary(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess
    ) -> SearchFilterSummary:
        """
        Get summary of available search filters for the workspace.
        
        Args:
            db: Database session
            workspace_access: Workspace access control
            
        Returns:
            SearchFilterSummary with available filters
        """
        entity_counts = {}
        date_ranges = {}
        importance_ranges = {'min': 5, 'max': 1}
        info_types = set()
        source_types = set()
        
        # Count entities by type and gather filter data
        for entity_type, model in self.ENTITY_MODEL_MAP.items():
            # Get count
            count_query = select(func.count()).where(
                and_(
                    model.workspace_id == workspace_access.workspace_id,
                    model.deleted_at.is_(None)
                )
            )
            count_result = await db.execute(count_query)
            entity_counts[entity_type] = count_result.scalar()
            
            # Gather date range data
            if entity_type == SearchEntityType.SESSION:
                date_query = select(
                    func.min(model.session_date),
                    func.max(model.session_date)
                ).where(
                    and_(
                        model.workspace_id == workspace_access.workspace_id,
                        model.deleted_at.is_(None),
                        model.session_date.is_not(None)
                    )
                )
                date_result = await db.execute(date_query)
                min_date, max_date = date_result.first()
                if min_date and max_date:
                    date_ranges['session'] = {'min': min_date, 'max': max_date}
            
            elif entity_type == SearchEntityType.JOURNAL:
                date_query = select(
                    func.min(model.entry_date),
                    func.max(model.entry_date)
                ).where(
                    and_(
                        model.workspace_id == workspace_access.workspace_id,
                        model.deleted_at.is_(None)
                    )
                )
                date_result = await db.execute(date_query)
                min_date, max_date = date_result.first()
                if min_date and max_date:
                    date_ranges['journal'] = {'min': min_date, 'max': max_date}
            
            # Gather Information-specific data
            elif entity_type == SearchEntityType.INFORMATION:
                info_query = select(
                    func.min(model.importance_level),
                    func.max(model.importance_level),
                    func.array_agg(model.info_type.distinct()),
                    func.array_agg(model.source_type.distinct())
                ).where(
                    and_(
                        model.workspace_id == workspace_access.workspace_id,
                        model.deleted_at.is_(None)
                    )
                )
                try:
                    info_result = await db.execute(info_query)
                    min_imp, max_imp, info_type_array, source_type_array = info_result.first()
                    
                    if min_imp is not None:
                        importance_ranges['min'] = min(importance_ranges['min'], min_imp)
                    if max_imp is not None:
                        importance_ranges['max'] = max(importance_ranges['max'], max_imp)
                    
                    if info_type_array:
                        info_types.update(t for t in info_type_array if t)
                    if source_type_array:
                        source_types.update(t for t in source_type_array if t)
                        
                except Exception:
                    # Handle potential issues with array aggregation
                    pass
        
        # Calculate overall date range
        all_dates = []
        for range_data in date_ranges.values():
            if range_data.get('min'):
                all_dates.append(range_data['min'])
            if range_data.get('max'):
                all_dates.append(range_data['max'])
        
        overall_date_range = {
            'earliest': min(all_dates) if all_dates else None,
            'latest': max(all_dates) if all_dates else None
        }
        
        return SearchFilterSummary(
            available_entity_types=list(entity_counts.keys()),
            entity_counts=entity_counts,
            date_range=overall_date_range,
            information_importance_range=importance_ranges,
            available_info_types=list(info_types),
            available_source_types=list(source_types)
        )