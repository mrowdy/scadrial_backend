from typing import Type, TypeVar, Generic, List, Optional, Dict, Any
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import SQLModel, select, func, or_, and_
from fastapi import HTTPException, status
from pydantic import BaseModel
from datetime import datetime, timezone

from app.core.dependencies import WorkspaceAccess
from app.api.schemas_dir.campaign import EntityFilter


# Type variables for generic controller
EntityModel = TypeVar("EntityModel", bound=SQLModel)
CreateSchema = TypeVar("CreateSchema", bound=BaseModel)
UpdateSchema = TypeVar("UpdateSchema", bound=BaseModel)
FilterSchema = TypeVar("FilterSchema", bound=EntityFilter)


class EntityController(Generic[EntityModel, CreateSchema, UpdateSchema, FilterSchema]):
    """Base controller for campaign entities with common CRUD operations."""
    
    def __init__(self, model: Type[EntityModel], db: AsyncSession = None, workspace_id: UUID = None):
        """Initialize controller with the SQLModel class."""
        self.model = model
        self.db = db
        self.workspace_id = workspace_id
    
    async def create(
        self,
        db: AsyncSession,
        obj_in: CreateSchema,
        workspace_access: WorkspaceAccess
    ) -> EntityModel:
        """Create a new entity in the workspace."""
        # Convert Pydantic schema to dict and add workspace_id
        obj_data = obj_in.model_dump()
        obj_data["workspace_id"] = workspace_access.workspace_id
        
        # Create the database object
        db_obj = self.model(**obj_data)
        db.add(db_obj)
        await db.commit()
        await db.refresh(db_obj)
        return db_obj
    
    async def get(
        self,
        db: AsyncSession,
        entity_id: UUID,
        workspace_access: WorkspaceAccess
    ) -> Optional[EntityModel]:
        """Get a single entity by ID within the workspace."""
        query = select(self.model).where(
            self.model.id == entity_id,
            self.model.workspace_id == workspace_access.workspace_id,
            self.model.deleted_at.is_(None)  # Exclude soft-deleted
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()
    
    async def get_required(
        self,
        db: AsyncSession,
        entity_id: UUID,
        workspace_access: WorkspaceAccess
    ) -> EntityModel:
        """Get a single entity by ID, raise 404 if not found."""
        entity = await self.get(db, entity_id, workspace_access)
        if not entity:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"{self.model.__name__} not found"
            )
        return entity
    
    async def list(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        filters: FilterSchema,
        include_deleted: bool = False
    ) -> Dict[str, Any]:
        """List entities with filtering, pagination, and search."""
        # Base query
        query = select(self.model).where(
            self.model.workspace_id == workspace_access.workspace_id
        )
        
        # Exclude soft-deleted unless explicitly requested
        if not include_deleted:
            query = query.where(self.model.deleted_at.is_(None))
        
        # Apply search if provided
        if filters.search:
            query = await self._apply_search(query, filters.search)
        
        # Apply model-specific filters
        query = await self._apply_filters(query, filters)
        
        # Get total count before pagination
        count_query = select(func.count()).select_from(query.subquery())
        count_result = await db.execute(count_query)
        total = count_result.scalar()
        
        # Apply ordering
        query = await self._apply_ordering(query, filters)
        
        # Apply pagination
        query = query.offset(filters.offset).limit(filters.limit)
        
        # Execute query
        result = await db.execute(query)
        items = result.scalars().all()
        
        return {
            "items": items,
            "total": total,
            "limit": filters.limit,
            "offset": filters.offset,
            "has_more": (filters.offset + len(items)) < total
        }
    
    async def update(
        self,
        db: AsyncSession,
        entity_id: UUID,
        obj_in: UpdateSchema,
        workspace_access: WorkspaceAccess
    ) -> EntityModel:
        """Update an entity within the workspace."""
        # Get the existing entity
        db_obj = await self.get_required(db, entity_id, workspace_access)
        
        # Update fields that are provided
        update_data = obj_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_obj, field, value)
        
        # Update timestamp
        db_obj.updated_at = datetime.now(timezone.utc)
        
        await db.commit()
        await db.refresh(db_obj)
        return db_obj
    
    async def delete(
        self,
        db: AsyncSession,
        entity_id: UUID,
        workspace_access: WorkspaceAccess,
        soft_delete: bool = True
    ) -> bool:
        """Delete an entity (soft delete by default)."""
        db_obj = await self.get_required(db, entity_id, workspace_access)
        
        if soft_delete:
            # Soft delete - set deleted_at timestamp
            db_obj.deleted_at = datetime.now(timezone.utc)
            await db.commit()
        else:
            # Hard delete - remove from database
            await db.delete(db_obj)
            await db.commit()
        
        return True
    
    async def get_by_workspace_id(
        self,
        db: AsyncSession,
        entity_id: UUID,
        workspace_id: UUID
    ) -> Optional[EntityModel]:
        """Get entity by ID within workspace (legacy method for backward compatibility)."""
        stmt = select(self.model).where(
            and_(
                self.model.id == entity_id,
                self.model.workspace_id == workspace_id,
                self.model.deleted_at.is_(None)
            )
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()
    
    async def list_by_workspace(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        page: int = 1,
        size: int = 20,
        search: Optional[str] = None,
        filters: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """List entities with pagination and filtering for a specific workspace."""
        offset = (page - 1) * size
        
        # Base query
        query = select(self.model).where(
            and_(
                self.model.workspace_id == workspace_id,
                self.model.deleted_at.is_(None)
            )
        )
        
        # Apply search if provided
        if search:
            search_term = f"%{search}%"
            
            # Different models have different primary text fields
            if hasattr(self.model, 'name'):
                # Character, Location, etc. use 'name'
                query = query.where(
                    or_(
                        self.model.name.ilike(search_term),
                        self.model.description.ilike(search_term) if hasattr(self.model, 'description') else False
                    )
                )
            elif hasattr(self.model, 'title'):
                # Session uses 'title'
                query = query.where(
                    or_(
                        self.model.title.ilike(search_term),
                        self.model.description.ilike(search_term) if hasattr(self.model, 'description') else False
                    )
                )
            elif hasattr(self.model, 'description'):
                # Fallback to just description if available
                query = query.where(self.model.description.ilike(search_term))
        
        # Apply filters if provided
        if filters:
            for key, value in filters.items():
                if value is not None and hasattr(self.model, key):
                    query = query.where(getattr(self.model, key) == value)
        
        # Get total count
        count_query = select(func.count()).select_from(
            query.subquery()
        )
        count_result = await db.execute(count_query)
        total = count_result.scalar()
        
        # Apply pagination and ordering
        if hasattr(self.model, 'name'):
            query = query.order_by(self.model.name)
        elif hasattr(self.model, 'title'):
            query = query.order_by(self.model.title)
        else:
            query = query.order_by(self.model.created_at)
        
        query = query.offset(offset).limit(size)
        
        # Execute query
        result = await db.execute(query)
        items = result.scalars().all()
        
        return {
            "items": items,
            "total": total,
            "page": page,
            "size": size
        }
    
    async def update_by_workspace(
        self,
        db: AsyncSession,
        entity_id: UUID,
        workspace_id: UUID,
        obj_in: UpdateSchema
    ) -> Optional[EntityModel]:
        """Update entity by ID within workspace."""
        # Get existing entity
        entity = await self.get_by_workspace_id(db, entity_id, workspace_id)
        if not entity:
            return None
        
        # Update fields
        update_data = obj_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(entity, field, value)
        
        # Update timestamp
        entity.updated_at = datetime.now(timezone.utc)
        
        await db.commit()
        await db.refresh(entity)
        return entity
    
    async def delete_by_workspace(
        self,
        db: AsyncSession,
        entity_id: UUID,
        workspace_id: UUID
    ) -> bool:
        """Soft delete entity by ID within workspace."""
        entity = await self.get_by_workspace_id(db, entity_id, workspace_id)
        if not entity:
            return False
        
        # Soft delete
        entity.deleted_at = datetime.now(timezone.utc)
        await db.commit()
        return True
    
    async def restore(
        self,
        db: AsyncSession,
        entity_id: UUID,
        workspace_access: WorkspaceAccess
    ) -> EntityModel:
        """Restore a soft-deleted entity."""
        # Get entity including soft-deleted
        query = select(self.model).where(
            self.model.id == entity_id,
            self.model.workspace_id == workspace_access.workspace_id,
            self.model.deleted_at.is_not(None)
        )
        result = await db.execute(query)
        db_obj = result.scalar_one_or_none()
        
        if not db_obj:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Deleted {self.model.__name__} not found"
            )
        
        # Restore by clearing deleted_at
        db_obj.deleted_at = None
        db_obj.updated_at = datetime.now(timezone.utc)
        
        await db.commit()
        await db.refresh(db_obj)
        return db_obj
    
    async def _apply_search(self, query, search_term: str):
        """Apply full-text search to the query. Override in subclasses."""
        # Default implementation searches name and description fields
        if hasattr(self.model, 'search_vector'):
            # Use PostgreSQL full-text search if available
            query = query.where(
                func.to_tsquery('english', search_term).op('@@')(self.model.search_vector)
            )
        else:
            # Fallback to basic ILIKE search on common fields
            search_conditions = []
            if hasattr(self.model, 'name'):
                search_conditions.append(self.model.name.ilike(f"%{search_term}%"))
            if hasattr(self.model, 'description'):
                search_conditions.append(self.model.description.ilike(f"%{search_term}%"))
            if hasattr(self.model, 'title'):
                search_conditions.append(self.model.title.ilike(f"%{search_term}%"))
            if hasattr(self.model, 'content'):
                search_conditions.append(self.model.content.ilike(f"%{search_term}%"))
            
            if search_conditions:
                query = query.where(or_(*search_conditions))
        
        return query
    
    async def _apply_filters(self, query, filters: FilterSchema):
        """Apply model-specific filters. Override in subclasses."""
        return query
    
    async def _apply_ordering(self, query, filters: FilterSchema):
        """Apply ordering to the query."""
        if filters.order_by:
            if hasattr(self.model, filters.order_by):
                order_field = getattr(self.model, filters.order_by)
                if filters.order_dir == 'desc':
                    query = query.order_by(order_field.desc())
                else:
                    query = query.order_by(order_field.asc())
        else:
            # Default ordering by created_at desc
            query = query.order_by(self.model.created_at.desc())
        
        return query
    
    async def count(
        self,
        db: AsyncSession,
        workspace_access: WorkspaceAccess,
        include_deleted: bool = False
    ) -> int:
        """Count entities in the workspace."""
        query = select(func.count()).where(
            self.model.workspace_id == workspace_access.workspace_id
        )
        
        if not include_deleted:
            query = query.where(self.model.deleted_at.is_(None))
        
        result = await db.execute(query)
        return result.scalar()
    
    async def exists(
        self,
        db: AsyncSession,
        entity_id: UUID,
        workspace_access: WorkspaceAccess
    ) -> bool:
        """Check if an entity exists in the workspace."""
        query = select(func.count()).where(
            self.model.id == entity_id,
            self.model.workspace_id == workspace_access.workspace_id,
            self.model.deleted_at.is_(None)
        )
        result = await db.execute(query)
        return result.scalar() > 0