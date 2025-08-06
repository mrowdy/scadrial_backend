# Scadrial Database Models

# Import all models to ensure proper registration with SQLModel
from app.models.user import User, UserProfile, OAuthAccount, UserSession
from app.models.workspace import Workspace, WorkspaceMember, WorkspaceInvitation
from app.models.auth import EmailVerificationToken, PasswordResetToken
from app.models.campaign import (
    Character, Location, Session, JournalEntry, Item, Information, EntityRelationship
)

__all__ = [
    "User",
    "UserProfile", 
    "OAuthAccount",
    "UserSession",
    "Workspace",
    "WorkspaceMember",
    "WorkspaceInvitation",
    "EmailVerificationToken",
    "PasswordResetToken",
    "Character",
    "Location", 
    "Session",
    "JournalEntry",
    "Item",
    "Information",
    "EntityRelationship",
]