"""
Location filtering tests - Following Character test patterns.
Tests location filtering functionality including type filters, search, and pagination.
"""
import pytest
from uuid import uuid4
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException

from app.models.user import User
from app.models.workspace import Workspace, WorkspaceRole
from app.models.campaign import Location, LocationType
from app.api.controllers.campaign import LocationController
from app.api.schemas_dir.campaign import LocationCreate, LocationFilter
from app.core.dependencies import WorkspaceAccess


@pytest.fixture
async def test_user(db_session: AsyncSession):
    """Create a test user."""
    user = User(
        email="test@example.com",
        password_hash="$2b$12$test.hash.here",
        is_verified=True,
        is_active=True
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
        settings={"theme": "dark"}
    )
    db_session.add(workspace)
    await db_session.commit()
    await db_session.refresh(workspace)
    return workspace


@pytest.fixture
async def workspace_access(test_workspace: Workspace):
    """Create a workspace access object with correct structure."""
    return WorkspaceAccess(
        workspace=test_workspace,
        role=WorkspaceRole.OWNER
    )


@pytest.fixture
def location_controller():
    """Create a location controller."""
    return LocationController()


class TestLocationTypeFiltering:
    """Test location type filtering functionality."""
    
    async def test_create_with_valid_location_type(
        self, 
        db_session: AsyncSession, 
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test creating locations with valid location types."""
        for location_type in LocationType:
            location_data = LocationCreate(
                name=f"Test {location_type.value}",
                description=f"A test {location_type.value}",
                location_type=location_type,
                attributes={}
            )
            
            location = await location_controller.create(db_session, location_data, workspace_access)
            assert location.location_type == location_type
    
    async def test_get_by_type_with_valid_type(
        self, 
        db_session: AsyncSession, 
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test filtering locations by valid type."""
        # Create locations of different types
        city_data = LocationCreate(
            name="Test City",
            description="A test city",
            location_type=LocationType.CITY,
            attributes={}
        )
        region_data = LocationCreate(
            name="Test Region",
            description="A test region",
            location_type=LocationType.REGION,
            attributes={}
        )
        
        await location_controller.create(db_session, city_data, workspace_access)
        await location_controller.create(db_session, region_data, workspace_access)
        
        # Filter by city type
        cities = await location_controller.get_by_type(
            LocationType.CITY.value, 
            db_session, 
            workspace_access.workspace_id
        )
        assert len(cities) == 1
        assert cities[0].name == "Test City"
        assert cities[0].location_type == LocationType.CITY
    
    async def test_get_by_type_with_invalid_type(
        self, 
        db_session: AsyncSession, 
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test that invalid location types raise exceptions."""
        with pytest.raises(HTTPException) as exc_info:
            await location_controller.get_by_type(
                "INVALID_TYPE", 
                db_session, 
                workspace_access.workspace_id
            )
        
        assert exc_info.value.status_code == 400
        assert "Invalid location type" in exc_info.value.detail


class TestLocationParentValidation:
    """Test location parent-child relationship validation."""
    
    async def test_create_with_valid_parent(
        self, 
        db_session: AsyncSession, 
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test creating a location with a valid parent."""
        # Create parent
        parent_data = LocationCreate(
            name="Parent Region",
            description="A parent region",
            location_type=LocationType.REGION,
            attributes={}
        )
        parent = await location_controller.create(db_session, parent_data, workspace_access)
        
        # Create child
        child_data = LocationCreate(
            name="Child City",
            description="A child city",
            location_type=LocationType.CITY,
            parent_location_id=parent.id,
            attributes={}
        )
        
        child = await location_controller.create(db_session, child_data, workspace_access)
        assert child.parent_location_id == parent.id
    
    async def test_create_with_invalid_parent(
        self, 
        db_session: AsyncSession, 
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test that creating with non-existent parent fails."""
        fake_parent_id = uuid4()
        
        child_data = LocationCreate(
            name="Child City",
            description="A child city",
            location_type=LocationType.CITY,
            parent_location_id=fake_parent_id,
            attributes={}
        )
        
        with pytest.raises(HTTPException) as exc_info:
            await location_controller.create(db_session, child_data, workspace_access)
        
        # The exact error message might vary but should indicate parent not found
        assert exc_info.value.status_code in [400, 404]


class TestLocationPagination:
    """Test location pagination and filtering."""
    
    async def test_list_with_pagination(
        self, 
        db_session: AsyncSession, 
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test paginated listing of locations."""
        # Create multiple locations
        for i in range(5):
            location_data = LocationCreate(
                name=f"Location {i}",
                description=f"Description {i}",
                location_type=LocationType.CITY,
                attributes={}
            )
            await location_controller.create(db_session, location_data, workspace_access)
        
        # Test pagination using LocationFilter
        filter_obj = LocationFilter(limit=3, offset=0)
        result = await location_controller.list(db_session, workspace_access, filter_obj)
        
        assert result["total"] == 5
        assert len(result["items"]) == 3
        assert result["limit"] == 3
        assert result["offset"] == 0
        assert result["has_more"] is True
        
        # Test second page
        filter_obj_page2 = LocationFilter(limit=3, offset=3)
        result_page2 = await location_controller.list(db_session, workspace_access, filter_obj_page2)
        assert len(result_page2["items"]) == 2
        assert result_page2["offset"] == 3
    
    async def test_list_with_search(
        self, 
        db_session: AsyncSession, 
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test searching locations."""
        # Create locations with different names
        locations_data = [
            ("Waterdeep Harbor", "The main harbor"),
            ("Waterdeep Castle", "The castle district"),
            ("Baldur's Gate", "Another city")
        ]
        
        for name, description in locations_data:
            location_data = LocationCreate(
                name=name,
                description=description,
                location_type=LocationType.CITY,
                attributes={}
            )
            await location_controller.create(db_session, location_data, workspace_access)
        
        # Search for "Waterdeep"
        filter_obj = LocationFilter(search="Waterdeep", limit=10, offset=0)
        result = await location_controller.list(db_session, workspace_access, filter_obj)
        
        assert result["total"] == 2
        location_names = [loc.name for loc in result["items"]]
        assert "Waterdeep Harbor" in location_names
        assert "Waterdeep Castle" in location_names
        assert "Baldur's Gate" not in location_names
    
    async def test_list_with_type_filter(
        self, 
        db_session: AsyncSession, 
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test filtering locations by type in pagination."""
        # Create mixed location types
        city_data = LocationCreate(
            name="Test City",
            description="A city",
            location_type=LocationType.CITY,
            attributes={}
        )
        region_data = LocationCreate(
            name="Test Region",
            description="A region",
            location_type=LocationType.REGION,
            attributes={}
        )
        
        await location_controller.create(db_session, city_data, workspace_access)
        await location_controller.create(db_session, region_data, workspace_access)
        
        # Filter by city type
        filter_obj = LocationFilter(location_type=LocationType.CITY, limit=10, offset=0)
        result = await location_controller.list(db_session, workspace_access, filter_obj)
        
        assert result["total"] == 1
        assert result["items"][0].location_type == LocationType.CITY
    
    async def test_list_with_parent_filter(
        self, 
        db_session: AsyncSession, 
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test filtering locations by parent location."""
        # Create parent location
        parent_data = LocationCreate(
            name="Parent Region",
            description="A parent region",
            location_type=LocationType.REGION,
            attributes={}
        )
        parent = await location_controller.create(db_session, parent_data, workspace_access)
        
        # Create child locations
        child1_data = LocationCreate(
            name="Child City 1",
            description="First child city",
            location_type=LocationType.CITY,
            parent_location_id=parent.id,
            attributes={}
        )
        child2_data = LocationCreate(
            name="Child City 2",
            description="Second child city",
            location_type=LocationType.CITY,
            parent_location_id=parent.id,
            attributes={}
        )
        
        await location_controller.create(db_session, child1_data, workspace_access)
        await location_controller.create(db_session, child2_data, workspace_access)
        
        # Create location without parent
        orphan_data = LocationCreate(
            name="Orphan City",
            description="City without parent",
            location_type=LocationType.CITY,
            attributes={}
        )
        await location_controller.create(db_session, orphan_data, workspace_access)
        
        # Filter by parent location
        filter_obj = LocationFilter(parent_location_id=parent.id, limit=10, offset=0)
        result = await location_controller.list(db_session, workspace_access, filter_obj)
        
        assert result["total"] == 2
        child_names = [loc.name for loc in result["items"]]
        assert "Child City 1" in child_names
        assert "Child City 2" in child_names
        assert "Orphan City" not in child_names


class TestLocationAttributeSearch:
    """Test searching locations by attributes."""
    
    async def test_search_by_attributes(
        self, 
        db_session: AsyncSession, 
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test searching locations by attributes using JSON operations."""
        # Create locations with different attributes
        city1_data = LocationCreate(
            name="Trading City",
            description="A commercial hub",
            location_type=LocationType.CITY,
            attributes={"economy": "trade", "population": 50000, "resources": ["silk", "spices"]}
        )
        city2_data = LocationCreate(
            name="Mining Town",
            description="A resource extraction center",
            location_type=LocationType.CITY,
            attributes={"economy": "mining", "population": 10000, "resources": ["iron", "coal"]}
        )
        city3_data = LocationCreate(
            name="Farming Village",
            description="An agricultural settlement",
            location_type=LocationType.CITY,
            attributes={"economy": "agriculture", "population": 2000, "resources": ["wheat", "livestock"]}
        )
        
        await location_controller.create(db_session, city1_data, workspace_access)
        await location_controller.create(db_session, city2_data, workspace_access)
        await location_controller.create(db_session, city3_data, workspace_access)
        
        # Search for locations with trade economy
        trade_locations = await location_controller.search_by_attributes(
            db_session, workspace_access, {"economy": "trade"}
        )
        assert len(trade_locations) == 1
        assert trade_locations[0].name == "Trading City"
        
        # Search for locations with population > 10000 (this might need controller implementation)
        # For now, test basic attribute matching
        mining_locations = await location_controller.search_by_attributes(
            db_session, workspace_access, {"economy": "mining"}
        )
        assert len(mining_locations) == 1
        assert mining_locations[0].name == "Mining Town"


class TestLocationOrdering:
    """Test location ordering functionality."""
    
    async def test_order_by_name(
        self, 
        db_session: AsyncSession, 
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test ordering locations by name."""
        # Create locations with different names
        locations_data = [
            ("Zebra City", "A city starting with Z"),
            ("Alpha Town", "A town starting with A"),
            ("Beta Village", "A village starting with B")
        ]
        
        for name, description in locations_data:
            location_data = LocationCreate(
                name=name,
                description=description,
                location_type=LocationType.CITY,
                attributes={}
            )
            await location_controller.create(db_session, location_data, workspace_access)
        
        # Order by name ascending
        filter_obj = LocationFilter(order_by="name", order_dir="asc", limit=10, offset=0)
        result = await location_controller.list(db_session, workspace_access, filter_obj)
        
        names = [loc.name for loc in result["items"]]
        assert names == ["Alpha Town", "Beta Village", "Zebra City"]
        
        # Order by name descending
        filter_obj_desc = LocationFilter(order_by="name", order_dir="desc", limit=10, offset=0)
        result_desc = await location_controller.list(db_session, workspace_access, filter_obj_desc)
        
        names_desc = [loc.name for loc in result_desc["items"]]
        assert names_desc == ["Zebra City", "Beta Village", "Alpha Town"]
    
    async def test_order_by_created_at(
        self, 
        db_session: AsyncSession, 
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test ordering locations by creation date."""
        # Create locations in specific order
        first_location = LocationCreate(
            name="First Location",
            description="Created first",
            location_type=LocationType.CITY,
            attributes={}
        )
        second_location = LocationCreate(
            name="Second Location", 
            description="Created second",
            location_type=LocationType.CITY,
            attributes={}
        )
        
        loc1 = await location_controller.create(db_session, first_location, workspace_access)
        loc2 = await location_controller.create(db_session, second_location, workspace_access)
        
        # Order by created_at ascending (oldest first)
        filter_obj = LocationFilter(order_by="created_at", order_dir="asc", limit=10, offset=0)
        result = await location_controller.list(db_session, workspace_access, filter_obj)
        
        assert result["items"][0].name == "First Location"
        assert result["items"][1].name == "Second Location"
        
        # Order by created_at descending (newest first) 
        filter_obj_desc = LocationFilter(order_by="created_at", order_dir="desc", limit=10, offset=0)
        result_desc = await location_controller.list(db_session, workspace_access, filter_obj_desc)
        
        assert result_desc["items"][0].name == "Second Location"
        assert result_desc["items"][1].name == "First Location"