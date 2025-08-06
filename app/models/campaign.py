from sqlmodel import SQLModel, Field, Relationship, Column
from sqlalchemy import JSON, Text, UniqueConstraint
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone, date
from uuid import UUID, uuid4
from pydantic import field_validator
from enum import Enum
from decimal import Decimal


class CharacterType(str, Enum):
    """Types of characters in RPG campaigns."""
    NPC = "npc"
    PC = "pc" 
    MONSTER = "monster"


class LocationType(str, Enum):
    """Types of locations in RPG campaigns."""
    CITY = "city"
    DUNGEON = "dungeon"
    REGION = "region"
    BUILDING = "building"


class SessionStatus(str, Enum):
    """Status of RPG sessions."""
    PLANNED = "planned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class JournalEntryType(str, Enum):
    """Types of journal entries."""
    GENERAL = "general"
    WORLD_EVENT = "world_event"
    CAMPAIGN_NOTE = "campaign_note"


class ItemType(str, Enum):
    """Types of items in RPG campaigns."""
    WEAPON = "weapon"
    ARMOR = "armor"
    CONSUMABLE = "consumable"
    TREASURE = "treasure"
    MUNDANE = "mundane"


class ItemRarity(str, Enum):
    """Rarity levels for items."""
    COMMON = "common"
    UNCOMMON = "uncommon"
    RARE = "rare"
    VERY_RARE = "very_rare"
    LEGENDARY = "legendary"
    ARTIFACT = "artifact"


class InformationType(str, Enum):
    """Types of information pieces."""
    CLUE = "clue"
    RUMOR = "rumor"
    SECRET = "secret"
    LORE = "lore"
    FACT = "fact"


class SourceType(str, Enum):
    """Sources of information."""
    NPC = "npc"
    DOCUMENT = "document"
    OBSERVATION = "observation"
    INVESTIGATION = "investigation"


class EntityType(str, Enum):
    """Types of entities that can have relationships."""
    CHARACTER = "character"
    LOCATION = "location"
    SESSION = "session"
    JOURNAL = "journal"
    ITEM = "item"
    INFORMATION = "information"


class CommonRelationshipTypes:
    """Common relationship types used across the system."""
    
    # Character relationships
    LIVES_IN = "lives_in"
    VISITS = "visits"
    OWNS = "owns"
    KNOWS = "knows"
    ALLY_OF = "ally_of"
    ENEMY_OF = "enemy_of"
    MEMBER_OF = "member_of"
    PARENT_OF = "parent_of"
    CHILD_OF = "child_of"
    SIBLING_OF = "sibling_of"
    MARRIED_TO = "married_to"
    WORKS_FOR = "works_for"
    TEACHES = "teaches"
    STUDENT_OF = "student_of"
    
    # Location relationships
    LOCATED_IN = "located_in"
    CONTAINS = "contains"
    CONNECTED_TO = "connected_to"
    NEAR = "near"
    PART_OF = "part_of"
    BORDERS = "borders"
    OVERLOOKS = "overlooks"
    
    # Session relationships
    APPEARS_IN = "appears_in"
    SETTING_FOR = "setting_for"
    FEATURES = "features"
    DISCOVERED_IN = "discovered_in"
    OCCURRED_IN = "occurred_in"
    
    # Journal relationships
    MENTIONED_IN = "mentioned_in"
    DESCRIBED_IN = "described_in"
    RECORDED_IN = "recorded_in"
    CHRONICLES = "chronicles"
    
    # Item relationships
    FOUND_IN = "found_in"
    CREATED_BY = "created_by"
    BELONGS_TO = "belongs_to"
    POWERED_BY = "powered_by"
    MADE_FROM = "made_from"
    ENCHANTED_BY = "enchanted_by"
    
    # Information relationships
    REVEALS = "reveals"
    LEADS_TO = "leads_to"
    CONTRADICTS = "contradicts"
    SUPPORTS = "supports"
    SOURCE_OF = "source_of"
    RELATED_TO = "related_to"
    
    # Generic relationships
    ASSOCIATED_WITH = "associated_with"
    INFLUENCED_BY = "influenced_by"
    CAUSES = "causes"
    PREVENTS = "prevents"
    DEPENDS_ON = "depends_on"
    
    @classmethod
    def get_all_types(cls) -> List[str]:
        """Get all common relationship types."""
        return [
            getattr(cls, attr) for attr in dir(cls)
            if not attr.startswith('_') and not callable(getattr(cls, attr))
            and isinstance(getattr(cls, attr), str)
        ]
    
    @classmethod
    def get_character_types(cls) -> List[str]:
        """Get relationship types commonly used with characters."""
        return [
            cls.LIVES_IN, cls.VISITS, cls.OWNS, cls.KNOWS, cls.ALLY_OF,
            cls.ENEMY_OF, cls.MEMBER_OF, cls.PARENT_OF, cls.CHILD_OF,
            cls.SIBLING_OF, cls.MARRIED_TO, cls.WORKS_FOR, cls.TEACHES,
            cls.STUDENT_OF, cls.APPEARS_IN
        ]
    
    @classmethod
    def get_location_types(cls) -> List[str]:
        """Get relationship types commonly used with locations."""
        return [
            cls.LOCATED_IN, cls.CONTAINS, cls.CONNECTED_TO, cls.NEAR,
            cls.PART_OF, cls.BORDERS, cls.OVERLOOKS, cls.SETTING_FOR
        ]
    
    @classmethod
    def get_bidirectional_types(cls) -> List[str]:
        """Get relationship types that are typically bidirectional."""
        return [
            cls.KNOWS, cls.ALLY_OF, cls.ENEMY_OF, cls.SIBLING_OF,
            cls.MARRIED_TO, cls.CONNECTED_TO, cls.NEAR, cls.BORDERS
        ]
    
    @classmethod
    def get_hierarchical_types(cls) -> List[str]:
        """Get relationship types that represent hierarchical relationships."""
        return [
            cls.PARENT_OF, cls.CHILD_OF, cls.PART_OF, cls.CONTAINS,
            cls.LOCATED_IN, cls.MEMBER_OF, cls.WORKS_FOR, cls.TEACHES,
            cls.STUDENT_OF
        ]


