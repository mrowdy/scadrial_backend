from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import datetime, timezone, date
import json
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select, or_, and_, func
from fastapi import HTTPException, status

from app.models.campaign import (
    Character, Location, Session, JournalEntry, Item, Information, EntityRelationship,
    CharacterType, LocationType, SessionStatus, JournalEntryType, ItemType, ItemRarity, 
    InformationType, SourceType, EntityType
)
from app.api.schemas_dir.campaign import (
    CharacterCreate, CharacterUpdate, CharacterFilter,
    LocationCreate, LocationUpdate, LocationFilter,
    SessionCreate, SessionUpdate, SessionFilter,
    JournalEntryCreate, JournalEntryUpdate, JournalEntryFilter,
    ItemCreate, ItemUpdate, ItemFilter,
    InformationCreate, InformationUpdate, InformationFilter,
    EntityRelationshipCreate
)
from app.api.controllers.entity import EntityController
from app.core.dependencies import WorkspaceAccess


class CharacterController(EntityController[Character, CharacterCreate, CharacterUpdate, CharacterFilter]):
    """Controller for Character entities with character-specific logic."""
    
    def __init__(self, db: AsyncSession = None, workspace_id: UUID = None):
        super().__init__(Character, db, workspace_id)
    
    async def _apply_filters(self, query, filters: CharacterFilter):
        """Apply character-specific filters."""
        if filters.character_type:
            query = query.where(Character.character_type == filters.character_type)
        return query
    
    async def validate_character_data(
        self, 
        character_data: CharacterCreate, 
        db: AsyncSession = None,
        workspace_id: UUID = None
    ) -> None:
        """Validate character-specific business rules."""
        # Use provided parameters or instance variables
        session = db or self.db
        ws_id = workspace_id or self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        # Validate character type is provided
        if not character_data.character_type:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Character type is required"
            )
        
        # Check for duplicate names within the same workspace and character type
        stmt = select(Character).where(
            and_(
                Character.workspace_id == ws_id,
                Character.name == character_data.name,
                Character.character_type == character_data.character_type,
                Character.deleted_at.is_(None)
            )
        )
        
        result = await session.execute(stmt)
        existing = result.scalar_one_or_none()
        
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"A {character_data.character_type.value} named '{character_data.name}' already exists in this workspace"
            )
    
    # Override parent create method to include validation
    async def create(
        self,
        db: AsyncSession,
        obj_in: CharacterCreate,
        workspace_access: WorkspaceAccess
    ) -> Character:
        """Create a character with validation using new EntityController pattern."""
        # Validate character data first
        await self.validate_character_data(obj_in, db, workspace_access.workspace_id)
        
        # Use parent create method
        return await super().create(db, obj_in, workspace_access)
    
    # Legacy create method for backward compatibility
    async def create_legacy(self, entity_data: CharacterCreate) -> Character:
        """Create a character with validation (legacy method)."""
        if not self.db or not self.workspace_id:
            raise ValueError("Controller must be initialized with db and workspace_id for legacy methods")
            
        await self.validate_character_data(entity_data)
        
        # Create character with workspace scoping
        character_dict = entity_data.model_dump()
        character_dict["workspace_id"] = self.workspace_id
        character_dict["created_at"] = datetime.now(timezone.utc)
        character_dict["updated_at"] = datetime.now(timezone.utc)
        
        character = Character(**character_dict)
        self.db.add(character)
        await self.db.commit()
        await self.db.refresh(character)
        
        return character
    
    async def get_by_type(
        self, 
        character_type: str,
        db: AsyncSession = None,
        workspace_id: UUID = None
    ) -> List[Character]:
        """Get all characters of a specific type."""
        from app.models.campaign import CharacterType
        
        # Use provided parameters or instance variables
        session = db or self.db
        ws_id = workspace_id or self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        # Validate character type
        try:
            char_type = CharacterType(character_type)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid character type: {character_type}"
            )
        
        stmt = select(Character).where(
            and_(
                Character.workspace_id == ws_id,
                Character.character_type == char_type,
                Character.deleted_at.is_(None)
            )
        ).order_by(Character.name)
        
        result = await session.execute(stmt)
        return result.scalars().all()
    
    async def search_by_attributes(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        attribute_filters: Dict[str, Any]
    ) -> List[Character]:
        """Search characters by attributes using JSON operations."""
        query = select(Character).where(
            Character.workspace_id == workspace_access.workspace_id,
            Character.deleted_at.is_(None)
        )
        
        # Add JSON attribute filters
        for key, value in attribute_filters.items():
            # Use JSON path operations for SQLite/PostgreSQL compatibility
            query = query.where(
                Character.attributes[key].as_string() == str(value)
            )
        
        query = query.order_by(Character.name)
        result = await db.execute(query)
        return result.scalars().all()
    
    async def get_character_stats(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess
    ) -> Dict[str, Any]:
        """Get character statistics for the workspace."""
        # Total count by type
        type_counts = {}
        for char_type in CharacterType:
            count_query = select(func.count()).where(
                Character.workspace_id == workspace_access.workspace_id,
                Character.character_type == char_type,
                Character.deleted_at.is_(None)
            )
            result = await db.execute(count_query)
            type_counts[char_type.value] = result.scalar()
        
        # Total count
        total_query = select(func.count()).where(
            Character.workspace_id == workspace_access.workspace_id,
            Character.deleted_at.is_(None)
        )
        total_result = await db.execute(total_query)
        total_count = total_result.scalar()
        
        return {
            "total_characters": total_count,
            "by_type": type_counts,
            "most_recent": await self._get_most_recent_character(db, workspace_access)
        }
    
    async def _get_most_recent_character(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess
    ) -> Optional[Dict[str, Any]]:
        """Get the most recently created character."""
        query = select(Character).where(
            Character.workspace_id == workspace_access.workspace_id,
            Character.deleted_at.is_(None)
        ).order_by(Character.created_at.desc()).limit(1)
        
        result = await db.execute(query)
        character = result.scalar_one_or_none()
        
        if character:
            return {
                "id": str(character.id),
                "name": character.name,
                "character_type": character.character_type.value,
                "created_at": character.created_at.isoformat()
            }
        return None


