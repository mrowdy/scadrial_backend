from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, Dict, Any
from datetime import datetime
from uuid import UUID

from app.models.workspace import WorkspaceRole


class WorkspaceBase(BaseModel):
    """Base workspace schema."""
    name: str = Field(min_length=1, max_length=100)
    description: Optional[str] = None


class WorkspaceCreate(WorkspaceBase):
    """Schema for creating a workspace."""
    settings: Optional[Dict[str, Any]] = None


class WorkspaceUpdate(BaseModel):
    """Schema for updating a workspace."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    settings: Optional[Dict[str, Any]] = None


class WorkspaceResponse(WorkspaceBase):
    """Schema for workspace responses."""
    id: UUID
    owner_id: UUID
    settings: Dict[str, Any]
    role: WorkspaceRole  # Current user's role in this workspace
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


class WorkspaceListResponse(BaseModel):
    """Schema for workspace list responses."""
    id: UUID
    name: str
    description: Optional[str]
    role: WorkspaceRole  # Current user's role in this workspace
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)