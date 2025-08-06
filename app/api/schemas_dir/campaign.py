from pydantic import BaseModel, Field, field_validator
from typing import Optional, Dict, Any, List
from datetime import datetime, date
from uuid import UUID
from enum import Enum

from app.models.campaign import (
    CharacterType, LocationType, SessionStatus, JournalEntryType, 
    ItemType, ItemRarity, InformationType, SourceType, EntityType
)


# Base schemas
class EntityBase(BaseModel):
    """Base schema for all campaign entities."""
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None


class EntityTimestamps(BaseModel):
    """Timestamps for entity responses."""
    created_at: datetime
    updated_at: datetime
    deleted_at: Optional[datetime] = None


class EntityResponse(EntityBase, EntityTimestamps):
    """Base response schema for entities with timestamps."""
    id: UUID
    workspace_id: UUID


# Character schemas
class CharacterBase(EntityBase):
    """Base schema for Character entities."""
    character_type: CharacterType
    attributes: Dict[str, Any] = Field(default_factory=dict)


class CharacterCreate(CharacterBase):
    """Schema for creating a Character."""
    pass


class CharacterUpdate(BaseModel):
    """Schema for updating a Character."""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    character_type: Optional[CharacterType] = None
    attributes: Optional[Dict[str, Any]] = None


class CharacterResponse(CharacterBase, EntityResponse):
    """Schema for Character responses."""
    pass


# Location schemas
class LocationBase(EntityBase):
    """Base schema for Location entities."""
    location_type: LocationType
    parent_location_id: Optional[UUID] = None
    attributes: Dict[str, Any] = Field(default_factory=dict)


class LocationCreate(LocationBase):
    """Schema for creating a Location."""
    pass


class LocationUpdate(BaseModel):
    """Schema for updating a Location."""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    location_type: Optional[LocationType] = None
    parent_location_id: Optional[UUID] = None
    attributes: Optional[Dict[str, Any]] = None


class LocationResponse(LocationBase, EntityResponse):
    """Schema for Location responses."""
    pass


# Session schemas
class SessionBase(BaseModel):
    """Base schema for Session entities."""
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    session_date: Optional[date] = None
    status: SessionStatus = Field(default=SessionStatus.PLANNED)
    agenda: Optional[str] = None
    notes: Optional[str] = None
    summary: Optional[str] = None
    session_number: Optional[int] = None


class SessionCreate(SessionBase):
    """Schema for creating a Session."""
    pass


class SessionUpdate(BaseModel):
    """Schema for updating a Session."""
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    session_date: Optional[date] = None
    status: Optional[SessionStatus] = None
    agenda: Optional[str] = None
    notes: Optional[str] = None
    summary: Optional[str] = None
    session_number: Optional[int] = None


class SessionResponse(SessionBase, EntityTimestamps):
    """Schema for Session responses."""
    id: UUID
    workspace_id: UUID


# Journal Entry schemas
class JournalEntryBase(BaseModel):
    """Base schema for JournalEntry entities."""
    title: str = Field(..., min_length=1, max_length=255)
    content: str = Field(..., min_length=1)
    entry_type: JournalEntryType = Field(default=JournalEntryType.GENERAL)
    entry_date: date = Field(default_factory=date.today)
    is_major_event: bool = Field(default=False)


class JournalEntryCreate(JournalEntryBase):
    """Schema for creating a JournalEntry."""
    pass


class JournalEntryUpdate(BaseModel):
    """Schema for updating a JournalEntry."""
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    content: Optional[str] = Field(None, min_length=1)
    entry_type: Optional[JournalEntryType] = None
    entry_date: Optional[date] = None
    is_major_event: Optional[bool] = None


class JournalEntryResponse(JournalEntryBase, EntityTimestamps):
    """Schema for JournalEntry responses."""
    id: UUID
    workspace_id: UUID


# Item schemas
class ItemBase(EntityBase):
    """Base schema for Item entities."""
    item_type: ItemType
    rarity: ItemRarity = Field(default=ItemRarity.COMMON)
    properties: Dict[str, Any] = Field(default_factory=dict)
    value_gp: Optional[int] = Field(None, ge=0)
    weight_lbs: Optional[float] = Field(None, ge=0)

    @field_validator('value_gp')
    @classmethod
    def validate_value_gp(cls, v):
        if v is not None and v < 0:
            raise ValueError('Item value must be non-negative')
        return v

    @field_validator('weight_lbs')
    @classmethod
    def validate_weight_lbs(cls, v):
        if v is not None and v < 0:
            raise ValueError('Item weight must be non-negative')
        return v