class LocationController(EntityController[Location, LocationCreate, LocationUpdate, LocationFilter]):
    """Controller for Location entities with hierarchical location logic."""
    
    def __init__(self, db: AsyncSession = None, workspace_id: UUID = None):
        super().__init__(Location, db, workspace_id)
    
    async def _apply_filters(self, query, filters: LocationFilter):
        """Apply location-specific filters."""
        if filters.location_type:
            query = query.where(Location.location_type == filters.location_type)
        if filters.parent_location_id:
            query = query.where(Location.parent_location_id == filters.parent_location_id)
        return query
    
    async def validate_parent_exists(
        self, 
        parent_id: UUID, 
        db: AsyncSession, 
        workspace_access: WorkspaceAccess
    ) -> Location:
        """Validate that parent location exists in the workspace."""
        parent_query = select(Location).where(
            Location.id == parent_id,
            Location.workspace_id == workspace_access.workspace_id,
            Location.deleted_at.is_(None)
        )
        result = await db.execute(parent_query)
        parent = result.scalar_one_or_none()
        
        if not parent:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Parent location not found in this workspace"
            )
        return parent
    
    async def validate_parent_relationship(
        self, 
        location_id: UUID, 
        parent_id: UUID,
        db: AsyncSession,
        workspace_access: WorkspaceAccess
    ) -> None:
        """Validate that setting parent_id won't create a circular reference."""
        # Can't be parent of itself
        if location_id == parent_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A location cannot be its own parent"
            )
        
        # Check if the proposed parent is actually a descendant
        current_parent = parent_id
        max_depth = 10  # Prevent infinite loops
        depth = 0
        
        while current_parent and depth < max_depth:
            if current_parent == location_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot create circular parent-child relationship"
                )
            
            # Get the parent's parent
            query = select(Location.parent_location_id).where(
                Location.id == current_parent,
                Location.workspace_id == workspace_access.workspace_id,
                Location.deleted_at.is_(None)
            )
            result = await db.execute(query)
            current_parent = result.scalar_one_or_none()
            depth += 1
    
    # Override parent create method to include parent validation
    async def create(
        self,
        db: AsyncSession,
        obj_in: LocationCreate,
        workspace_access: WorkspaceAccess
    ) -> Location:
        """Create a location with parent validation using new EntityController pattern."""
        # Validate parent relationship if parent is specified
        if obj_in.parent_location_id:
            await self.validate_parent_exists(obj_in.parent_location_id, db, workspace_access)
            # For updates, we also need to check for circular references
            # But for creation, location doesn't exist yet, so no need to check
        
        # Use parent create method
        return await super().create(db, obj_in, workspace_access)
    
    # Override parent update method to include parent validation
    async def update(
        self,
        db: AsyncSession,
        entity_id: UUID,
        obj_in: LocationUpdate,
        workspace_access: WorkspaceAccess
    ) -> Location:
        """Update a location with parent validation."""
        # If updating parent_location_id, validate the relationship
        if obj_in.parent_location_id is not None:
            if obj_in.parent_location_id:  # Not None and not empty
                await self.validate_parent_exists(obj_in.parent_location_id, db, workspace_access)
                await self.validate_parent_relationship(
                    entity_id, obj_in.parent_location_id, db, workspace_access
                )
        
        # Use parent update method
        return await super().update(db, entity_id, obj_in, workspace_access)
    
    async def get_children(
        self, 
        db: AsyncSession,
        parent_id: UUID, 
        workspace_access: WorkspaceAccess,
        include_deleted: bool = False
    ) -> List[Location]:
        """Get child locations for a parent location."""
        query = select(Location).where(
            Location.parent_location_id == parent_id,
            Location.workspace_id == workspace_access.workspace_id
        )
        
        if not include_deleted:
            query = query.where(Location.deleted_at.is_(None))
        
        query = query.order_by(Location.name)
        result = await db.execute(query)
        return result.scalars().all()
    
    async def get_ancestors(
        self,
        db: AsyncSession,
        location_id: UUID,
        workspace_access: WorkspaceAccess
    ) -> List[Location]:
        """Get the ancestry path (parent, grandparent, etc.) for a location."""
        ancestors = []
        current_id = location_id
        max_depth = 10  # Prevent infinite loops
        depth = 0
        
        while current_id and depth < max_depth:
            # Get current location's parent
            query = select(Location).where(
                Location.id == current_id,
                Location.workspace_id == workspace_access.workspace_id,
                Location.deleted_at.is_(None)
            )
            result = await db.execute(query)
            current_location = result.scalar_one_or_none()
            
            if not current_location or not current_location.parent_location_id:
                break
            
            # Get the parent location
            parent_query = select(Location).where(
                Location.id == current_location.parent_location_id,
                Location.workspace_id == workspace_access.workspace_id,
                Location.deleted_at.is_(None)
            )
            parent_result = await db.execute(parent_query)
            parent = parent_result.scalar_one_or_none()
            
            if parent:
                ancestors.append(parent)
                current_id = parent.id
            else:
                break
            
            depth += 1
        
        return ancestors
    
    async def get_location_tree(
        self,
        db: AsyncSession,
        root_id: UUID,
        workspace_access: WorkspaceAccess,
        max_depth: int = 5
    ) -> Dict[str, Any]:
        """Get hierarchical tree structure starting from a root location."""
        root_location = await self.get_required(db, root_id, workspace_access)
        
        async def build_tree(location: Location, current_depth: int) -> Dict[str, Any]:
            tree_node = {
                "id": str(location.id),
                "name": location.name,
                "description": location.description,
                "location_type": location.location_type.value,
                "attributes": location.attributes,
                "children": []
            }
            
            if current_depth < max_depth:
                children = await self.get_children(db, location.id, workspace_access)
                for child in children:
                    child_tree = await build_tree(child, current_depth + 1)
                    tree_node["children"].append(child_tree)
            
            return tree_node
        
        return await build_tree(root_location, 0)
    
    async def get_root_locations(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        location_type: Optional[LocationType] = None
    ) -> List[Location]:
        """Get locations that have no parent (root locations)."""
        query = select(Location).where(
            Location.workspace_id == workspace_access.workspace_id,
            Location.parent_location_id.is_(None),
            Location.deleted_at.is_(None)
        )
        
        if location_type:
            query = query.where(Location.location_type == location_type)
        
        query = query.order_by(Location.name)
        result = await db.execute(query)
        return result.scalars().all()
    
    async def get_location_path(
        self,
        db: AsyncSession,
        location_id: UUID,
        workspace_access: WorkspaceAccess
    ) -> List[str]:
        """Get the full path to a location (e.g., ['Kingdom', 'Capital City', 'Royal Palace'])."""
        ancestors = await self.get_ancestors(db, location_id, workspace_access)
        current_location = await self.get_required(db, location_id, workspace_access)
        
        # Build path from root to current location
        path = [ancestor.name for ancestor in reversed(ancestors)]
        path.append(current_location.name)
        
        return path
    
    async def move_location(
        self,
        db: AsyncSession,
        location_id: UUID,
        new_parent_id: Optional[UUID],
        workspace_access: WorkspaceAccess
    ) -> Location:
        """Move a location to a new parent (or make it a root location if new_parent_id is None)."""
        # Validate new parent if specified
        if new_parent_id:
            await self.validate_parent_exists(new_parent_id, db, workspace_access)
            await self.validate_parent_relationship(location_id, new_parent_id, db, workspace_access)
        
        # Update the location's parent
        update_data = LocationUpdate(parent_location_id=new_parent_id)
        return await self.update(db, location_id, update_data, workspace_access)
    
    async def search_by_attributes(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        attribute_filters: Dict[str, Any]
    ) -> List[Location]:
        """Search locations by attributes using JSON operations."""
        query = select(Location).where(
            Location.workspace_id == workspace_access.workspace_id,
            Location.deleted_at.is_(None)
        )
        
        # Add JSON attribute filters
        for key, value in attribute_filters.items():
            # Use JSON path operations for SQLite/PostgreSQL compatibility
            query = query.where(
                Location.attributes[key].as_string() == str(value)
            )
        
        query = query.order_by(Location.name)
        result = await db.execute(query)
        return result.scalars().all()
    
    async def get_location_stats(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess
    ) -> Dict[str, Any]:
        """Get location statistics for the workspace."""
        # Total count by type
        type_counts = {}
        for loc_type in LocationType:
            count_query = select(func.count()).where(
                Location.workspace_id == workspace_access.workspace_id,
                Location.location_type == loc_type,
                Location.deleted_at.is_(None)
            )
            result = await db.execute(count_query)
            type_counts[loc_type.value] = result.scalar()
        
        # Total count
        total_query = select(func.count()).where(
            Location.workspace_id == workspace_access.workspace_id,
            Location.deleted_at.is_(None)
        )
        total_result = await db.execute(total_query)
        total_count = total_result.scalar()
        
        # Count of root locations (no parent)
        root_query = select(func.count()).where(
            Location.workspace_id == workspace_access.workspace_id,
            Location.parent_location_id.is_(None),
            Location.deleted_at.is_(None)
        )
        root_result = await db.execute(root_query)
        root_count = root_result.scalar()
        
        return {
            "total_locations": total_count,
            "by_type": type_counts,
            "root_locations": root_count,
            "most_recent": await self._get_most_recent_location(db, workspace_access)
        }
    
    async def _get_most_recent_location(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess
    ) -> Optional[Dict[str, Any]]:
        """Get the most recently created location."""
        query = select(Location).where(
            Location.workspace_id == workspace_access.workspace_id,
            Location.deleted_at.is_(None)
        ).order_by(Location.created_at.desc()).limit(1)
        
        result = await db.execute(query)
        location = result.scalar_one_or_none()
        
        if location:
            return {
                "id": str(location.id),
                "name": location.name,
                "location_type": location.location_type.value,
                "created_at": location.created_at.isoformat()
            }
        return None
    
    # Legacy methods for backward compatibility
    async def create_legacy(self, entity_data: LocationCreate) -> Location:
        """Create a location with parent validation (legacy method)."""
        if not self.db or not self.workspace_id:
            raise ValueError("Controller must be initialized with db and workspace_id for legacy methods")
            
        # Validate parent relationship if parent is specified
        if entity_data.parent_location_id:
            # First verify parent exists in the workspace
            parent_query = select(Location).where(
                Location.id == entity_data.parent_location_id,
                Location.workspace_id == self.workspace_id,
                Location.deleted_at.is_(None)
            )
            parent_result = await self.db.execute(parent_query)
            parent = parent_result.scalar_one_or_none()
            
            if not parent:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Parent location not found in this workspace"
                )
        
        # Create location with workspace scoping
        location_dict = entity_data.model_dump()
        location_dict["workspace_id"] = self.workspace_id
        location_dict["created_at"] = datetime.now(timezone.utc)
        location_dict["updated_at"] = datetime.now(timezone.utc)
        
        location = Location(**location_dict)
        self.db.add(location)
        await self.db.commit()
        await self.db.refresh(location)
        
        return location
    
    async def get_children_legacy(self, parent_id: UUID) -> List[Location]:
        """Get child locations for a parent location (legacy method)."""
        if not self.db or not self.workspace_id:
            raise ValueError("Controller must be initialized with db and workspace_id for legacy methods")
            
        query = select(Location).where(
            Location.parent_location_id == parent_id,
            Location.workspace_id == self.workspace_id,
            Location.deleted_at.is_(None)
        ).order_by(Location.name)
        result = await self.db.execute(query)
        return result.scalars().all()
    
    async def get_by_type(
        self, 
        location_type: str,
        db: AsyncSession = None,
        workspace_id: UUID = None
    ) -> List[Location]:
        """Get all locations of a specific type."""
        # Use provided parameters or instance variables
        session = db or self.db
        ws_id = workspace_id or self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        # Validate location type
        try:
            loc_type = LocationType(location_type)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid location type: {location_type}"
            )
        
        stmt = select(Location).where(
            and_(
                Location.workspace_id == ws_id,
                Location.location_type == loc_type,
                Location.deleted_at.is_(None)
            )
        ).order_by(Location.name)
        
        result = await session.execute(stmt)
        return result.scalars().all()


