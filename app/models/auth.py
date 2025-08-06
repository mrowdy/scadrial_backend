from sqlmodel import SQLModel, Field, Relationship
from typing import Optional
from datetime import datetime, timezone
from uuid import UUID, uuid4
from pydantic import field_validator, ConfigDict


class EmailVerificationToken(SQLModel, table=True):
    """Email verification tokens for user registration."""
    
    __tablename__ = "email_verification_tokens"
    
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="users.id", ondelete="CASCADE")
    token: str = Field(unique=True, max_length=255)
    expires_at: datetime
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    used_at: Optional[datetime] = Field(default=None)
    
    # Relationships
    user: "User" = Relationship(back_populates="email_verification_tokens")
    
    @field_validator('token')
    @classmethod
    def validate_token(cls, v: str) -> str:
        if not v or len(v.strip()) == 0:
            raise ValueError('Verification token is required')
        return v.strip()
    
    def is_expired(self) -> bool:
        """Check if token is expired."""
        return datetime.now(timezone.utc) > self.expires_at
    
    def is_used(self) -> bool:
        """Check if token has been used."""
        return self.used_at is not None
    
    def mark_as_used(self) -> None:
        """Mark token as used."""
        if not self.used_at:
            self.used_at = datetime.now(timezone.utc)
    
    def is_valid(self) -> bool:
        """Check if token is valid (not expired and not used)."""
        return not self.is_expired() and not self.is_used()
    
    model_config = ConfigDict(str_strip_whitespace=True)


class PasswordResetToken(SQLModel, table=True):
    """Password reset tokens for account recovery."""
    
    __tablename__ = "password_reset_tokens"
    
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="users.id", ondelete="CASCADE")
    token: str = Field(unique=True, max_length=255)
    expires_at: datetime
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    used_at: Optional[datetime] = Field(default=None)
    
    # Relationships
    user: "User" = Relationship(back_populates="password_reset_tokens")
    
    @field_validator('token')
    @classmethod
    def validate_token(cls, v: str) -> str:
        if not v or len(v.strip()) == 0:
            raise ValueError('Reset token is required')
        return v.strip()
    
    def is_expired(self) -> bool:
        """Check if token is expired."""
        return datetime.now(timezone.utc) > self.expires_at
    
    def is_used(self) -> bool:
        """Check if token has been used."""
        return self.used_at is not None
    
    def mark_as_used(self) -> None:
        """Mark token as used."""
        if not self.used_at:
            self.used_at = datetime.now(timezone.utc)
    
    def is_valid(self) -> bool:
        """Check if token is valid (not expired and not used)."""
        return not self.is_expired() and not self.is_used()
    
    model_config = ConfigDict(str_strip_whitespace=True)

