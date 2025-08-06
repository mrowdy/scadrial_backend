from sqlmodel import SQLModel, Field, Relationship, Column
from sqlalchemy import UniqueConstraint
from sqlalchemy import JSON
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
from uuid import UUID, uuid4
from pydantic import field_validator, ConfigDict
from enum import Enum


class WorkspaceRole(str, Enum):
    """Roles within a workspace."""
    OWNER = "owner"
    GM = "gm"
    PLAYER = "player"


class InvitationRole(str, Enum):
    """Roles that can be assigned via invitation (owner cannot be invited)."""
    GM = "gm"
    PLAYER = "player"


class Workspace(SQLModel, table=True):
    """Workspace for organizing RPG campaigns and collaboration."""
    
    __tablename__ = "workspaces"
    
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)
    name: str = Field(max_length=100)
    description: Optional[str] = Field(default=None)
    owner_id: UUID = Field(foreign_key="users.id", ondelete="RESTRICT")
    settings: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSON)
    )
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Relationships
    owner: "User" = Relationship(back_populates="owned_workspaces")
    members: List["WorkspaceMember"] = Relationship(back_populates="workspace", cascade_delete=True)
    invitations: List["WorkspaceInvitation"] = Relationship(back_populates="workspace", cascade_delete=True)
    
    @field_validator('name')
    @classmethod
    def validate_name(cls, v: str) -> str:
        if not v or len(v.strip()) == 0:
            raise ValueError('Workspace name is required')
        if len(v.strip()) > 100:
            raise ValueError('Workspace name must be 100 characters or less')
        return v.strip()
    
    model_config = ConfigDict(str_strip_whitespace=True)


class WorkspaceMember(SQLModel, table=True):
    """Membership relationship between users and workspaces."""
    
    __tablename__ = "workspace_members"
    
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)
    workspace_id: UUID = Field(foreign_key="workspaces.id", ondelete="CASCADE")
    user_id: UUID = Field(foreign_key="users.id", ondelete="CASCADE")
    role: WorkspaceRole
    invited_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    joined_at: Optional[datetime] = Field(default=None)
    is_active: bool = Field(default=True)
    
    # Relationships
    workspace: "Workspace" = Relationship(back_populates="members")
    user: "User" = Relationship(back_populates="workspace_memberships")
    
    @field_validator('role')
    @classmethod
    def validate_role(cls, v: str) -> WorkspaceRole:
        if isinstance(v, str):
            try:
                return WorkspaceRole(v)
            except ValueError:
                valid_roles = [role.value for role in WorkspaceRole]
                raise ValueError(f'Role must be one of: {valid_roles}')
        return v
    
    def mark_as_joined(self) -> None:
        """Mark member as having joined the workspace."""
        if not self.joined_at:
            self.joined_at = datetime.now(timezone.utc)
    
    model_config = ConfigDict()
    
    # Unique constraint on workspace_id + user_id  
    __table_args__ = (
        UniqueConstraint('workspace_id', 'user_id', name='unique_workspace_member'),
    )


class WorkspaceInvitation(SQLModel, table=True):
    """Invitations to join workspaces."""
    
    __tablename__ = "workspace_invitations"
    
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)
    workspace_id: UUID = Field(foreign_key="workspaces.id", ondelete="CASCADE")
    email: str = Field(max_length=255)
    role: InvitationRole
    invitation_token: str = Field(unique=True, max_length=255)
    expires_at: datetime
    created_by: UUID = Field(foreign_key="users.id")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    accepted_at: Optional[datetime] = Field(default=None)
    is_accepted: bool = Field(default=False)
    
    # Relationships
    workspace: "Workspace" = Relationship(back_populates="invitations")
    inviter: "User" = Relationship()
    
    @field_validator('email')
    @classmethod
    def validate_email(cls, v: str) -> str:
        if not v or '@' not in v:
            raise ValueError('Valid email address is required')
        return v.lower().strip()
    
    @field_validator('role')
    @classmethod
    def validate_role(cls, v: str) -> InvitationRole:
        if isinstance(v, str):
            try:
                return InvitationRole(v)
            except ValueError:
                valid_roles = [role.value for role in InvitationRole]
                raise ValueError(f'Invitation role must be one of: {valid_roles}')
        return v
    
    @field_validator('invitation_token')
    @classmethod
    def validate_invitation_token(cls, v: str) -> str:
        if not v or len(v.strip()) == 0:
            raise ValueError('Invitation token is required')
        return v.strip()
    
    def is_expired(self) -> bool:
        """Check if invitation is expired."""
        return datetime.now(timezone.utc) > self.expires_at
    
    def accept(self) -> None:
        """Mark invitation as accepted."""
        if not self.is_accepted:
            self.is_accepted = True
            self.accepted_at = datetime.now(timezone.utc)
    
    model_config = ConfigDict(str_strip_whitespace=True)


# Import statements moved to __init__.py to avoid circular imports