class SessionController(EntityController[Session, SessionCreate, SessionUpdate, SessionFilter]):
    """Controller for Session entities with session-specific logic."""
    
    def __init__(self, db: AsyncSession = None, workspace_id: UUID = None):
        super().__init__(Session, db, workspace_id)
    
    async def _apply_filters(self, query, filters: SessionFilter):
        """Apply session-specific filters."""
        if filters.status:
            query = query.where(Session.status == filters.status)
        if filters.session_date_from:
            query = query.where(Session.session_date >= filters.session_date_from)
        if filters.session_date_to:
            query = query.where(Session.session_date <= filters.session_date_to)
        return query
    
    async def get_by_status(
        self, 
        session_status: str,
        db: AsyncSession = None,
        workspace_id: UUID = None
    ) -> List[Session]:
        """Get all sessions of a specific status."""
        from app.models.campaign import SessionStatus
        
        # Use provided parameters or instance variables
        session = db or self.db
        ws_id = workspace_id or self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        # Validate session status
        try:
            status_enum = SessionStatus(session_status)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid session status: {session_status}"
            )
        
        stmt = select(Session).where(
            and_(
                Session.workspace_id == ws_id,
                Session.status == status_enum,
                Session.deleted_at.is_(None)
            )
        ).order_by(Session.session_date.desc().nulls_last())
        
        result = await session.execute(stmt)
        return result.scalars().all()
    
    async def get_by_date_range(
        self, 
        start_date: date, 
        end_date: date,
        db: AsyncSession = None,
        workspace_id: UUID = None
    ) -> List[Session]:
        """Get sessions within a date range."""
        # Use provided parameters or instance variables
        session = db or self.db
        ws_id = workspace_id or self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        stmt = select(Session).where(
            and_(
                Session.workspace_id == ws_id,
                Session.session_date >= start_date,
                Session.session_date <= end_date,
                Session.deleted_at.is_(None)
            )
        ).order_by(Session.session_date)
        
        result = await session.execute(stmt)
        return result.scalars().all()
    
    async def get_upcoming_sessions(
        self,
        db: AsyncSession = None,
        workspace_id: UUID = None
    ) -> List[Session]:
        """Get sessions scheduled for today or later."""
        from datetime import date
        today = date.today()
        
        # Use provided parameters or instance variables
        session = db or self.db
        ws_id = workspace_id or self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        stmt = select(Session).where(
            and_(
                Session.workspace_id == ws_id,
                Session.session_date >= today,
                Session.deleted_at.is_(None)
            )
        ).order_by(Session.session_date)
        
        result = await session.execute(stmt)
        return result.scalars().all()
    
    async def get_ordered_by_number(
        self,
        db: AsyncSession = None,
        workspace_id: UUID = None
    ) -> List[Session]:
        """Get sessions ordered by session number."""
        # Use provided parameters or instance variables
        session = db or self.db
        ws_id = workspace_id or self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        stmt = select(Session).where(
            and_(
                Session.workspace_id == ws_id,
                Session.deleted_at.is_(None)
            )
        ).order_by(Session.session_number.nulls_last())
        
        result = await session.execute(stmt)
        return result.scalars().all()
    
    async def get_next_session_number(
        self,
        db: AsyncSession = None,
        workspace_id: UUID = None
    ) -> int:
        """Get the next available session number."""
        # Use provided parameters or instance variables
        session = db or self.db
        ws_id = workspace_id or self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        stmt = select(func.max(Session.session_number)).where(
            and_(
                Session.workspace_id == ws_id,
                Session.deleted_at.is_(None)
            )
        )
        
        result = await session.execute(stmt)
        max_number = result.scalar()
        
        return (max_number or 0) + 1
    
    async def get_session_stats(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess
    ) -> Dict[str, Any]:
        """Get session statistics for the workspace."""
        # Total count by status
        status_counts = {}
        for session_status in SessionStatus:
            count_query = select(func.count()).where(
                Session.workspace_id == workspace_access.workspace_id,
                Session.status == session_status,
                Session.deleted_at.is_(None)
            )
            result = await db.execute(count_query)
            status_counts[session_status.value] = result.scalar()
        
        # Total count
        total_query = select(func.count()).where(
            Session.workspace_id == workspace_access.workspace_id,
            Session.deleted_at.is_(None)
        )
        total_result = await db.execute(total_query)
        total_count = total_result.scalar()
        
        return {
            "total_sessions": total_count,
            "by_status": status_counts,
            "most_recent": await self._get_most_recent_session(db, workspace_access)
        }
    
    async def _get_most_recent_session(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess
    ) -> Optional[Dict[str, Any]]:
        """Get the most recently created session."""
        query = select(Session).where(
            Session.workspace_id == workspace_access.workspace_id,
            Session.deleted_at.is_(None)
        ).order_by(Session.created_at.desc()).limit(1)
        
        result = await db.execute(query)
        session = result.scalar_one_or_none()
        
        if session:
            return {
                "id": str(session.id),
                "title": session.title,
                "status": session.status.value,
                "created_at": session.created_at.isoformat()
            }
        return None
    
    # Legacy create method for backward compatibility
    async def create_legacy(self, entity_data: SessionCreate) -> Session:
        """Create a session with workspace scoping (legacy method)."""
        if not self.db or not self.workspace_id:
            raise ValueError("Controller must be initialized with db and workspace_id for legacy methods")
            
        # Create session with workspace scoping
        session_dict = entity_data.model_dump()
        session_dict["workspace_id"] = self.workspace_id
        session_dict["created_at"] = datetime.now(timezone.utc)
        session_dict["updated_at"] = datetime.now(timezone.utc)
        
        session = Session(**session_dict)
        self.db.add(session)
        await self.db.commit()
        await self.db.refresh(session)
        
        return session


