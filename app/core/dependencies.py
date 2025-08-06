from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select
from typing import Optional
from uuid import UUID
try:
    import redis.asyncio as redis
except ImportError:
    import fakeredis.aioredis as redis

from app.database.connection import get_session
from app.core.security import security
from app.core.config import settings
from app.models.user import User
from app.models.workspace import Workspace, WorkspaceMember, WorkspaceRole


# Database dependency
async def get_db() -> AsyncSession:
    """Get database session dependency."""
    async for session in get_session():
        yield session


# HTTP Bearer for JWT token extraction
bearer_scheme = HTTPBearer(auto_error=False)

# Redis connection for session management
redis_client: Optional[redis.Redis] = None


async def get_redis() -> redis.Redis:
    """Get Redis client instance."""
    global redis_client
    if redis_client is None:
        try:
            # Try real Redis first
            redis_client = redis.from_url(settings.redis_url)
            # Test the connection
            await redis_client.ping()
        except Exception:
            # Fall back to fake Redis for development
            try:
                import fakeredis.aioredis as fakeredis
                redis_client = fakeredis.FakeRedis()
            except ImportError:
                # If fakeredis not available, use None and handle gracefully
                redis_client = None
    return redis_client


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_session)
) -> User:
    """Get current authenticated user from JWT token."""
    
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    if not credentials:
        raise credentials_exception
    
    # Verify JWT token
    payload = security.verify_token(credentials.credentials, token_type="access")
    if payload is None:
        raise credentials_exception
    
    user_id_str: str = payload.get("sub")
    if user_id_str is None:
        raise credentials_exception
    
    # Convert string UUID to UUID object
    try:
        user_id = UUID(user_id_str)
    except (ValueError, TypeError):
        raise credentials_exception
    
    # Get user from database
    statement = select(User).where(User.id == user_id)
    result = await db.execute(statement)
    user = result.scalar_one_or_none()
    
    if user is None:
        raise credentials_exception
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled"
        )
    
    return user


async def get_current_verified_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """Get current user and ensure they are verified."""
    if not current_user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email verification required"
        )
    return current_user


async def check_rate_limit(
    request: Request,
    identifier: str,
    limit: int,
    window_seconds: int = 900  # 15 minutes default
) -> None:
    """Check rate limiting for an identifier (IP, user, etc.)."""
    redis_conn = await get_redis()
    
    # If Redis is not available, skip rate limiting (fail open)
    if redis_conn is None:
        return
    
    key = f"rate_limit:{identifier}:{request.url.path}"
    
    try:
        current = await redis_conn.get(key)
        if current is None:
            # First request, set counter
            await redis_conn.setex(key, window_seconds, 1)
        else:
            current_count = int(current)
            if current_count >= limit:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Rate limit exceeded. Try again later."
                )
            # Increment counter
            await redis_conn.incr(key)
    except Exception:
        # If Redis is down or any error occurs, allow the request (fail open)
        pass


async def check_auth_rate_limit(request: Request) -> None:
    """Check rate limiting for authentication endpoints."""
    client_ip = request.client.host if request.client else "unknown"
    await check_rate_limit(
        request, 
        client_ip, 
        settings.auth_rate_limit_per_15min, 
        900  # 15 minutes
    )


class WorkspaceAccess:
    """Represents a user's access to a workspace."""
    
    def __init__(self, workspace: Workspace, role: WorkspaceRole):
        self.workspace = workspace
        self.workspace_id = workspace.id  # Store ID directly to avoid lazy loading
        self.role = role
    
    def can_read(self) -> bool:
        """Check if user can read workspace content."""
        return True  # All workspace members can read
    
    def can_write(self) -> bool:
        """Check if user can write/modify workspace content."""
        return self.role in [WorkspaceRole.OWNER, WorkspaceRole.GM]
    
    def can_manage(self) -> bool:
        """Check if user can manage workspace settings and members."""
        return self.role == WorkspaceRole.OWNER


async def get_workspace_access(
    workspace_id: UUID,
    current_user: User = Depends(get_current_verified_user),
    db: AsyncSession = Depends(get_session)
) -> WorkspaceAccess:
    """Get workspace access for current user with role-based permissions."""
    
    # First check if user owns the workspace
    workspace_query = select(Workspace).where(
        Workspace.id == workspace_id,
        Workspace.owner_id == current_user.id
    )
    result = await db.execute(workspace_query)
    workspace = result.scalar_one_or_none()
    
    if workspace:
        return WorkspaceAccess(workspace, WorkspaceRole.OWNER)
    
    # Check if user is a member of the workspace
    member_query = select(WorkspaceMember, Workspace).join(
        Workspace, WorkspaceMember.workspace_id == Workspace.id
    ).where(
        WorkspaceMember.workspace_id == workspace_id,
        WorkspaceMember.user_id == current_user.id,
        WorkspaceMember.is_active == True
    )
    result = await db.execute(member_query)
    member_workspace = result.first()
    
    if member_workspace:
        member, workspace = member_workspace
        return WorkspaceAccess(workspace, member.role)
    
    # User has no access to this workspace
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Access denied to this workspace"
    )


async def get_workspace_write_access(
    workspace_id: UUID,
    current_user: User = Depends(get_current_verified_user),
    db: AsyncSession = Depends(get_session)
) -> WorkspaceAccess:
    """Get workspace access and ensure user has write permissions."""
    workspace_access = await get_workspace_access(workspace_id, current_user, db)
    
    if not workspace_access.can_write():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Write access denied to this workspace"
        )
    
    return workspace_access


async def get_workspace_manage_access(
    workspace_id: UUID,
    current_user: User = Depends(get_current_verified_user),
    db: AsyncSession = Depends(get_session)
) -> WorkspaceAccess:
    """Get workspace access and ensure user has management permissions."""
    workspace_access = await get_workspace_access(workspace_id, current_user, db)
    
    if not workspace_access.can_manage():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Management access denied to this workspace"
        )
    
    return workspace_access


def create_workspace_dependency(require_write: bool = False, require_manage: bool = False):
    """Create a workspace dependency with specific permission requirements."""
    if require_manage:
        return Depends(get_workspace_manage_access)
    elif require_write:
        return Depends(get_workspace_write_access) 
    else:
        return Depends(get_workspace_access)