class ItemCreate(ItemBase):
    """Schema for creating an Item."""
    pass


class ItemUpdate(BaseModel):
    """Schema for updating an Item."""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    item_type: Optional[ItemType] = None
    rarity: Optional[ItemRarity] = None
    properties: Optional[Dict[str, Any]] = None
    value_gp: Optional[int] = Field(None, ge=0)
    weight_lbs: Optional[float] = Field(None, ge=0)


class ItemResponse(ItemBase, EntityResponse):
    """Schema for Item responses."""
    pass


# Information schemas
class InformationBase(BaseModel):
    """Base schema for Information entities."""
    title: str = Field(..., min_length=1, max_length=255)
    content: str = Field(..., min_length=1)
    info_type: InformationType = Field(default=InformationType.CLUE)
    source_type: Optional[SourceType] = None
    is_player_visible: bool = Field(default=False)
    discovery_method: Optional[str] = None
    importance_level: int = Field(default=1, ge=1, le=5)

    @field_validator('importance_level')
    @classmethod
    def validate_importance_level(cls, v):
        if not 1 <= v <= 5:
            raise ValueError('Importance level must be between 1 and 5')
        return v


class InformationCreate(InformationBase):
    """Schema for creating Information."""
    pass


class InformationUpdate(BaseModel):
    """Schema for updating Information."""
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    content: Optional[str] = Field(None, min_length=1)
    info_type: Optional[InformationType] = None
    source_type: Optional[SourceType] = None
    is_player_visible: Optional[bool] = None
    discovery_method: Optional[str] = None
    importance_level: Optional[int] = Field(None, ge=1, le=5)


class InformationResponse(InformationBase, EntityTimestamps):
    """Schema for Information responses."""
    id: UUID
    workspace_id: UUID


# Entity Relationship schemas
class EntityRelationshipBase(BaseModel):
    """Base schema for EntityRelationship entities."""
    from_entity_type: EntityType
    from_entity_id: UUID
    to_entity_type: EntityType
    to_entity_id: UUID
    relationship_type: str = Field(..., min_length=1, max_length=100)

    @field_validator('relationship_type')
    @classmethod
    def validate_relationship_type(cls, v):
        if not v or len(v.strip()) == 0:
            raise ValueError('Relationship type is required')
        return v.strip()


class EntityRelationshipCreate(EntityRelationshipBase):
    """Schema for creating an EntityRelationship."""
    pass


class EntityRelationshipResponse(EntityRelationshipBase):
    """Schema for EntityRelationship responses."""
    id: UUID
    workspace_id: UUID
    created_at: datetime


# Common response schemas
class EntityListResponse(BaseModel):
    """Schema for paginated entity list responses."""
    items: List[Any]  # Will be typed specifically in each router
    total: int
    limit: int
    offset: int
    has_more: bool


class SearchResult(BaseModel):
    """Schema for search results across entity types."""
    entity_type: EntityType
    entity_id: UUID
    title: str
    snippet: str
    relevance_score: Optional[float] = None


class SearchResponse(BaseModel):
    """Schema for search responses."""
    results: List[SearchResult]
    total: int
    query: str
    limit: int
    offset: int


# Validation schemas for common filtering
class EntityFilter(BaseModel):
    """Common filtering parameters for entities."""
    search: Optional[str] = Field(None, max_length=255)
    limit: int = Field(50, ge=1, le=100)
    offset: int = Field(0, ge=0)
    order_by: Optional[str] = Field(None, pattern=r'^(name|created_at|updated_at)$')
    order_dir: Optional[str] = Field('asc', pattern=r'^(asc|desc)$')


class CharacterFilter(EntityFilter):
    """Filtering parameters specific to Characters."""
    character_type: Optional[CharacterType] = None


class LocationFilter(EntityFilter):
    """Filtering parameters specific to Locations."""
    location_type: Optional[LocationType] = None
    parent_location_id: Optional[UUID] = None


class SessionFilter(EntityFilter):
    """Filtering parameters specific to Sessions."""
    status: Optional[SessionStatus] = None
    session_date_from: Optional[date] = None
    session_date_to: Optional[date] = None
    
    # Override order_by to allow session-specific fields
    order_by: Optional[str] = Field(None, pattern=r'^(title|created_at|updated_at|session_date)$')