class JournalController(EntityController[JournalEntry, JournalEntryCreate, JournalEntryUpdate, JournalEntryFilter]):
    """Controller for JournalEntry entities with journal-specific logic."""
    
    def __init__(self, db: AsyncSession = None, workspace_id: UUID = None):
        super().__init__(JournalEntry, db, workspace_id)
    
    async def _apply_filters(self, query, filters: JournalEntryFilter):
        """Apply journal-specific filters."""
        if filters.entry_type:
            query = query.where(JournalEntry.entry_type == filters.entry_type)
        if filters.entry_date_from:
            query = query.where(JournalEntry.entry_date >= filters.entry_date_from)
        if filters.entry_date_to:
            query = query.where(JournalEntry.entry_date <= filters.entry_date_to)
        if filters.is_major_event is not None:
            query = query.where(JournalEntry.is_major_event == filters.is_major_event)
        return query
    
    async def _apply_ordering(self, query, filters: JournalEntryFilter):
        """Apply ordering specific to journal entries."""
        if filters.order_by:
            if filters.order_by == 'entry_date':
                if filters.order_dir == 'desc':
                    query = query.order_by(JournalEntry.entry_date.desc(), JournalEntry.created_at.desc())
                else:
                    query = query.order_by(JournalEntry.entry_date.asc(), JournalEntry.created_at.asc())
            elif hasattr(JournalEntry, filters.order_by):
                order_field = getattr(JournalEntry, filters.order_by)
                if filters.order_dir == 'desc':
                    query = query.order_by(order_field.desc())
                else:
                    query = query.order_by(order_field.asc())
        else:
            # Default ordering by entry_date desc, then created_at desc for journals
            query = query.order_by(JournalEntry.entry_date.desc(), JournalEntry.created_at.desc())
        
        return query
    
    
    async def list_with_pagination(
        self,
        page: int = 1,
        size: int = 20,
        search: Optional[str] = None,
        filters: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """List journal entries with pagination and advanced filtering."""
        from app.api.schemas_dir.campaign import JournalEntryFilter
        
        offset = (page - 1) * size
        
        # Base query
        query = select(self.model).where(
            and_(
                self.model.workspace_id == self.workspace_id,
                self.model.deleted_at.is_(None)
            )
        )
        
        # Apply search if provided
        if search:
            search_term = f"%{search}%"
            query = query.where(
                or_(
                    JournalEntry.title.ilike(search_term),
                    JournalEntry.content.ilike(search_term)
                )
            )
        
        # Apply advanced filters using filter schema
        if filters:
            filter_obj = JournalEntryFilter(**filters)
            query = await self._apply_filters(query, filter_obj)
        
        # Get total count
        count_query = select(func.count()).select_from(
            query.subquery()
        )
        count_result = await self.db.execute(count_query)
        total = count_result.scalar()
        
        # Apply ordering (chronological by entry_date desc, then created_at desc)
        query = query.order_by(JournalEntry.entry_date.desc(), JournalEntry.created_at.desc())
        
        # Apply pagination
        query = query.offset(offset).limit(size)
        
        # Execute query
        result = await self.db.execute(query)
        items = result.scalars().all()
        
        return {
            "items": items,
            "total": total,
            "page": page,
            "size": size
        }
    
    async def get_timeline(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        limit: int = 50
    ) -> List[JournalEntry]:
        """Get journal entries in chronological order."""
        query = select(JournalEntry).where(
            JournalEntry.workspace_id == self.workspace_id,
            JournalEntry.deleted_at.is_(None)
        ).order_by(JournalEntry.entry_date.desc(), JournalEntry.created_at.desc()).limit(limit)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    async def mark_major_event(
        self,
        db: AsyncSession,
        entry_id: UUID,
        is_major: bool,
        workspace_access: WorkspaceAccess
    ) -> JournalEntry:
        """Mark or unmark a journal entry as a major event."""
        # Get entry using workspace_id to avoid lazy loading issues
        query = select(JournalEntry).where(
            JournalEntry.id == entry_id,
            JournalEntry.workspace_id == self.workspace_id,
            JournalEntry.deleted_at.is_(None)
        )
        result = await db.execute(query)
        entry = result.scalar_one_or_none()
        
        if not entry:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Journal entry not found"
            )
        
        entry.is_major_event = is_major
        entry.updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(entry)
        return entry
    
    # Override parent create method to include workspace scoping and use new pattern
    async def create(
        self,
        db: AsyncSession,
        obj_in: JournalEntryCreate,
        workspace_access: WorkspaceAccess
    ) -> JournalEntry:
        """Create a journal entry using new EntityController pattern."""
        # Use parent create method
        return await super().create(db, obj_in, workspace_access)
    
    # Legacy create method for backward compatibility
    async def create_legacy(self, entity_data: JournalEntryCreate) -> JournalEntry:
        """Create a journal entry with workspace scoping (legacy method)."""
        if not self.db or not self.workspace_id:
            raise ValueError("Controller must be initialized with db and workspace_id for legacy methods")
            
        # Create journal entry with workspace scoping
        entry_dict = entity_data.model_dump()
        entry_dict["workspace_id"] = self.workspace_id
        entry_dict["created_at"] = datetime.now(timezone.utc)
        entry_dict["updated_at"] = datetime.now(timezone.utc)
        
        entry = JournalEntry(**entry_dict)
        self.db.add(entry)
        await self.db.commit()
        await self.db.refresh(entry)
        
        return entry
    
    async def get_by_type(
        self,
        entry_type: JournalEntryType,
        limit: int = 100
    ) -> List[JournalEntry]:
        """Get journal entries filtered by type."""
        query = select(JournalEntry).where(
            and_(
                JournalEntry.workspace_id == self.workspace_id,
                JournalEntry.entry_type == entry_type,
                JournalEntry.deleted_at.is_(None)
            )
        ).order_by(JournalEntry.entry_date.desc(), JournalEntry.created_at.desc()).limit(limit)
        
        result = await self.db.execute(query)
        return result.scalars().all()
    
    async def get_by_date_range(
        self,
        start_date: date,
        end_date: date,
        limit: int = 200
    ) -> List[JournalEntry]:
        """Get journal entries within a date range."""
        query = select(JournalEntry).where(
            and_(
                JournalEntry.workspace_id == self.workspace_id,
                JournalEntry.entry_date >= start_date,
                JournalEntry.entry_date <= end_date,
                JournalEntry.deleted_at.is_(None)
            )
        ).order_by(JournalEntry.entry_date.desc(), JournalEntry.created_at.desc()).limit(limit)
        
        result = await self.db.execute(query)
        return result.scalars().all()
    
    async def get_major_events(self, limit: int = 100) -> List[JournalEntry]:
        """Get all journal entries marked as major events."""
        query = select(JournalEntry).where(
            and_(
                JournalEntry.workspace_id == self.workspace_id,
                JournalEntry.is_major_event == True,
                JournalEntry.deleted_at.is_(None)
            )
        ).order_by(JournalEntry.entry_date.desc(), JournalEntry.created_at.desc()).limit(limit)
        
        result = await self.db.execute(query)
        return result.scalars().all()
    
    async def get_journal_stats(self) -> Dict[str, Any]:
        """Get statistics about journal entries in the workspace."""
        # Total count
        total_query = select(func.count(JournalEntry.id)).where(
            and_(
                JournalEntry.workspace_id == self.workspace_id,
                JournalEntry.deleted_at.is_(None)
            )
        )
        total_result = await self.db.execute(total_query)
        total_count = total_result.scalar()
        
        # Major events count
        major_events_query = select(func.count(JournalEntry.id)).where(
            and_(
                JournalEntry.workspace_id == self.workspace_id,
                JournalEntry.is_major_event == True,
                JournalEntry.deleted_at.is_(None)
            )
        )
        major_events_result = await self.db.execute(major_events_query)
        major_events_count = major_events_result.scalar()
        
        # Count by type
        type_counts = {}
        for entry_type in JournalEntryType:
            type_query = select(func.count(JournalEntry.id)).where(
                and_(
                    JournalEntry.workspace_id == self.workspace_id,
                    JournalEntry.entry_type == entry_type,
                    JournalEntry.deleted_at.is_(None)
                )
            )
            type_result = await self.db.execute(type_query)
            type_counts[entry_type.value] = type_result.scalar()
        
        # Most recent entry
        recent_query = select(JournalEntry).where(
            and_(
                JournalEntry.workspace_id == self.workspace_id,
                JournalEntry.deleted_at.is_(None)
            )
        ).order_by(JournalEntry.entry_date.desc(), JournalEntry.created_at.desc()).limit(1)
        
        recent_result = await self.db.execute(recent_query)
        most_recent = recent_result.scalar_one_or_none()
        
        return {
            "total_entries": total_count,
            "major_events_count": major_events_count,
            "entries_by_type": type_counts,
            "most_recent_entry_date": most_recent.entry_date if most_recent else None,
            "most_recent_entry_title": most_recent.title if most_recent else None
        }


