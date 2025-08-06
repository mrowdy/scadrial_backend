"""
Comprehensive tests for Location implementation - Following Character test patterns.
Tests the complete location functionality including CRUD, filtering, validation, and API endpoints.
"""
import pytest
from uuid import uuid4, UUID
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException
from datetime import datetime, timezone

from app.models.user import User
from app.models.workspace import Workspace, WorkspaceRole
from app.models.campaign import Location, LocationType
from app.api.controllers.campaign import LocationController
from app.api.schemas_dir.campaign import (
    LocationCreate, 
    LocationUpdate, 
    LocationFilter
)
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


class TestLocationCRUDOperations:
    """Test Location CRUD operations using new EntityController patterns."""
    
    async def test_create_location_with_workspace_access(
        self, 
        db_session: AsyncSession, 
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test location creation using new EntityController pattern."""
        location_data = LocationCreate(
            name="Waterdeep", 
            description="The City of Splendors",
            location_type=LocationType.CITY,
            attributes={"population": 130000, "ruler": "Lord Laeral Silverhand"}
        )
        
        location = await location_controller.create(
            db_session, location_data, workspace_access
        )
        
        assert location.name == "Waterdeep"
        assert location.location_type == LocationType.CITY
        assert location.workspace_id == workspace_access.workspace_id
        assert location.attributes == {"population": 130000, "ruler": "Lord Laeral Silverhand"}
        assert location.created_at is not None
        assert location.updated_at is not None
        assert location.deleted_at is None
    
    async def test_get_location_by_id(
        self, 
        db_session: AsyncSession,
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test retrieving location by ID."""
        # Create a location first
        location_data = LocationCreate(
            name="Neverwinter",
            description="The Jewel of the North",
            location_type=LocationType.CITY,
            attributes={"population": 50000, "ruler": "Lord Dagult Neverember"}
        )
        
        created_location = await location_controller.create(
            db_session, location_data, workspace_access
        )
        
        # Retrieve the location
        retrieved_location = await location_controller.get(
            db_session, created_location.id, workspace_access
        )
        
        assert retrieved_location is not None
        assert retrieved_location.id == created_location.id
        assert retrieved_location.name == "Neverwinter"
        assert retrieved_location.location_type == LocationType.CITY
    
    async def test_get_nonexistent_location(
        self,
        db_session: AsyncSession,
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test retrieving nonexistent location returns None."""
        nonexistent_id = uuid4()
        location = await location_controller.get(
            db_session, nonexistent_id, workspace_access
        )
        assert location is None
    
    async def test_get_required_location_not_found(
        self,
        db_session: AsyncSession,
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test get_required raises HTTPException for nonexistent location."""
        nonexistent_id = uuid4()
        
        with pytest.raises(HTTPException) as exc_info:
            await location_controller.get_required(
                db_session, nonexistent_id, workspace_access
            )
        
        assert exc_info.value.status_code == 404
        assert "not found" in exc_info.value.detail.lower()
    
    async def test_update_location(
        self,
        db_session: AsyncSession,
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test updating location."""
        # Create location
        location_data = LocationCreate(
            name="Original Name",
            description="Original description",
            location_type=LocationType.CITY,
            attributes={"population": 1000}
        )
        
        location = await location_controller.create(
            db_session, location_data, workspace_access
        )
        original_updated_at = location.updated_at
        
        # Update location
        update_data = LocationUpdate(
            name="Updated Name",
            description="Updated description",
            attributes={"population": 5000, "status": "thriving"}
        )
        
        updated_location = await location_controller.update(
            db_session, location.id, update_data, workspace_access
        )
        
        assert updated_location.name == "Updated Name"
        assert updated_location.description == "Updated description"
        assert updated_location.attributes == {"population": 5000, "status": "thriving"}
        assert updated_location.location_type == LocationType.CITY  # Unchanged
        assert updated_location.updated_at > original_updated_at
    
    async def test_soft_delete_location(
        self,
        db_session: AsyncSession,
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test soft deleting location."""
        # Create location
        location_data = LocationCreate(
            name="To Be Deleted",
            location_type=LocationType.BUILDING,
            attributes={}
        )
        
        location = await location_controller.create(
            db_session, location_data, workspace_access
        )
        location_id = location.id  # Store ID before delete operation
        
        # Soft delete
        result = await location_controller.delete(
            db_session, location_id, workspace_access, soft_delete=True
        )
        
        assert result is True
        
        # Verify location is soft deleted (not retrievable normally)
        retrieved = await location_controller.get(
            db_session, location_id, workspace_access
        )
        assert retrieved is None
    
    async def test_hard_delete_location(
        self,
        db_session: AsyncSession,
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test hard deleting location."""
        # Create location
        location_data = LocationCreate(
            name="To Be Hard Deleted",
            location_type=LocationType.DUNGEON,
            attributes={}
        )
        
        location = await location_controller.create(
            db_session, location_data, workspace_access
        )
        location_id = location.id  # Store ID before delete operation
        
        # Hard delete
        result = await location_controller.delete(
            db_session, location_id, workspace_access, soft_delete=False
        )
        
        assert result is True
        
        # Verify location is completely gone
        retrieved = await location_controller.get(
            db_session, location_id, workspace_access
        )
        assert retrieved is None


class TestLocationFiltering:
    """Test location filtering and type-specific functionality."""
    
    async def test_list_locations_with_pagination(
        self,
        db_session: AsyncSession,
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test listing locations with pagination."""
        # Create multiple locations
        locations_data = [
            LocationCreate(name=f"Location {i}", location_type=LocationType.CITY, attributes={})
            for i in range(5)
        ]
        
        for loc_data in locations_data:
            await location_controller.create(db_session, loc_data, workspace_access)
        
        # Test pagination
        filter_obj = LocationFilter(limit=3, offset=0)
        result = await location_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert len(result["items"]) == 3
        assert result["total"] == 5
        assert result["has_more"] is True
        assert result["limit"] == 3
        assert result["offset"] == 0
    
    async def test_filter_by_location_type(
        self,
        db_session: AsyncSession,
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test filtering locations by type."""
        # Create locations of different types
        city_data = LocationCreate(name="City 1", location_type=LocationType.CITY, attributes={})
        region_data = LocationCreate(name="Region 1", location_type=LocationType.REGION, attributes={})
        building_data = LocationCreate(name="Building 1", location_type=LocationType.BUILDING, attributes={})
        
        await location_controller.create(db_session, city_data, workspace_access)
        await location_controller.create(db_session, region_data, workspace_access)
        await location_controller.create(db_session, building_data, workspace_access)
        
        # Filter by CITY type
        filter_obj = LocationFilter(location_type=LocationType.CITY)
        result = await location_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert len(result["items"]) == 1
        assert result["items"][0].location_type == LocationType.CITY
        assert result["items"][0].name == "City 1"
    
    async def test_search_locations(
        self,
        db_session: AsyncSession,
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test searching locations by name and description."""
        # Create locations with different names and descriptions
        loc1_data = LocationCreate(
            name="Mystical Forest", 
            description="An ancient magical woodland", 
            location_type=LocationType.REGION,
            attributes={}
        )
        loc2_data = LocationCreate(
            name="Trading Post", 
            description="A busy forest outpost", 
            location_type=LocationType.BUILDING,
            attributes={}
        )
        loc3_data = LocationCreate(
            name="Dragon's Lair", 
            description="Home of an ancient forest dragon", 
            location_type=LocationType.DUNGEON,
            attributes={}
        )
        
        await location_controller.create(db_session, loc1_data, workspace_access)
        await location_controller.create(db_session, loc2_data, workspace_access)
        await location_controller.create(db_session, loc3_data, workspace_access)
        
        # Search for "forest" (should match name and description)
        filter_obj = LocationFilter(search="forest")
        result = await location_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert len(result["items"]) == 3  # All three mention forest
        names = [loc.name for loc in result["items"]]
        assert "Mystical Forest" in names
        assert "Trading Post" in names
        assert "Dragon's Lair" in names
    
    async def test_location_ordering(
        self,
        db_session: AsyncSession,
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test location ordering options."""
        # Create locations with different names and creation times
        loc1_data = LocationCreate(name="Zebra City", location_type=LocationType.CITY, attributes={})
        loc2_data = LocationCreate(name="Alpha Town", location_type=LocationType.CITY, attributes={})
        
        await location_controller.create(db_session, loc1_data, workspace_access)
        await location_controller.create(db_session, loc2_data, workspace_access)
        
        # Test alphabetical ordering
        filter_obj = LocationFilter(order_by="name", order_dir="asc")
        result = await location_controller.list(
            db_session, workspace_access, filter_obj
        )
        
        assert len(result["items"]) == 2
        assert result["items"][0].name == "Alpha Town"
        assert result["items"][1].name == "Zebra City"


class TestLocationValidation:
    """Test location validation rules."""
    
    async def test_location_attributes_flexibility(
        self, 
        db_session: AsyncSession,
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test that location attributes support flexible JSON data."""
        complex_attributes = {
            "demographics": {"population": 25000, "races": ["human", "dwarf", "halfling"]},
            "government": {"type": "council", "leader": "Mayor Brightblade"},
            "districts": [
                {"name": "Market District", "specialty": "trade"},
                {"name": "Temple District", "specialty": "religion"},
                {"name": "Noble Quarter", "specialty": "politics"}
            ],
            "defenses": {"walls": True, "guard_count": 200, "magical_wards": ["detection", "alarm"]},
            "economy": {"primary_industry": "trade", "exports": ["textiles", "crafts", "food"]},
            "climate": "temperate"
        }
        
        location_data = LocationCreate(
            name="Complex City",
            description="A city with complex attributes",
            location_type=LocationType.CITY,
            attributes=complex_attributes
        )
        
        location = await location_controller.create(db_session, location_data, workspace_access)
        
        assert location.attributes == complex_attributes
        assert location.attributes["demographics"]["population"] == 25000
        assert "trade" in location.attributes["districts"][0]["specialty"]
        assert location.attributes["defenses"]["walls"] is True


class TestLocationTypeFeatures:
    """Test location type-specific features and methods."""
    
    async def test_get_by_type_method(
        self, 
        db_session: AsyncSession,
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test get_by_type method for location filtering."""
        # Create locations of different types
        city_data = LocationCreate(name="Test City", location_type=LocationType.CITY, attributes={})
        region_data = LocationCreate(name="Test Region", location_type=LocationType.REGION, attributes={})
        
        await location_controller.create(db_session, city_data, workspace_access)
        await location_controller.create(db_session, region_data, workspace_access)
        
        # Get cities only using method parameter
        cities = await location_controller.get_by_type(
            LocationType.CITY.value, 
            db_session, 
            workspace_access.workspace_id
        )
        assert len(cities) == 1
        assert cities[0].name == "Test City"
        assert cities[0].location_type == LocationType.CITY
    
    async def test_invalid_location_type_handling(
        self, 
        db_session: AsyncSession,
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test handling of invalid location type in get_by_type."""
        with pytest.raises(HTTPException) as exc_info:
            await location_controller.get_by_type(
                "invalid_type", 
                db_session, 
                workspace_access.workspace_id
            )
        
        assert exc_info.value.status_code == 400
        assert "Invalid location type" in exc_info.value.detail
    
    async def test_all_location_types_supported(
        self, 
        db_session: AsyncSession,
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test that all location types can be created."""
        for loc_type in LocationType:
            loc_data = LocationCreate(
                name=f"Test {loc_type.value}",
                location_type=loc_type,
                attributes={"type_test": True}
            )
            
            location = await location_controller.create(db_session, loc_data, workspace_access)
            assert location.location_type == loc_type
            assert location.attributes["type_test"] is True


class TestLocationWorkspaceIsolation:
    """Test location workspace isolation and access control."""
    
    async def test_location_workspace_isolation(
        self,
        db_session: AsyncSession,
        test_user: User
    ):
        """Test that locations are isolated by workspace."""
        # Create two workspaces
        workspace1 = Workspace(name="Workspace 1", owner_id=test_user.id, settings={})
        workspace2 = Workspace(name="Workspace 2", owner_id=test_user.id, settings={})
        
        db_session.add(workspace1)
        db_session.add(workspace2)
        await db_session.commit()
        await db_session.refresh(workspace1)
        await db_session.refresh(workspace2) 
        
        # Create workspace access objects
        access1 = WorkspaceAccess(workspace=workspace1, role=WorkspaceRole.OWNER)
        access2 = WorkspaceAccess(workspace=workspace2, role=WorkspaceRole.OWNER)
        
        controller = LocationController()
        
        # Create location in workspace 1
        loc_data = LocationCreate(name="Isolated Location", location_type=LocationType.CITY, attributes={})
        loc1 = await controller.create(db_session, loc_data, access1)
        
        # Try to access from workspace 2 - should not find it
        retrieved = await controller.get(db_session, loc1.id, access2)
        assert retrieved is None
    
    async def test_count_locations(
        self,
        db_session: AsyncSession,
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test counting locations in workspace."""
        # Initially no locations
        count = await location_controller.count(db_session, workspace_access)
        assert count == 0
        
        # Create some locations
        for i in range(3):
            loc_data = LocationCreate(
                name=f"Location {i}", 
                location_type=LocationType.CITY, 
                attributes={}
            )
            await location_controller.create(db_session, loc_data, workspace_access)
        
        # Count should be 3
        count = await location_controller.count(db_session, workspace_access)
        assert count == 3
        
        # Soft delete one location
        loc_data = LocationCreate(name="To Delete", location_type=LocationType.REGION, attributes={})
        loc_to_delete = await location_controller.create(db_session, loc_data, workspace_access)
        await location_controller.delete(db_session, loc_to_delete.id, workspace_access, soft_delete=True)
        
        # Count should still be 3 (excluding deleted)
        count = await location_controller.count(db_session, workspace_access)
        assert count == 3
        
        # Count with deleted included should be 4
        count_with_deleted = await location_controller.count(db_session, workspace_access, include_deleted=True)
        assert count_with_deleted == 4
    
    async def test_restore_soft_deleted_location(
        self,
        db_session: AsyncSession,
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test restoring a soft-deleted location."""
        # Create and soft delete location
        loc_data = LocationCreate(name="To Restore", location_type=LocationType.BUILDING, attributes={})
        location = await location_controller.create(db_session, loc_data, workspace_access)
        location_id = location.id  # Store ID before delete operation
        
        await location_controller.delete(db_session, location_id, workspace_access, soft_delete=True)
        
        # Verify it's deleted
        retrieved = await location_controller.get(db_session, location_id, workspace_access)
        assert retrieved is None
        
        # Restore it
        restored = await location_controller.restore(db_session, location_id, workspace_access)
        assert restored.name == "To Restore"
        assert restored.deleted_at is None
        
        # Should be retrievable again
        retrieved_after_restore = await location_controller.get(db_session, location_id, workspace_access)
        assert retrieved_after_restore is not None
        assert retrieved_after_restore.name == "To Restore"


class TestLocationHierarchy:
    """Test location hierarchy functionality."""
    
    async def test_create_location_with_parent(
        self,
        db_session: AsyncSession,
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test creating a location with parent relationship."""
        # Create parent location first
        parent_data = LocationCreate(
            name="Sword Coast",
            description="The western coast of Faerûn",
            location_type=LocationType.REGION,
            attributes={}
        )
        parent = await location_controller.create(db_session, parent_data, workspace_access)
        
        # Create child location
        child_data = LocationCreate(
            name="Waterdeep",
            description="The City of Splendors",
            location_type=LocationType.CITY,
            parent_location_id=parent.id,
            attributes={"population": 130000}
        )
        
        child = await location_controller.create(db_session, child_data, workspace_access)
        assert child.name == "Waterdeep"
        assert child.parent_location_id == parent.id
        assert child.location_type == LocationType.CITY
    
    async def test_get_location_children(
        self,
        db_session: AsyncSession,
        location_controller: LocationController,
        workspace_access: WorkspaceAccess
    ):
        """Test getting child locations."""
        # Create parent
        parent_data = LocationCreate(
            name="Sword Coast",
            description="The western coast",
            location_type=LocationType.REGION,
            attributes={}
        )
        parent = await location_controller.create(db_session, parent_data, workspace_access)
        
        # Create multiple children
        cities = ["Waterdeep", "Baldur's Gate", "Neverwinter"]
        for city_name in cities:
            child_data = LocationCreate(
                name=city_name,
                description=f"The city of {city_name}",
                location_type=LocationType.CITY,
                parent_location_id=parent.id,
                attributes={}
            )
            await location_controller.create(db_session, child_data, workspace_access)
        
        # Get children
        children = await location_controller.get_children(db_session, parent.id, workspace_access)
        assert len(children) == 3
        child_names = [child.name for child in children]
        assert all(city in child_names for city in cities)


class TestLocationEnumValidation:
    """Test location type enum validation and values."""
    
    def test_location_type_enum_values(self):
        """Test that location type enum has expected values."""
        assert LocationType.CITY.value == "city"
        assert LocationType.REGION.value == "region"
        assert LocationType.BUILDING.value == "building"
        assert LocationType.DUNGEON.value == "dungeon"
        
        # Test all types are strings
        for loc_type in LocationType:
            assert isinstance(loc_type.value, str)
            assert len(loc_type.value) > 0
    
    def test_location_name_validation_in_schema(self):
        """Test location name validation in schema."""
        # Test valid names
        valid_data = LocationCreate(
            name="Valid Name",
            location_type=LocationType.CITY,
            attributes={}
        )
        assert valid_data.name == "Valid Name"
        
        # Test name length validation via Pydantic
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            LocationCreate(
                name="",  # Empty name should fail
                location_type=LocationType.CITY,
                attributes={}
            )