class JournalEntryFilter(EntityFilter):
    """Filtering parameters specific to Journal Entries."""
    entry_type: Optional[JournalEntryType] = None
    entry_date_from: Optional[date] = None
    entry_date_to: Optional[date] = None
    is_major_event: Optional[bool] = None
    order_by: Optional[str] = Field(None, pattern=r'^(title|created_at|updated_at|entry_date)$')


class ItemFilter(EntityFilter):
    """Filtering parameters specific to Items."""
    item_type: Optional[ItemType] = None
    rarity: Optional[ItemRarity] = None
    min_value: Optional[int] = Field(None, ge=0)
    max_value: Optional[int] = Field(None, ge=0)


class InformationFilter(EntityFilter):
    """Filtering parameters specific to Information."""
    info_type: Optional[InformationType] = None
    source_type: Optional[SourceType] = None
    is_player_visible: Optional[bool] = None
    importance_level: Optional[int] = Field(None, ge=1, le=5)
    player_visible_only: bool = Field(False)  # For player portal


# List response schemas
class CharacterListResponse(BaseModel):
    """Response schema for paginated character lists."""
    characters: List[CharacterResponse]
    total: int
    page: int
    size: int


class LocationListResponse(BaseModel):
    """Response schema for paginated location lists."""
    locations: List[LocationResponse]
    total: int
    page: int
    size: int


class SessionListResponse(BaseModel):
    """Response schema for paginated session lists."""
    sessions: List[SessionResponse]
    total: int
    page: int
    size: int


class JournalEntryListResponse(BaseModel):
    """Response schema for paginated journal entry lists."""
    journal_entries: List[JournalEntryResponse]
    total: int
    page: int
    size: int


class ItemListResponse(BaseModel):
    """Response schema for paginated item lists."""
    items: List[ItemResponse]
    total: int
    page: int
    size: int


class InformationListResponse(BaseModel):
    """Response schema for paginated information lists."""
    information: List[InformationResponse]
    total: int
    page: int
    size: int


class EntityRelationshipListResponse(BaseModel):
    """Response schema for paginated entity relationship lists."""
    relationships: List[EntityRelationshipResponse]
    total: int
    page: int
    size: int


# Additional relationship schemas
class EntityRelationshipFilter(BaseModel):
    """Filtering parameters for relationships."""
    relationship_type: Optional[str] = None
    from_entity_type: Optional[EntityType] = None
    to_entity_type: Optional[EntityType] = None
    from_entity_id: Optional[UUID] = None
    to_entity_id: Optional[UUID] = None
    limit: int = Field(100, ge=1, le=500)
    offset: int = Field(0, ge=0)


class RelationshipTypeCount(BaseModel):
    """Schema for relationship type usage statistics."""
    relationship_type: str
    count: int


class EntityNetworkResponse(BaseModel):
    """Schema for entity network responses."""
    entities: Dict[str, Dict[str, Any]]
    relationships: List[Dict[str, Any]]


class RelationshipPathResponse(BaseModel):
    """Schema for relationship path responses."""
    path: List[EntityRelationshipResponse]
    length: int
    found: bool


class BidirectionalRelationship(BaseModel):
    """Schema for bidirectional relationship data."""
    entity_pair: tuple
    relationships: List[EntityRelationshipResponse]
    count: int


class EntityRelationshipSummary(BaseModel):
    """Schema for entity relationship summary."""
    total_relationships: int
    by_type: Dict[str, int]
    incoming_count: int
    outgoing_count: int
    incoming: List[EntityRelationshipResponse]
    outgoing: List[EntityRelationshipResponse]


class RelationshipStats(BaseModel):
    """Schema for workspace relationship statistics."""
    total_relationships: int
    by_relationship_type: Dict[str, int]
    by_entity_combination: Dict[str, int]
    most_common_types: List[RelationshipTypeCount]


class RelationshipDuplicateRequest(BaseModel):
    """Schema for relationship duplication requests."""
    source_entity_type: EntityType
    source_entity_id: UUID
    target_entity_type: EntityType
    target_entity_id: UUID
    relationship_types: Optional[List[str]] = None


class BulkDeleteRequest(BaseModel):
    """Schema for bulk relationship deletion."""
    relationship_ids: List[UUID] = Field(..., min_length=1, max_length=100)