class ItemController(EntityController[Item, ItemCreate, ItemUpdate, ItemFilter]):
    """Controller for Item entities with item-specific logic."""
    
    def __init__(self, db: AsyncSession = None, workspace_id: UUID = None):
        super().__init__(Item, db, workspace_id)
    
    async def _apply_filters(self, query, filters: ItemFilter):
        """Apply item-specific filters."""
        if filters.item_type:
            query = query.where(Item.item_type == filters.item_type)
        if filters.rarity:
            query = query.where(Item.rarity == filters.rarity)
        if filters.min_value is not None:
            query = query.where(Item.value_gp >= filters.min_value)
        if filters.max_value is not None:
            query = query.where(Item.value_gp <= filters.max_value)
        return query
    
    # Override parent create method to use new EntityController pattern
    async def create(
        self,
        db: AsyncSession,
        obj_in: ItemCreate,
        workspace_access: WorkspaceAccess
    ) -> Item:
        """Create an item using new EntityController pattern."""
        # Use parent create method
        return await super().create(db, obj_in, workspace_access)
    
    # Legacy create method for backward compatibility
    async def create_legacy(self, entity_data: ItemCreate) -> Item:
        """Create an item with workspace scoping (legacy method)."""
        if not self.db or not self.workspace_id:
            raise ValueError("Controller must be initialized with db and workspace_id for legacy methods")
            
        # Create item with workspace scoping
        item_dict = entity_data.model_dump()
        item_dict["workspace_id"] = self.workspace_id
        item_dict["created_at"] = datetime.now(timezone.utc)
        item_dict["updated_at"] = datetime.now(timezone.utc)
        
        item = Item(**item_dict)
        self.db.add(item)
        await self.db.commit()
        await self.db.refresh(item)
        
        return item
    
    async def get_by_type(
        self, 
        db: AsyncSession,
        item_type: str,
        workspace_access: WorkspaceAccess
    ) -> List[Item]:
        """Get all items of a specific type."""
        # Use provided parameters or instance variables
        session = db or self.db
        ws_id = workspace_access.workspace_id if workspace_access else self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        # Validate item type
        try:
            type_enum = ItemType(item_type)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid item type: {item_type}"
            )
        
        stmt = select(Item).where(
            and_(
                Item.workspace_id == ws_id,
                Item.item_type == type_enum,
                Item.deleted_at.is_(None)
            )
        ).order_by(Item.name)
        
        result = await session.execute(stmt)
        return result.scalars().all()
    
    async def get_by_rarity(
        self,
        db: AsyncSession,
        rarity: ItemRarity,
        workspace_access: WorkspaceAccess
    ) -> List[Item]:
        """Get all items of a specific rarity."""
        # Use provided parameters or instance variables
        session = db or self.db
        ws_id = workspace_access.workspace_id if workspace_access else self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        stmt = select(Item).where(
            and_(
                Item.workspace_id == ws_id,
                Item.rarity == rarity,
                Item.deleted_at.is_(None)
            )
        ).order_by(Item.name)
        
        result = await session.execute(stmt)
        return result.scalars().all()
    
    async def get_by_value_range(
        self,
        db: AsyncSession,
        min_value: Optional[int] = None,
        max_value: Optional[int] = None,
        workspace_access: WorkspaceAccess = None
    ) -> List[Item]:
        """Get items within a value range."""
        # Use provided parameters or instance variables
        session = db or self.db
        ws_id = workspace_access.workspace_id if workspace_access else self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        query_conditions = [
            Item.workspace_id == ws_id,
            Item.deleted_at.is_(None),
            Item.value_gp.is_not(None)
        ]
        
        if min_value is not None:
            query_conditions.append(Item.value_gp >= min_value)
        if max_value is not None:
            query_conditions.append(Item.value_gp <= max_value)
        
        stmt = select(Item).where(
            and_(*query_conditions)
        ).order_by(Item.value_gp.desc())
        
        result = await session.execute(stmt)
        return result.scalars().all()
    
    async def get_by_weight_range(
        self,
        db: AsyncSession,
        min_weight: Optional[float] = None,
        max_weight: Optional[float] = None,
        workspace_access: WorkspaceAccess = None
    ) -> List[Item]:
        """Get items within a weight range."""
        from decimal import Decimal
        
        # Use provided parameters or instance variables
        session = db or self.db
        ws_id = workspace_access.workspace_id if workspace_access else self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        query_conditions = [
            Item.workspace_id == ws_id,
            Item.deleted_at.is_(None),
            Item.weight_lbs.is_not(None)
        ]
        
        if min_weight is not None:
            query_conditions.append(Item.weight_lbs >= Decimal(str(min_weight)))
        if max_weight is not None:
            query_conditions.append(Item.weight_lbs <= Decimal(str(max_weight)))
        
        stmt = select(Item).where(
            and_(*query_conditions)
        ).order_by(Item.weight_lbs.asc())
        
        result = await session.execute(stmt)
        return result.scalars().all()
    
    async def get_most_valuable(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        limit: int = 10
    ) -> List[Item]:
        """Get the most valuable items in the workspace."""
        # Use provided parameters or instance variables
        session = db or self.db
        ws_id = workspace_access.workspace_id if workspace_access else self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        stmt = select(Item).where(
            and_(
                Item.workspace_id == ws_id,
                Item.deleted_at.is_(None),
                Item.value_gp.is_not(None)
            )
        ).order_by(Item.value_gp.desc()).limit(limit)
        
        result = await session.execute(stmt)
        return result.scalars().all()
    
    async def calculate_total_value(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess
    ) -> int:
        """Calculate total value of all items in workspace."""
        # Use provided parameters or instance variables
        session = db or self.db
        ws_id = workspace_access.workspace_id if workspace_access else self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        stmt = select(func.sum(Item.value_gp)).where(
            and_(
                Item.workspace_id == ws_id,
                Item.deleted_at.is_(None),
                Item.value_gp.is_not(None)
            )
        )
        
        result = await session.execute(stmt)
        total = result.scalar()
        return total or 0
    
    async def search_by_properties(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        property_filters: Dict[str, Any]
    ) -> List[Item]:
        """Search items by properties using JSON operations."""
        # Use provided parameters or instance variables
        session = db or self.db
        ws_id = workspace_access.workspace_id if workspace_access else self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        query = select(Item).where(
            and_(
                Item.workspace_id == ws_id,
                Item.deleted_at.is_(None)
            )
        )
        
        # Add JSON property filters using text search for SQLite compatibility
        for key, value in property_filters.items():
            # Use JSON_EXTRACT for SQLite or JSON operations for PostgreSQL
            # This works with SQLite's JSON1 extension
            search_pattern = f'"{key}": {json.dumps(value)}'
            query = query.where(
                Item.properties.op('GLOB')(f'*{search_pattern}*')
            )
        
        query = query.order_by(Item.name)
        result = await session.execute(query)
        return result.scalars().all()
    
    async def search(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        search_term: str
    ) -> List[Item]:
        """Search items by name and description."""
        # Use provided parameters or instance variables
        session = db or self.db
        ws_id = workspace_access.workspace_id if workspace_access else self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        search_pattern = f"%{search_term}%"
        stmt = select(Item).where(
            and_(
                Item.workspace_id == ws_id,
                Item.deleted_at.is_(None),
                or_(
                    Item.name.ilike(search_pattern),
                    Item.description.ilike(search_pattern)
                )
            )
        ).order_by(Item.name)
        
        result = await session.execute(stmt)
        return result.scalars().all()
    
    async def get_item_stats(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess
    ) -> Dict[str, Any]:
        """Get comprehensive item statistics for the workspace."""
        # Use provided parameters or instance variables
        session = db or self.db
        ws_id = workspace_access.workspace_id if workspace_access else self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        # Total count by type
        type_counts = {}
        for item_type in ItemType:
            count_query = select(func.count()).where(
                and_(
                    Item.workspace_id == ws_id,
                    Item.item_type == item_type,
                    Item.deleted_at.is_(None)
                )
            )
            result = await session.execute(count_query)
            type_counts[item_type.value] = result.scalar()
        
        # Total count by rarity
        rarity_counts = {}
        for rarity in ItemRarity:
            count_query = select(func.count()).where(
                and_(
                    Item.workspace_id == ws_id,
                    Item.rarity == rarity,
                    Item.deleted_at.is_(None)
                )
            )
            result = await session.execute(count_query)
            rarity_counts[rarity.value] = result.scalar()
        
        # Total count
        total_query = select(func.count()).where(
            and_(
                Item.workspace_id == ws_id,
                Item.deleted_at.is_(None)
            )
        )
        total_result = await session.execute(total_query)
        total_count = total_result.scalar()
        
        # Value statistics
        total_value = await self.calculate_total_value(session, workspace_access)
        
        # Average value (only for items with value)
        avg_value_query = select(func.avg(Item.value_gp)).where(
            and_(
                Item.workspace_id == ws_id,
                Item.deleted_at.is_(None),
                Item.value_gp.is_not(None)
            )
        )
        avg_result = await session.execute(avg_value_query)
        avg_value = avg_result.scalar() or 0
        
        # Most valuable item
        most_valuable_items = await self.get_most_valuable(session, workspace_access, limit=1)
        most_valuable = None
        if most_valuable_items:
            item = most_valuable_items[0]
            most_valuable = {
                "id": str(item.id),
                "name": item.name,
                "item_type": item.item_type.value,
                "rarity": item.rarity.value,
                "value_gp": item.value_gp
            }
        
        # Most recent item
        most_recent = await self._get_most_recent_item(session, workspace_access)
        
        return {
            "total_items": total_count,
            "by_type": type_counts,
            "by_rarity": rarity_counts,
            "total_value": total_value,
            "average_value": round(float(avg_value), 2),
            "most_valuable": most_valuable,
            "most_recent": most_recent
        }
    
    async def _get_most_recent_item(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess
    ) -> Optional[Dict[str, Any]]:
        """Get the most recently created item."""
        # Use provided parameters or instance variables
        session = db or self.db
        ws_id = workspace_access.workspace_id if workspace_access else self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        query = select(Item).where(
            and_(
                Item.workspace_id == ws_id,
                Item.deleted_at.is_(None)
            )
        ).order_by(Item.created_at.desc()).limit(1)
        
        result = await session.execute(query)
        item = result.scalar_one_or_none()
        
        if item:
            return {
                "id": str(item.id),
                "name": item.name,
                "item_type": item.item_type.value,
                "rarity": item.rarity.value,
                "created_at": item.created_at.isoformat()
            }
        return None
    
    async def list_with_pagination(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        page: int = 1,
        size: int = 20,
        search: Optional[str] = None,
        filters: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """List items with pagination and advanced filtering."""
        # Use provided parameters or instance variables
        session = db or self.db
        ws_id = workspace_access.workspace_id if workspace_access else self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        offset = (page - 1) * size
        
        # Base query
        query = select(Item).where(
            and_(
                Item.workspace_id == ws_id,
                Item.deleted_at.is_(None)
            )
        )
        
        # Apply search if provided
        if search:
            search_term = f"%{search}%"
            query = query.where(
                or_(
                    Item.name.ilike(search_term),
                    Item.description.ilike(search_term)
                )
            )
        
        # Apply advanced filters using filter schema
        if filters:
            filter_obj = ItemFilter(**filters)
            query = await self._apply_filters(query, filter_obj)
        
        # Get total count
        count_query = select(func.count()).select_from(
            query.subquery()
        )
        count_result = await session.execute(count_query)
        total = count_result.scalar()
        
        # Apply ordering (by name alphabetically)
        query = query.order_by(Item.name.asc())
        
        # Apply pagination
        query = query.offset(offset).limit(size)
        
        # Execute query
        result = await session.execute(query)
        items = result.scalars().all()
        
        return {
            "items": items,
            "total": total,
            "page": page,
            "size": size
        }
    
    def _build_base_query(self, workspace_id: UUID):
        """Build base query for items in workspace (for testing)."""
        return select(Item).where(
            and_(
                Item.workspace_id == workspace_id,
                Item.deleted_at.is_(None)
            )
        )


class InformationController(EntityController[Information, InformationCreate, InformationUpdate, InformationFilter]):
    """Controller for Information entities with information-specific logic."""
    
    def __init__(self, db: AsyncSession = None, workspace_id: UUID = None):
        super().__init__(Information, db, workspace_id)
    
    async def _apply_filters(self, query, filters: InformationFilter):
        """Apply information-specific filters."""
        if filters.info_type:
            query = query.where(Information.info_type == filters.info_type)
        if filters.source_type:
            query = query.where(Information.source_type == filters.source_type)
        if filters.is_player_visible is not None:
            query = query.where(Information.is_player_visible == filters.is_player_visible)
        if filters.importance_level:
            query = query.where(Information.importance_level == filters.importance_level)
        if filters.player_visible_only:
            query = query.where(Information.is_player_visible == True)
        return query
    
    async def create_legacy(self, entity_data: InformationCreate) -> Information:
        """Create information with workspace scoping (legacy method)."""
        # Create information with workspace scoping
        info_dict = entity_data.model_dump()
        info_dict["workspace_id"] = self.workspace_id
        info_dict["created_at"] = datetime.now(timezone.utc)
        info_dict["updated_at"] = datetime.now(timezone.utc)
        
        info = Information(**info_dict)
        self.db.add(info)
        await self.db.commit()
        await self.db.refresh(info)
        
        return info
    
    async def list_with_pagination(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        page: int = 1,
        size: int = 20,
        search: Optional[str] = None,
        filters: Optional[InformationFilter] = None
    ) -> Dict[str, Any]:
        """List information with pagination and advanced filtering."""
        session = db or self.db
        ws_id = workspace_access.workspace_id if workspace_access else self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        offset = (page - 1) * size
        
        # Base query
        query = select(Information).where(
            and_(
                Information.workspace_id == ws_id,
                Information.deleted_at.is_(None)
            )
        )
        
        # Apply search if provided
        if search:
            search_term = f"%{search}%"
            query = query.where(
                or_(
                    Information.title.ilike(search_term),
                    Information.content.ilike(search_term)
                )
            )
        
        # Apply advanced filters using filter schema
        if filters:
            query = await self._apply_filters(query, filters)
        
        # Get total count
        count_query = select(func.count()).select_from(
            query.subquery()
        )
        count_result = await session.execute(count_query)
        total = count_result.scalar()
        
        # Apply ordering (by importance desc, then created_at desc)
        query = query.order_by(Information.importance_level.desc(), Information.created_at.desc())
        
        # Apply pagination
        query = query.offset(offset).limit(size)
        
        # Execute query
        result = await session.execute(query)
        items = result.scalars().all()
        
        return {
            "items": items,
            "total": total,
            "page": page,
            "size": size
        }
    
    async def get_player_visible(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        limit: int = 50,
        offset: int = 0
    ) -> Dict[str, Any]:
        """Get information visible to players."""
        query = select(Information).where(
            Information.workspace_id == self.workspace_id,
            Information.is_player_visible == True,
            Information.deleted_at.is_(None)
        ).order_by(Information.importance_level.desc(), Information.created_at.desc())
        
        # Get total count
        from sqlmodel import func
        count_query = select(func.count()).where(
            Information.workspace_id == self.workspace_id,
            Information.is_player_visible == True,
            Information.deleted_at.is_(None)
        )
        count_result = await db.execute(count_query)
        total = count_result.scalar()
        
        # Apply pagination
        query = query.offset(offset).limit(limit)
        result = await db.execute(query)
        items = result.scalars().all()
        
        return {
            "items": items,
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_more": (offset + len(items)) < total
        }
    
    async def mark_discovered_by_player(
        self,
        db: AsyncSession,
        info_id: UUID,
        player_id: UUID,
        workspace_access: WorkspaceAccess
    ) -> Information:
        """Mark information as discovered by a player (placeholder for future feature)."""
        # Get info using workspace_id to avoid lazy loading issues
        query = select(Information).where(
            Information.id == info_id,
            Information.workspace_id == self.workspace_id,
            Information.deleted_at.is_(None)
        )
        result = await db.execute(query)
        info = result.scalar_one_or_none()
        
        if not info:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Information not found"
            )
        
        # For now, just mark as player visible
        # In future, we might track which specific players discovered it
        info.is_player_visible = True
        info.updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(info)
        return info
    
    async def filter_by_importance(
        self,
        db: AsyncSession,
        min_importance: int,
        workspace_access: WorkspaceAccess
    ) -> List[Information]:
        """Get information filtered by minimum importance level."""
        query = select(Information).where(
            Information.workspace_id == self.workspace_id,
            Information.importance_level >= min_importance,
            Information.deleted_at.is_(None)
        ).order_by(Information.importance_level.desc(), Information.created_at.desc())
        
        result = await db.execute(query)
        return result.scalars().all()
    
    async def get_by_type(
        self,
        db: AsyncSession,
        info_type: InformationType,
        workspace_access: WorkspaceAccess
    ) -> List[Information]:
        """Get information filtered by information type."""
        session = db or self.db
        ws_id = workspace_access.workspace_id if workspace_access else self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        stmt = select(Information).where(
            and_(
                Information.workspace_id == ws_id,
                Information.info_type == info_type,
                Information.deleted_at.is_(None)
            )
        ).order_by(Information.importance_level.desc(), Information.created_at.desc())
        
        result = await session.execute(stmt)
        return result.scalars().all()
    
    async def get_by_source_type(
        self,
        db: AsyncSession,
        source_type: SourceType,
        workspace_access: WorkspaceAccess
    ) -> List[Information]:
        """Get information filtered by source type."""
        session = db or self.db
        ws_id = workspace_access.workspace_id if workspace_access else self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        stmt = select(Information).where(
            and_(
                Information.workspace_id == ws_id,
                Information.source_type == source_type,
                Information.deleted_at.is_(None)
            )
        ).order_by(Information.importance_level.desc(), Information.created_at.desc())
        
        result = await session.execute(stmt)
        return result.scalars().all()
    
    async def get_gm_only(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess
    ) -> List[Information]:
        """Get information that is only visible to GM."""
        session = db or self.db
        ws_id = workspace_access.workspace_id if workspace_access else self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        stmt = select(Information).where(
            and_(
                Information.workspace_id == ws_id,
                Information.is_player_visible == False,
                Information.deleted_at.is_(None)
            )
        ).order_by(Information.importance_level.desc(), Information.created_at.desc())
        
        result = await session.execute(stmt)
        return result.scalars().all()
    
    async def get_by_importance(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        min_importance: int
    ) -> List[Information]:
        """Get information filtered by minimum importance level."""
        session = db or self.db
        ws_id = workspace_access.workspace_id if workspace_access else self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        stmt = select(Information).where(
            and_(
                Information.workspace_id == ws_id,
                Information.importance_level >= min_importance,
                Information.deleted_at.is_(None)
            )
        ).order_by(Information.importance_level.desc(), Information.created_at.desc())
        
        result = await session.execute(stmt)
        return result.scalars().all()
    
    async def search_content(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        search_term: str
    ) -> List[Information]:
        """Search information by title and content."""
        session = db or self.db
        ws_id = workspace_access.workspace_id if workspace_access else self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        search_pattern = f"%{search_term}%"
        stmt = select(Information).where(
            and_(
                Information.workspace_id == ws_id,
                Information.deleted_at.is_(None),
                or_(
                    Information.title.ilike(search_pattern),
                    Information.content.ilike(search_pattern)
                )
            )
        ).order_by(Information.importance_level.desc(), Information.created_at.desc())
        
        result = await session.execute(stmt)
        return result.scalars().all()
    
    async def get_information_stats(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess
    ) -> Dict[str, Any]:
        """Get comprehensive information statistics for the workspace."""
        session = db or self.db
        ws_id = workspace_access.workspace_id if workspace_access else self.workspace_id
        
        if not session or not ws_id:
            raise ValueError("Database session and workspace_id are required")
        
        # Total count by type
        type_counts = {}
        for info_type in InformationType:
            count_query = select(func.count()).where(
                and_(
                    Information.workspace_id == ws_id,
                    Information.info_type == info_type,
                    Information.deleted_at.is_(None)
                )
            )
            result = await session.execute(count_query)
            type_counts[info_type.value] = result.scalar()
        
        # Total count by source type (handle None values)
        source_type_counts = {}
        for source_type in SourceType:
            count_query = select(func.count()).where(
                and_(
                    Information.workspace_id == ws_id,
                    Information.source_type == source_type,
                    Information.deleted_at.is_(None)
                )
            )
            result = await session.execute(count_query)
            source_type_counts[source_type.value] = result.scalar()
        
        # Add count for None source type
        none_source_query = select(func.count()).where(
            and_(
                Information.workspace_id == ws_id,
                Information.source_type.is_(None),
                Information.deleted_at.is_(None)
            )
        )
        none_result = await session.execute(none_source_query)
        source_type_counts["none"] = none_result.scalar()
        
        # Total count by importance level
        importance_counts = {}
        for level in range(1, 6):  # 1-5 importance levels
            count_query = select(func.count()).where(
                and_(
                    Information.workspace_id == ws_id,
                    Information.importance_level == level,
                    Information.deleted_at.is_(None)
                )
            )
            result = await session.execute(count_query)
            importance_counts[str(level)] = result.scalar()
        
        # Visibility breakdown
        player_visible_query = select(func.count()).where(
            and_(
                Information.workspace_id == ws_id,
                Information.is_player_visible == True,
                Information.deleted_at.is_(None)
            )
        )
        player_visible_result = await session.execute(player_visible_query)
        player_visible_count = player_visible_result.scalar()
        
        gm_only_query = select(func.count()).where(
            and_(
                Information.workspace_id == ws_id,
                Information.is_player_visible == False,
                Information.deleted_at.is_(None)
            )
        )
        gm_only_result = await session.execute(gm_only_query)
        gm_only_count = gm_only_result.scalar()
        
        # Total count
        total_query = select(func.count()).where(
            and_(
                Information.workspace_id == ws_id,
                Information.deleted_at.is_(None)
            )
        )
        total_result = await session.execute(total_query)
        total_count = total_result.scalar()
        
        # Average importance
        avg_importance_query = select(func.avg(Information.importance_level)).where(
            and_(
                Information.workspace_id == ws_id,
                Information.deleted_at.is_(None)
            )
        )
        avg_result = await session.execute(avg_importance_query)
        avg_importance = float(avg_result.scalar() or 0)
        
        # Most important information
        most_important_query = select(Information).where(
            and_(
                Information.workspace_id == ws_id,
                Information.deleted_at.is_(None)
            )
        ).order_by(Information.importance_level.desc(), Information.created_at.desc()).limit(1)
        
        most_important_result = await session.execute(most_important_query)
        most_important_info = most_important_result.scalar_one_or_none()
        
        most_important = None
        if most_important_info:
            most_important = {
                "id": str(most_important_info.id),
                "title": most_important_info.title,
                "importance_level": most_important_info.importance_level,
                "info_type": most_important_info.info_type.value
            }
        
        # Most recent information
        most_recent_query = select(Information).where(
            and_(
                Information.workspace_id == ws_id,
                Information.deleted_at.is_(None)
            )
        ).order_by(Information.created_at.desc()).limit(1)
        
        most_recent_result = await session.execute(most_recent_query)
        most_recent_info = most_recent_result.scalar_one_or_none()
        
        most_recent = None
        if most_recent_info:
            most_recent = {
                "id": str(most_recent_info.id),
                "title": most_recent_info.title,
                "created_at": most_recent_info.created_at.isoformat(),
                "info_type": most_recent_info.info_type.value
            }
        
        return {
            "total_information": total_count,
            "by_type": type_counts,
            "by_source_type": source_type_counts,
            "by_importance": importance_counts,
            "visibility_breakdown": {
                "player_visible": player_visible_count,
                "gm_only": gm_only_count
            },
            "average_importance": round(avg_importance, 2),
            "most_important": most_important,
            "most_recent": most_recent
        }


