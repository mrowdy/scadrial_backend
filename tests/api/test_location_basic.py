import pytest
from uuid import uuid4, UUID
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timezone

from app.models.user import User
from app.models.workspace import Workspace
from app.models.campaign import Location, LocationType
from app.api.controllers.campaign import LocationController
from app.api.schemas_dir.campaign import LocationCreate, LocationUpdate, LocationFilter
from app.core.dependencies import WorkspaceAccess


@pytest.fixture
async def test_user(db_session: AsyncSession):
    """Create a test user."""
    user = User(
        email="test@example.com",
        password_hash="$2b$12$test.hash.here",
        is_verified=True,
        is_active=True,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
async def test_workspace(db_session: AsyncSession, test_user: User):
    """Create a test workspace."""
    workspace = Workspace(
        name="Test Campaign",
        description="A test campaign workspace",
        owner_id=test_user.id,
        settings={"theme": "dark"},
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    db_session.add(workspace)
    await db_session.commit()
    await db_session.refresh(workspace)
    return workspace


@pytest.fixture
async def workspace_access(test_workspace):
    """Create WorkspaceAccess instance for testing."""
    from app.models.workspace import WorkspaceRole
    return WorkspaceAccess(workspace=test_workspace, role=WorkspaceRole.OWNER)


@pytest.fixture
async def sample_location_data():
    """Sample location data for testing."""
    return {
        "name": "Test City",
        "description": "A test city for testing",
        "location_type": LocationType.CITY,
        "attributes": {"population": 1000, "ruler": "Mayor Test"}
    }


class TestLocationBasic:
    """Basic tests for Location functionality."""

    async def test_create_location_controller(self, db_session, test_workspace):
        """Test creating a LocationController instance."""
        controller = LocationController(db_session, test_workspace.id)
        assert controller.model == Location
        assert controller.db == db_session
        assert controller.workspace_id == test_workspace.id

    async def test_create_location_basic(self, db_session, workspace_access, sample_location_data):
        """Test basic location creation."""
        controller = LocationController()
        location_create = LocationCreate(**sample_location_data)
        
        location = await controller.create(db_session, location_create, workspace_access)
        
        assert location.id is not None
        assert location.name == sample_location_data["name"]
        assert location.description == sample_location_data["description"]
        assert location.location_type == sample_location_data["location_type"]
        assert location.workspace_id == workspace_access.workspace_id
        assert location.parent_location_id is None
        assert location.attributes == sample_location_data["attributes"]
        assert location.created_at is not None
        assert location.deleted_at is None

    async def test_get_location(self, db_session, workspace_access, sample_location_data):
        """Test retrieving a location by ID."""
        controller = LocationController()
        
        # Create location first
        location_create = LocationCreate(**sample_location_data)
        created_location = await controller.create(db_session, location_create, workspace_access)
        
        # Retrieve location
        retrieved_location = await controller.get(db_session, created_location.id, workspace_access)
        
        assert retrieved_location is not None
        assert retrieved_location.id == created_location.id
        assert retrieved_location.name == sample_location_data["name"]

    async def test_update_location(self, db_session, workspace_access, sample_location_data):
        """Test updating a location."""
        controller = LocationController()
        
        # Create location first
        location_create = LocationCreate(**sample_location_data)
        created_location = await controller.create(db_session, location_create, workspace_access)
        original_updated_at = created_location.updated_at
        
        # Update location
        update_data = LocationUpdate(
            name="Updated Test City",
            description="An updated test city"
        )
        
        updated_location = await controller.update(
            db_session, created_location.id, update_data, workspace_access
        )
        
        assert updated_location.name == "Updated Test City"
        assert updated_location.description == "An updated test city"
        assert updated_location.updated_at >= original_updated_at

    async def test_delete_location(self, db_session, workspace_access, sample_location_data):
        """Test soft deleting a location."""
        controller = LocationController()
        
        # Create location first
        location_create = LocationCreate(**sample_location_data)
        created_location = await controller.create(db_session, location_create, workspace_access)
        
        # Store ID to avoid lazy loading issues
        location_id = created_location.id
        
        # Delete location (soft delete)
        success = await controller.delete(
            db_session, location_id, workspace_access, soft_delete=True
        )
        
        assert success is True
        
        # Verify location is soft deleted (not returned in normal queries)
        retrieved_location = await controller.get(db_session, location_id, workspace_access)
        assert retrieved_location is None

    async def test_list_locations(self, db_session, workspace_access):
        """Test listing locations with filtering."""
        controller = LocationController()
        
        # Create multiple locations of different types
        locations_data = [
            {"name": "Capital City", "description": "Main city", "location_type": LocationType.CITY},
            {"name": "Dark Dungeon", "description": "Scary place", "location_type": LocationType.DUNGEON},
            {"name": "Mystic Region", "description": "Magical area", "location_type": LocationType.REGION}
        ]
        
        created_locations = []
        for data in locations_data:
            location_create = LocationCreate(**data)
            location = await controller.create(db_session, location_create, workspace_access)
            created_locations.append(location)
        
        # Test basic listing
        basic_filter = LocationFilter(limit=50, offset=0)
        results = await controller.list(db_session, workspace_access, basic_filter)
        
        assert results["total"] >= 3
        assert len(results["items"]) >= 3
        
        # Test filtering by location type
        city_filter = LocationFilter(location_type=LocationType.CITY, limit=50, offset=0)
        city_results = await controller.list(db_session, workspace_access, city_filter)
        
        assert city_results["total"] >= 1
        assert all(item.location_type == LocationType.CITY for item in city_results["items"])

    async def test_parent_child_relationship(self, db_session, workspace_access):
        """Test parent-child location relationships."""
        controller = LocationController()
        
        # Create parent location
        parent_data = {
            "name": "Kingdom",
            "description": "A great kingdom",
            "location_type": LocationType.REGION
        }
        parent_create = LocationCreate(**parent_data)
        parent = await controller.create(db_session, parent_create, workspace_access)
        
        # Store parent ID to avoid lazy loading issues
        parent_id = parent.id
        
        # Create child location
        child_data = {
            "name": "Capital City",
            "description": "The capital of the kingdom",
            "location_type": LocationType.CITY,
            "parent_location_id": parent_id
        }
        child_create = LocationCreate(**child_data)
        child = await controller.create(db_session, child_create, workspace_access)
        
        # Store child ID to avoid lazy loading issues
        child_id = child.id
        
        assert child.parent_location_id == parent_id
        
        # Test getting children
        children = await controller.get_children(db_session, parent_id, workspace_access)
        assert len(children) == 1
        assert children[0].id == child_id

    async def test_location_validation_invalid_parent(self, db_session, workspace_access):
        """Test that creating location with non-existent parent fails."""
        controller = LocationController()
        
        invalid_parent_id = uuid4()
        child_data = {
            "name": "Orphan City",
            "description": "A city without a valid parent",
            "location_type": LocationType.CITY,
            "parent_location_id": invalid_parent_id
        }
        child_create = LocationCreate(**child_data)
        
        with pytest.raises(Exception):  # Should raise HTTPException
            await controller.create(db_session, child_create, workspace_access)

    async def test_get_location_stats(self, db_session, workspace_access):
        """Test getting location statistics."""
        controller = LocationController()
        
        # Create some locations
        locations_data = [
            {"name": "City 1", "location_type": LocationType.CITY},
            {"name": "City 2", "location_type": LocationType.CITY},
            {"name": "Dungeon 1", "location_type": LocationType.DUNGEON}
        ]
        
        for data in locations_data:
            location_create = LocationCreate(**data)
            await controller.create(db_session, location_create, workspace_access)
        
        stats = await controller.get_location_stats(db_session, workspace_access)
        
        assert stats["total_locations"] >= 3
        assert stats["by_type"]["city"] >= 2
        assert stats["by_type"]["dungeon"] >= 1
        assert "most_recent" in stats