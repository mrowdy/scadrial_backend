from sqlmodel import SQLModel, Field, Relationship, Column
from sqlalchemy import UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy import JSON
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
from uuid import UUID, uuid4
from pydantic import EmailStr, field_validator, ValidationError, ConfigDict
import re


class User(SQLModel, table=True):
    """User model for authentication and basic profile info."""
    
    __tablename__ = "users"
    
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)
    email: EmailStr = Field(unique=True, index=True)
    password_hash: Optional[str] = Field(default=None, max_length=255)
    is_verified: bool = Field(default=False)
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Relationships
    profile: Optional["UserProfile"] = Relationship(back_populates="user", cascade_delete=True)
    oauth_accounts: List["OAuthAccount"] = Relationship(back_populates="user", cascade_delete=True)
    sessions: List["UserSession"] = Relationship(back_populates="user", cascade_delete=True)
    owned_workspaces: List["Workspace"] = Relationship(back_populates="owner")
    workspace_memberships: List["WorkspaceMember"] = Relationship(back_populates="user", cascade_delete=True)
    email_verification_tokens: List["EmailVerificationToken"] = Relationship(back_populates="user", cascade_delete=True)
    password_reset_tokens: List["PasswordResetToken"] = Relationship(back_populates="user", cascade_delete=True)
    
    @field_validator('email')
    @classmethod
    def validate_email(cls, v: str) -> str:
        if not v:
            raise ValidationError('Email is required')
        
        # Basic email regex pattern
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, v):
            raise ValidationError('Invalid email format')
        
        return v.lower().strip()
    
    model_config = ConfigDict(str_strip_whitespace=True)


class UserProfile(SQLModel, table=True):
    """Extended user profile with RPG-specific preferences."""
    
    __tablename__ = "user_profiles"
    
    user_id: UUID = Field(foreign_key="users.id", primary_key=True, ondelete="CASCADE")
    display_name: str = Field(max_length=100)
    timezone: str = Field(default="UTC", max_length=50)
    preferred_systems: List[str] = Field(default_factory=list, sa_column=Column(JSON))
    notification_preferences: Dict[str, Any] = Field(
        default_factory=lambda: {"email": True, "browser": True},
        sa_column=Column(JSON)
    )
    bio: Optional[str] = Field(default=None)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Relationships
    user: "User" = Relationship(back_populates="profile")
    
    @field_validator('display_name')
    @classmethod
    def validate_display_name(cls, v: str) -> str:
        if not v or len(v.strip()) == 0:
            raise ValueError('Display name is required')
        if len(v.strip()) > 100:
            raise ValueError('Display name must be 100 characters or less')
        return v.strip()
    
    @field_validator('timezone')
    @classmethod
    def validate_timezone(cls, v: str) -> str:
        # Basic timezone validation - in production you'd use pytz or zoneinfo
        if not v:
            return "UTC"
        return v
    
    model_config = ConfigDict(str_strip_whitespace=True)


class OAuthAccount(SQLModel, table=True):
    """OAuth account linking for social authentication."""
    
    __tablename__ = "oauth_accounts"
    
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="users.id", ondelete="CASCADE")
    provider: str = Field(max_length=50)  # 'google', 'discord', etc.
    provider_user_id: str = Field(max_length=255)
    provider_data: Optional[Dict[str, Any]] = Field(
        default=None, 
        sa_column=Column(JSON)
    )
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Relationships
    user: "User" = Relationship(back_populates="oauth_accounts")
    
    @field_validator('provider')
    @classmethod
    def validate_provider(cls, v: str) -> str:
        allowed_providers = ['google', 'discord', 'github']  # Extensible list
        if v not in allowed_providers:
            raise ValueError(f'Provider must be one of: {allowed_providers}')
        return v.lower()
    
    @field_validator('provider_user_id')
    @classmethod
    def validate_provider_user_id(cls, v: str) -> str:
        if not v or len(v.strip()) == 0:
            raise ValueError('Provider user ID is required')
        return v.strip()
    
    model_config = ConfigDict()
    
    # Unique constraint on provider + provider_user_id
    __table_args__ = (
        UniqueConstraint('provider', 'provider_user_id', name='unique_provider_user'),
    )


class UserSession(SQLModel, table=True):
    """User session management for multi-device support."""
    
    __tablename__ = "user_sessions"
    
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="users.id", ondelete="CASCADE")
    session_token: str = Field(unique=True, max_length=255)
    device_info: Optional[Dict[str, Any]] = Field(
        default=None,
        sa_column=Column(JSON)
    )
    expires_at: datetime
    last_used_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Relationships  
    user: "User" = Relationship(back_populates="sessions")
    
    @field_validator('session_token')
    @classmethod
    def validate_session_token(cls, v: str) -> str:
        if not v or len(v.strip()) == 0:
            raise ValueError('Session token is required')
        return v.strip()
    
    def is_expired(self) -> bool:
        """Check if session is expired."""
        return datetime.now(timezone.utc) > self.expires_at
    
    model_config = ConfigDict(str_strip_whitespace=True)


# Import statements moved to __init__.py to avoid circular imports