class RelationshipController:
    """Controller for EntityRelationship entities with relationship-specific logic."""
    
    def __init__(self, db: AsyncSession = None, workspace_id: UUID = None):
        self.model = EntityRelationship
        self.db = db
        self.workspace_id = workspace_id
    
    async def create_relationship(
        self,
        db: AsyncSession,
        obj_in: EntityRelationshipCreate,
        workspace_access: WorkspaceAccess
    ) -> EntityRelationship:
        """Create a relationship between two entities."""
        # Validate that both entities exist in the workspace
        await self._validate_entity_exists(
            db, obj_in.from_entity_type, obj_in.from_entity_id, workspace_access
        )
        await self._validate_entity_exists(
            db, obj_in.to_entity_type, obj_in.to_entity_id, workspace_access
        )
        
        # Create the relationship
        obj_data = obj_in.model_dump()
        obj_data["workspace_id"] = workspace_access.workspace_id
        
        relationship = EntityRelationship(**obj_data)
        db.add(relationship)
        await db.commit()
        await db.refresh(relationship)
        return relationship
    
    async def get_entity_relationships(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: UUID,
        workspace_access: WorkspaceAccess
    ) -> List[EntityRelationship]:
        """Get all relationships for a specific entity."""
        query = select(EntityRelationship).where(
            EntityRelationship.workspace_id == workspace_access.workspace_id,
            or_(
                and_(
                    EntityRelationship.from_entity_type == entity_type,
                    EntityRelationship.from_entity_id == entity_id
                ),
                and_(
                    EntityRelationship.to_entity_type == entity_type,
                    EntityRelationship.to_entity_id == entity_id
                )
            )
        ).order_by(EntityRelationship.created_at.desc())
        
        result = await db.execute(query)
        return result.scalars().all()
    
    async def delete_relationship(
        self,
        db: AsyncSession,
        relationship_id: UUID,
        workspace_access: WorkspaceAccess
    ) -> bool:
        """Delete a relationship between entities."""
        query = select(EntityRelationship).where(
            EntityRelationship.id == relationship_id,
            EntityRelationship.workspace_id == workspace_access.workspace_id
        )
        result = await db.execute(query)
        relationship = result.scalar_one_or_none()
        
        if not relationship:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Relationship not found"
            )
        
        await db.delete(relationship)
        await db.commit()
        return True
    
    async def _validate_entity_exists(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: UUID,
        workspace_access: WorkspaceAccess
    ) -> bool:
        """Validate that an entity exists in the workspace."""
        model_map = {
            "character": Character,
            "location": Location,
            "session": Session,
            "journal": JournalEntry,
            "item": Item,
            "information": Information
        }
        
        model = model_map.get(entity_type)
        if not model:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid entity type: {entity_type}"
            )
        
        query = select(model).where(
            model.id == entity_id,
            model.workspace_id == workspace_access.workspace_id,
            model.deleted_at.is_(None)
        )
        result = await db.execute(query)
        entity = result.scalar_one_or_none()
        
        if not entity:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"{entity_type.title()} not found"
            )
        
        return True
    
    async def get_relationships_by_type(
        self,
        db: AsyncSession,
        relationship_type: str,
        workspace_access: WorkspaceAccess
    ) -> List[EntityRelationship]:
        """Get all relationships of a specific type in the workspace."""
        query = select(EntityRelationship).where(
            EntityRelationship.workspace_id == workspace_access.workspace_id,
            EntityRelationship.relationship_type == relationship_type
        ).order_by(EntityRelationship.created_at.desc())
        
        result = await db.execute(query)
        return result.scalars().all()
    
    async def get_relationship_types(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess
    ) -> List[str]:
        """Get all unique relationship types used in the workspace."""
        query = select(EntityRelationship.relationship_type).where(
            EntityRelationship.workspace_id == workspace_access.workspace_id
        ).distinct()
        
        result = await db.execute(query)
        return [row[0] for row in result.fetchall()]
    
    async def get_relationship_stats(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess
    ) -> Dict[str, Any]:
        """Get relationship statistics for the workspace."""
        from sqlmodel import func
        
        # Total count
        count_query = select(func.count(EntityRelationship.id)).where(
            EntityRelationship.workspace_id == workspace_access.workspace_id
        )
        count_result = await db.execute(count_query)
        total = count_result.scalar()
        
        # Count by relationship type
        type_query = select(
            EntityRelationship.relationship_type,
            func.count(EntityRelationship.id).label('count')
        ).where(
            EntityRelationship.workspace_id == workspace_access.workspace_id
        ).group_by(EntityRelationship.relationship_type)
        
        type_result = await db.execute(type_query)
        by_type = {row[0]: row[1] for row in type_result.fetchall()}
        
        # Count by entity type combinations
        combo_query = select(
            EntityRelationship.from_entity_type,
            EntityRelationship.to_entity_type,
            func.count(EntityRelationship.id).label('count')
        ).where(
            EntityRelationship.workspace_id == workspace_access.workspace_id
        ).group_by(
            EntityRelationship.from_entity_type,
            EntityRelationship.to_entity_type
        )
        
        combo_result = await db.execute(combo_query)
        by_entity_combo = {
            f"{row[0]}_to_{row[1]}": row[2] 
            for row in combo_result.fetchall()
        }
        
        return {
            "total_relationships": total,
            "by_relationship_type": by_type,
            "by_entity_combination": by_entity_combo
        }
    
    async def find_shortest_path(
        self,
        db: AsyncSession,
        from_entity_type: str,
        from_entity_id: UUID,
        to_entity_type: str,
        to_entity_id: UUID,
        workspace_access: WorkspaceAccess,
        max_depth: int = 6
    ) -> List[EntityRelationship]:
        """Find the shortest relationship path between two entities."""
        # Simple breadth-first search for shortest path
        # This is a basic implementation - could be optimized for large datasets
        
        if from_entity_type == to_entity_type and from_entity_id == to_entity_id:
            return []  # Same entity
        
        visited = set()
        queue = [(from_entity_type, from_entity_id, [])]
        
        while queue and len(queue[0][2]) < max_depth:
            current_type, current_id, path = queue.pop(0)
            
            if (current_type, current_id) in visited:
                continue
            
            visited.add((current_type, current_id))
            
            # Get all relationships for current entity
            relationships = await self.get_entity_relationships(
                db, current_type, current_id, workspace_access
            )
            
            for rel in relationships:
                # Determine next entity
                if (rel.from_entity_type == current_type and 
                    rel.from_entity_id == current_id):
                    next_type = rel.to_entity_type
                    next_id = rel.to_entity_id
                else:
                    next_type = rel.from_entity_type  
                    next_id = rel.from_entity_id
                
                new_path = path + [rel]
                
                # Check if we reached the target
                if (next_type == to_entity_type and 
                    next_id == to_entity_id):
                    return new_path
                
                # Add to queue for further exploration
                if (next_type, next_id) not in visited:
                    queue.append((next_type, next_id, new_path))
        
        return []  # No path found
    
    async def get_entity_network(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: UUID,
        workspace_access: WorkspaceAccess,
        depth: int = 2
    ) -> Dict[str, Any]:
        """Get the relationship network around an entity up to a specified depth."""
        visited = set()
        network = {
            "entities": {},
            "relationships": []
        }
        
        async def explore_entity(etype: str, eid: UUID, current_depth: int):
            if current_depth > depth or (etype, eid) in visited:
                return
            
            visited.add((etype, eid))
            
            # Add entity to network if not already present
            entity_key = f"{etype}:{eid}"
            if entity_key not in network["entities"]:
                network["entities"][entity_key] = {
                    "type": etype,
                    "id": str(eid),
                    "depth": current_depth
                }
            
            # Get relationships for this entity
            relationships = await self.get_entity_relationships(
                db, etype, eid, workspace_access
            )
            
            # Track relationship IDs to avoid duplicates
            existing_rel_ids = {rel["id"] for rel in network["relationships"]}
            
            for rel in relationships:
                if str(rel.id) in existing_rel_ids:
                    continue  # Already added
                
                network["relationships"].append({
                    "id": str(rel.id),
                    "from_entity": f"{rel.from_entity_type}:{rel.from_entity_id}",
                    "to_entity": f"{rel.to_entity_type}:{rel.to_entity_id}",
                    "relationship_type": rel.relationship_type,
                    "created_at": rel.created_at.isoformat()
                })
                
                # Explore connected entities at next depth
                if current_depth < depth:
                    if rel.from_entity_type == etype and rel.from_entity_id == eid:
                        await explore_entity(
                            rel.to_entity_type, rel.to_entity_id, current_depth + 1
                        )
                    else:
                        await explore_entity(
                            rel.from_entity_type, rel.from_entity_id, current_depth + 1
                        )
        
        await explore_entity(entity_type, entity_id, 0)
        return network
    
    async def duplicate_entity_relationships(
        self,
        db: AsyncSession,
        source_entity_type: str,
        source_entity_id: UUID,
        target_entity_type: str,
        target_entity_id: UUID,
        workspace_access: WorkspaceAccess,
        relationship_types: Optional[List[str]] = None
    ) -> List[EntityRelationship]:
        """Duplicate relationships from one entity to another."""
        # Get source entity's relationships
        source_relationships = await self.get_entity_relationships(
            db, source_entity_type, source_entity_id, workspace_access
        )
        
        # Filter by relationship types if specified
        if relationship_types:
            source_relationships = [
                rel for rel in source_relationships 
                if rel.relationship_type in relationship_types
            ]
        
        created_relationships = []
        
        for rel in source_relationships:
            # Create new relationship with target entity
            if (rel.from_entity_type == source_entity_type and 
                rel.from_entity_id == source_entity_id):
                # Source entity is the "from" entity
                new_relationship_data = EntityRelationshipCreate(
                    from_entity_type=target_entity_type,
                    from_entity_id=target_entity_id,
                    to_entity_type=rel.to_entity_type,
                    to_entity_id=rel.to_entity_id,
                    relationship_type=rel.relationship_type
                )
            else:
                # Source entity is the "to" entity
                new_relationship_data = EntityRelationshipCreate(
                    from_entity_type=rel.from_entity_type,
                    from_entity_id=rel.from_entity_id,
                    to_entity_type=target_entity_type,
                    to_entity_id=target_entity_id,
                    relationship_type=rel.relationship_type
                )
            
            try:
                new_relationship = await self.create_relationship(
                    db, new_relationship_data, workspace_access
                )
                created_relationships.append(new_relationship)
            except Exception:
                # Skip duplicates or invalid relationships
                continue
        
        return created_relationships
    
    async def get_relationship_by_id(
        self,
        db: AsyncSession,
        relationship_id: UUID,
        workspace_access: WorkspaceAccess
    ) -> Optional[EntityRelationship]:
        """Get a relationship by its ID."""
        query = select(EntityRelationship).where(
            EntityRelationship.id == relationship_id,
            EntityRelationship.workspace_id == workspace_access.workspace_id
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()
    
    async def list_all_relationships(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        limit: int = 100,
        offset: int = 0
    ) -> Dict[str, Any]:
        """List all relationships in workspace with pagination."""
        # Base query
        query = select(EntityRelationship).where(
            EntityRelationship.workspace_id == workspace_access.workspace_id
        ).order_by(EntityRelationship.created_at.desc())
        
        # Get total count
        count_query = select(func.count(EntityRelationship.id)).where(
            EntityRelationship.workspace_id == workspace_access.workspace_id
        )
        count_result = await db.execute(count_query)
        total = count_result.scalar()
        
        # Apply pagination
        query = query.offset(offset).limit(limit)
        result = await db.execute(query)
        relationships = result.scalars().all()
        
        return {
            "relationships": relationships,
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_more": (offset + len(relationships)) < total
        }
    
    async def search_relationships(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        search_term: str
    ) -> List[EntityRelationship]:
        """Search relationships by relationship type."""
        search_pattern = f"%{search_term}%"
        query = select(EntityRelationship).where(
            EntityRelationship.workspace_id == workspace_access.workspace_id,
            EntityRelationship.relationship_type.ilike(search_pattern)
        ).order_by(EntityRelationship.created_at.desc())
        
        result = await db.execute(query)
        return result.scalars().all()
    
    async def get_common_relationship_types(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """Get the most commonly used relationship types with counts."""
        query = select(
            EntityRelationship.relationship_type,
            func.count(EntityRelationship.id).label('count')
        ).where(
            EntityRelationship.workspace_id == workspace_access.workspace_id
        ).group_by(
            EntityRelationship.relationship_type
        ).order_by(
            func.count(EntityRelationship.id).desc()
        ).limit(limit)
        
        result = await db.execute(query)
        return [
            {"relationship_type": row[0], "count": row[1]}
            for row in result.fetchall()
        ]
    
    async def get_entity_relationship_summary(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: UUID,
        workspace_access: WorkspaceAccess
    ) -> Dict[str, Any]:
        """Get a summary of relationships for a specific entity."""
        relationships = await self.get_entity_relationships(
            db, entity_type, entity_id, workspace_access
        )
        
        # Count by relationship type
        by_type = {}
        incoming = []  # Relationships where this entity is the "to" entity
        outgoing = []  # Relationships where this entity is the "from" entity
        
        for rel in relationships:
            # Count by type
            if rel.relationship_type not in by_type:
                by_type[rel.relationship_type] = 0
            by_type[rel.relationship_type] += 1
            
            # Categorize as incoming/outgoing
            if rel.from_entity_type == entity_type and rel.from_entity_id == entity_id:
                outgoing.append(rel)
            else:
                incoming.append(rel)
        
        return {
            "total_relationships": len(relationships),
            "by_type": by_type,
            "incoming_count": len(incoming),
            "outgoing_count": len(outgoing),
            "incoming": incoming,
            "outgoing": outgoing
        }
    
    async def bulk_delete_relationships(
        self,
        db: AsyncSession,
        relationship_ids: List[UUID],
        workspace_access: WorkspaceAccess
    ) -> int:
        """Delete multiple relationships by their IDs."""
        query = select(EntityRelationship).where(
            EntityRelationship.id.in_(relationship_ids),
            EntityRelationship.workspace_id == workspace_access.workspace_id
        )
        result = await db.execute(query)
        relationships = result.scalars().all()
        
        count = 0
        for relationship in relationships:
            await db.delete(relationship)
            count += 1
        
        await db.commit()
        return count
    
    async def get_bidirectional_relationships(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess
    ) -> List[Dict[str, Any]]:
        """Find relationships that have bidirectional connections between entities."""
        # Get all relationships
        query = select(EntityRelationship).where(
            EntityRelationship.workspace_id == workspace_access.workspace_id
        )
        result = await db.execute(query)
        all_relationships = result.scalars().all()
        
        # Group by entity pairs
        entity_pairs = {}
        for rel in all_relationships:
            # Create a normalized key for entity pairs (smaller UUID first)
            key = (
                min(f"{rel.from_entity_type}:{rel.from_entity_id}", 
                    f"{rel.to_entity_type}:{rel.to_entity_id}"),
                max(f"{rel.from_entity_type}:{rel.from_entity_id}", 
                    f"{rel.to_entity_type}:{rel.to_entity_id}")
            )
            
            if key not in entity_pairs:
                entity_pairs[key] = []
            entity_pairs[key].append(rel)
        
        # Find pairs with multiple relationships (bidirectional)
        bidirectional = []
        for key, relationships in entity_pairs.items():
            if len(relationships) > 1:
                bidirectional.append({
                    "entity_pair": key,
                    "relationships": relationships,
                    "count": len(relationships)
                })
        
        return bidirectional


# Controller instances are created per-request with proper dependency injection