class Character(SQLModel, table=True):
    """Character entities (NPCs, PCs, monsters) in RPG campaigns."""
    
    __tablename__ = "characters"
    
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)
    workspace_id: UUID = Field(foreign_key="workspaces.id", ondelete="CASCADE")
    name: str = Field(max_length=255)
    description: Optional[str] = Field(default=None, sa_column=Column(Text))
    character_type: CharacterType
    attributes: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSON),
        description="Flexible stats, abilities, etc."
    )
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    deleted_at: Optional[datetime] = Field(default=None)
    
    @field_validator('name')
    @classmethod
    def validate_name(cls, v: str) -> str:
        if not v or len(v.strip()) == 0:
            raise ValueError('Character name is required')
        if len(v.strip()) > 255:
            raise ValueError('Character name must be 255 characters or less')
        return v.strip()


class Location(SQLModel, table=True):
    """Location entities (cities, dungeons, regions, buildings) in RPG campaigns."""
    
    __tablename__ = "locations"
    
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)
    workspace_id: UUID = Field(foreign_key="workspaces.id", ondelete="CASCADE")
    name: str = Field(max_length=255)
    description: Optional[str] = Field(default=None, sa_column=Column(Text))
    location_type: LocationType
    parent_location_id: Optional[UUID] = Field(
        default=None, 
        foreign_key="locations.id", 
        ondelete="SET NULL"
    )
    attributes: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSON),
        description="Maps, population, etc."
    )
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    deleted_at: Optional[datetime] = Field(default=None)
    
    @field_validator('name')
    @classmethod
    def validate_name(cls, v: str) -> str:
        if not v or len(v.strip()) == 0:
            raise ValueError('Location name is required')
        if len(v.strip()) > 255:
            raise ValueError('Location name must be 255 characters or less')
        return v.strip()


class Session(SQLModel, table=True):
    """Session entities (game sessions) in RPG campaigns."""
    
    __tablename__ = "sessions"
    
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)
    workspace_id: UUID = Field(foreign_key="workspaces.id", ondelete="CASCADE")
    title: str = Field(max_length=255)
    description: Optional[str] = Field(default=None, sa_column=Column(Text))
    session_date: Optional[date] = Field(default=None)
    status: SessionStatus = Field(default=SessionStatus.PLANNED)
    agenda: Optional[str] = Field(default=None, sa_column=Column(Text))
    notes: Optional[str] = Field(default=None, sa_column=Column(Text))
    summary: Optional[str] = Field(default=None, sa_column=Column(Text))
    session_number: Optional[int] = Field(default=None)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    deleted_at: Optional[datetime] = Field(default=None)
    
    @field_validator('title')
    @classmethod
    def validate_title(cls, v: str) -> str:
        if not v or len(v.strip()) == 0:
            raise ValueError('Session title is required')
        if len(v.strip()) > 255:
            raise ValueError('Session title must be 255 characters or less')
        return v.strip()


