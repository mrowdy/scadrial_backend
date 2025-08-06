import pytest
import asyncio
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import (
    AsyncSession, 
    create_async_engine, 
    async_sessionmaker
)
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel
from sqlalchemy.ext.asyncio import AsyncEngine
import warnings

# Suppress SQLAlchemy warnings during tests
warnings.filterwarnings("ignore", category=DeprecationWarning)
warnings.filterwarnings("ignore", category=UserWarning)

# Import all models to ensure they're registered with SQLModel.metadata
from app.models.user import User, UserProfile, OAuthAccount, UserSession
from app.models.workspace import Workspace, WorkspaceMember, WorkspaceInvitation
from app.models.auth import EmailVerificationToken, PasswordResetToken
from app.models.campaign import (
    Character, Location, Session, JournalEntry, Item, Information, EntityRelationship
)


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    policy = asyncio.get_event_loop_policy()
    loop = policy.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="function")
async def async_engine() -> AsyncGenerator[AsyncEngine, None]:
    """Create a fresh test database engine for each test function."""
    # Create test engine with in-memory SQLite for each test
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
        poolclass=StaticPool,
        connect_args={
            "check_same_thread": False,
        },
    )
    
    # Create all tables for this test
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
    
    yield engine
    await engine.dispose()


@pytest.fixture
async def db_session(async_engine: AsyncEngine) -> AsyncGenerator[AsyncSession, None]:
    """Create a test database session with proper transaction isolation."""
    # Create a connection to manage manually
    connection = await async_engine.connect()
    
    # Start a transaction
    transaction = await connection.begin()
    
    # Create session bound to this connection
    session = AsyncSession(
        bind=connection,
        expire_on_commit=False,  # Keep objects accessible after commit
    )
    
    try:
        yield session
    finally:
        await session.close()
        # Always rollback the transaction to ensure test isolation
        await transaction.rollback()
        await connection.close()


@pytest.fixture
def sample_user_data():
    """Sample user data for testing."""
    return {
        "email": "test@example.com",
        "password_hash": "$2b$12$test.hash.here",
        "is_verified": True,
        "is_active": True,
    }


@pytest.fixture  
def sample_profile_data():
    """Sample user profile data for testing."""
    return {
        "display_name": "Test User",
        "timezone": "UTC",
        "preferred_systems": ["D&D 5e", "Pathfinder 2e"],
        "notification_preferences": {"email": True, "browser": True},
        "bio": "A test user for the system",
    }


@pytest.fixture
def sample_workspace_data():
    """Sample workspace data for testing."""
    return {
        "name": "Test Workspace",
        "description": "A test workspace for RPG campaigns",
        "settings": {"theme": "dark", "timezone": "UTC"},
    }


@pytest.fixture
async def test_user(db_session: AsyncSession, sample_user_data):
    """Create a test user."""
    user = User(**sample_user_data)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    # Ensure the user ID is loaded
    _ = user.id
    return user


@pytest.fixture
async def test_workspace(db_session: AsyncSession, test_user: User, sample_workspace_data):
    """Create a test workspace."""
    workspace = Workspace(owner_id=test_user.id, **sample_workspace_data)
    db_session.add(workspace)
    await db_session.commit()
    await db_session.refresh(workspace)
    # Ensure the workspace ID is loaded
    _ = workspace.id
    return workspace


@pytest.fixture
async def workspace_access_factory():
    """Factory for creating WorkspaceAccess objects with proper signature."""
    from app.core.dependencies import WorkspaceAccess
    from app.models.workspace import WorkspaceRole
    
    def create_workspace_access(workspace, role_name: str = "owner"):
        # Convert string role to enum
        if isinstance(role_name, str):
            role = WorkspaceRole[role_name.upper()]
        else:
            role = role_name
        return WorkspaceAccess(workspace, role)
    
    return create_workspace_access


@pytest.fixture
async def isolated_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Create an isolated database session for tests that need full database isolation."""
    # Create a completely isolated engine and session
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    
    try:
        # Create tables for this isolated session
        async with engine.begin() as conn:
            await conn.run_sync(SQLModel.metadata.create_all)
        
        # Create session factory
        async_session_factory = async_sessionmaker(
            bind=engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
        
        async with async_session_factory() as session:
            yield session
    finally:
        await engine.dispose()