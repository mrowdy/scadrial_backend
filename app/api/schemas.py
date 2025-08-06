from pydantic import BaseModel, EmailStr, field_validator, ConfigDict
from typing import Optional, List
from datetime import datetime
from uuid import UUID


# Authentication Schemas
class UserRegister(BaseModel):
    """Schema for user registration."""
    email: EmailStr
    password: str
    display_name: Optional[str] = None
    timezone: Optional[str] = "UTC"
    preferred_systems: Optional[List[str]] = []
    
    @field_validator('password')
    @classmethod
    def validate_password(cls, v: str) -> str:
        from app.core.security import security
        is_valid, errors = security.validate_password_strength(v)
        if not is_valid:
            raise ValueError(f"Password validation failed: {', '.join(errors)}")
        return v
    
    @field_validator('display_name')
    @classmethod
    def validate_display_name(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            if len(v.strip()) == 0:
                raise ValueError('Display name cannot be empty if provided')
            if len(v.strip()) > 100:
                raise ValueError('Display name must be 100 characters or less')
            return v.strip()
        return v


class UserLogin(BaseModel):
    """Schema for user login."""
    email: EmailStr
    password: str
    remember_me: bool = False


class TokenResponse(BaseModel):
    """Schema for token response."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: "UserResponse"


class RefreshTokenRequest(BaseModel):
    """Schema for refresh token request."""
    refresh_token: str


class ForgotPasswordRequest(BaseModel):
    """Schema for forgot password request."""
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    """Schema for password reset request."""
    token: str
    new_password: str
    
    @field_validator('new_password')
    @classmethod
    def validate_password(cls, v: str) -> str:
        from app.core.security import security
        is_valid, errors = security.validate_password_strength(v)
        if not is_valid:
            raise ValueError(f"Password validation failed: {', '.join(errors)}")
        return v


# User Response Schemas
class UserResponse(BaseModel):
    """Schema for user response."""
    id: UUID
    email: str
    is_verified: bool
    is_active: bool
    created_at: datetime
    profile: Optional["UserProfileResponse"] = None
    
    model_config = ConfigDict(from_attributes=True)


class UserProfileResponse(BaseModel):
    """Schema for user profile response."""
    display_name: str
    timezone: str
    preferred_systems: List[str]
    notification_preferences: dict
    bio: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


class UserProfileUpdate(BaseModel):
    """Schema for user profile update."""
    display_name: Optional[str] = None
    timezone: Optional[str] = None
    preferred_systems: Optional[List[str]] = None
    notification_preferences: Optional[dict] = None
    bio: Optional[str] = None
    
    @field_validator('display_name')
    @classmethod
    def validate_display_name(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            if len(v.strip()) == 0:
                raise ValueError('Display name cannot be empty')
            if len(v.strip()) > 100:
                raise ValueError('Display name must be 100 characters or less')
            return v.strip()
        return v


# Session Management Schemas
class SessionResponse(BaseModel):
    """Schema for session response."""
    id: UUID
    device_info: Optional[dict] = None
    last_used_at: datetime
    expires_at: datetime
    is_current: bool = False
    is_active: bool = True
    created_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


class SessionListResponse(BaseModel):
    """Schema for session list response."""
    sessions: List[SessionResponse]
    total: int


# Generic Response Schemas
class MessageResponse(BaseModel):
    """Schema for simple message responses."""
    message: str


class ErrorResponse(BaseModel):
    """Schema for error responses."""
    error: str
    details: Optional[dict] = None


class HealthCheckResponse(BaseModel):
    """Schema for health check response."""
    status: str
    timestamp: datetime
    version: str = "1.0.0"


# Email Verification Schema
class EmailVerificationRequest(BaseModel):
    """Schema for email verification request."""
    token: str