class JournalEntry(SQLModel, table=True):
    """Journal entries for campaign logs and world events."""
    
    __tablename__ = "journal_entries"
    
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)
    workspace_id: UUID = Field(foreign_key="workspaces.id", ondelete="CASCADE")
    title: str = Field(max_length=255)
    content: str = Field(sa_column=Column(Text))
    entry_type: JournalEntryType = Field(default=JournalEntryType.GENERAL)
    entry_date: date = Field(default_factory=date.today)
    is_major_event: bool = Field(default=False)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    deleted_at: Optional[datetime] = Field(default=None)
    
    @field_validator('title')
    @classmethod
    def validate_title(cls, v: str) -> str:
        if not v or len(v.strip()) == 0:
            raise ValueError('Journal entry title is required')
        if len(v.strip()) > 255:
            raise ValueError('Journal entry title must be 255 characters or less')
        return v.strip()
    
    @field_validator('content')
    @classmethod
    def validate_content(cls, v: str) -> str:
        if not v or len(v.strip()) == 0:
            raise ValueError('Journal entry content is required')
        return v.strip()


class Item(SQLModel, table=True):
    """Item entities (weapons, armor, treasures, etc.) in RPG campaigns."""
    
    __tablename__ = "items"
    
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)
    workspace_id: UUID = Field(foreign_key="workspaces.id", ondelete="CASCADE")
    name: str = Field(max_length=255)
    description: Optional[str] = Field(default=None, sa_column=Column(Text))
    item_type: ItemType
    rarity: ItemRarity = Field(default=ItemRarity.COMMON)
    properties: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSON),
        description="Stats, magical properties, etc."
    )
    value_gp: Optional[int] = Field(default=None, description="Value in gold pieces")
    weight_lbs: Optional[Decimal] = Field(default=None, description="Weight in pounds")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    deleted_at: Optional[datetime] = Field(default=None)
    
    @field_validator('name')
    @classmethod
    def validate_name(cls, v: str) -> str:
        if not v or len(v.strip()) == 0:
            raise ValueError('Item name is required')
        if len(v.strip()) > 255:
            raise ValueError('Item name must be 255 characters or less')
        return v.strip()


class Information(SQLModel, table=True):
    """Information pieces (clues, rumors, secrets) in RPG campaigns."""
    
    __tablename__ = "information"
    
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)
    workspace_id: UUID = Field(foreign_key="workspaces.id", ondelete="CASCADE")
    title: str = Field(max_length=255)
    content: str = Field(sa_column=Column(Text))
    info_type: InformationType = Field(default=InformationType.CLUE)
    source_type: Optional[SourceType] = Field(default=None)
    is_player_visible: bool = Field(default=False)
    discovery_method: Optional[str] = Field(
        default=None, 
        sa_column=Column(Text),
        description="How players can discover this"
    )
    importance_level: int = Field(default=1, ge=1, le=5, description="1-5 scale for importance")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    deleted_at: Optional[datetime] = Field(default=None)
    
    @field_validator('title')
    @classmethod
    def validate_title(cls, v: str) -> str:
        if not v or len(v.strip()) == 0:
            raise ValueError('Information title is required')
        if len(v.strip()) > 255:
            raise ValueError('Information title must be 255 characters or less')
        return v.strip()
    
    @field_validator('content')
    @classmethod
    def validate_content(cls, v: str) -> str:
        if not v or len(v.strip()) == 0:
            raise ValueError('Information content is required')
        return v.strip()


class EntityRelationship(SQLModel, table=True):
    """Relationships between campaign entities."""
    
    __tablename__ = "entity_relationships"
    __table_args__ = (
        UniqueConstraint(
            'from_entity_type', 'from_entity_id', 'to_entity_type', 'to_entity_id', 
            'relationship_type', name='unique_entity_relationship'
        ),
    )
    
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)
    workspace_id: UUID = Field(foreign_key="workspaces.id", ondelete="CASCADE")
    from_entity_type: EntityType
    from_entity_id: UUID
    to_entity_type: EntityType
    to_entity_id: UUID
    relationship_type: str = Field(
        max_length=100,
        description="Type like 'lives_in', 'appears_in', 'owns', 'knows', etc."
    )
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    @field_validator('relationship_type')
    @classmethod
    def validate_relationship_type(cls, v: str) -> str:
        if not v or len(v.strip()) == 0:
            raise ValueError('Relationship type is required')
        if len(v.strip()) > 100:
            raise ValueError('Relationship type must be 100 characters or less')
        return v.strip()


# Import statements to avoid circular imports will be handled in __init__.py