"""
Comprehensive tests for Item entity implementation.
Tests cover CRUD operations, rarity/value features, type filtering, and workspace isolation.
"""

import pytest
from decimal import Decimal
from datetime import datetime, timezone
from uuid import UUID, uuid4
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.campaign import Item, ItemType, ItemRarity
from app.models.workspace import Workspace, WorkspaceRole
from app.models.user import User
from app.api.controllers.campaign import ItemController
from app.api.schemas_dir.campaign import ItemCreate, ItemUpdate, ItemFilter
from app.core.dependencies import WorkspaceAccess


class TestItemController:
    """Test ItemController functionality."""
    
    @pytest.fixture
    async def test_user(self, db_session: AsyncSession):
        """Create a test user."""
        user_data = {
            "email": "test@example.com",
            "password_hash": "$2b$12$test.hash.here",
            "is_verified": True,
            "is_active": True,
        }
        user = User(**user_data)
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        return user
    
    @pytest.fixture
    async def test_workspace(self, db_session: AsyncSession, test_user: User):
        """Create a test workspace."""
        workspace_data = {
            "name": "Test Workspace",
            "description": "A test workspace for RPG campaigns",
            "owner_id": test_user.id,
            "settings": {"theme": "dark", "timezone": "UTC"},
        }
        workspace = Workspace(**workspace_data)
        db_session.add(workspace)
        await db_session.commit()
        await db_session.refresh(workspace)
        return workspace
    
    @pytest.fixture
    async def item_controller(self, db_session: AsyncSession, test_workspace):
        """Create ItemController instance for testing."""
        return ItemController(db_session, test_workspace.id)
    
    @pytest.fixture
    async def sample_item_data(self) -> ItemCreate:
        """Create sample item data for testing."""
        return ItemCreate(
            name="Magic Sword",
            description="A gleaming blade with magical properties",
            item_type=ItemType.WEAPON,
            rarity=ItemRarity.RARE,
            properties={"damage": "1d8+2", "magical": True, "enchantment": "+2 Fire"},
            value_gp=500,
            weight_lbs=3.5
        )
    
    @pytest.fixture
    async def created_item(self, item_controller: ItemController, sample_item_data: ItemCreate) -> Item:
        """Create a sample item for testing."""
        return await item_controller.create_legacy(sample_item_data)
    
    @pytest.fixture
    def workspace_access(self, test_workspace) -> WorkspaceAccess:
        """Create WorkspaceAccess for testing."""
        # Store workspace ID immediately to avoid lazy loading issues
        workspace_id = test_workspace.id
        workspace = test_workspace
        return WorkspaceAccess(workspace, WorkspaceRole.OWNER)
    
    # CRUD Operations Tests
    
    async def test_create_item_legacy(self, item_controller: ItemController, sample_item_data: ItemCreate):
        """Test creating an item using legacy method."""
        item = await item_controller.create_legacy(sample_item_data)
        
        assert item.id is not None
        assert item.workspace_id == item_controller.workspace_id
        assert item.name == sample_item_data.name
        assert item.description == sample_item_data.description
        assert item.item_type == sample_item_data.item_type
        assert item.rarity == sample_item_data.rarity
        assert item.properties == sample_item_data.properties
        assert item.value_gp == sample_item_data.value_gp
        assert item.weight_lbs == Decimal(str(sample_item_data.weight_lbs))
        assert item.created_at is not None
        assert item.updated_at is not None
        assert item.deleted_at is None
    
    async def test_create_item_new_pattern(
        self, 
        db_session: AsyncSession,
        sample_item_data: ItemCreate,
        workspace_access: WorkspaceAccess
    ):
        """Test creating an item using new EntityController pattern."""
        controller = ItemController(db_session, workspace_access.workspace_id)
        item = await controller.create(db_session, sample_item_data, workspace_access)
        
        assert item.id is not None
        assert item.workspace_id == workspace_access.workspace_id
        assert item.name == sample_item_data.name
        assert item.item_type == sample_item_data.item_type
        assert item.rarity == sample_item_data.rarity
        assert item.properties == sample_item_data.properties
        assert item.value_gp == sample_item_data.value_gp
    
    async def test_get_item_by_id(
        self, 
        db_session: AsyncSession, 
        created_item: Item, 
        workspace_access: WorkspaceAccess
    ):
        """Test retrieving an item by ID."""
        controller = ItemController(db_session, workspace_access.workspace_id)
        retrieved_item = await controller.get_required(db_session, created_item.id, workspace_access)
        
        assert retrieved_item.id == created_item.id
        assert retrieved_item.name == created_item.name
        assert retrieved_item.item_type == created_item.item_type
        assert retrieved_item.rarity == created_item.rarity
    
    async def test_update_item(
        self, 
        db_session: AsyncSession, 
        created_item: Item, 
        workspace_access: WorkspaceAccess
    ):
        """Test updating an item."""
        controller = ItemController(db_session, workspace_access.workspace_id)
        
        update_data = ItemUpdate(
            name="Enhanced Magic Sword",
            description="An even more powerful blade",
            rarity=ItemRarity.VERY_RARE,
            value_gp=1000,
            properties={"damage": "1d8+3", "magical": True, "enchantment": "+3 Fire"}
        )
        
        updated_item = await controller.update(db_session, created_item.id, update_data, workspace_access)
        
        assert updated_item.id == created_item.id
        assert updated_item.name == "Enhanced Magic Sword"
        assert updated_item.description == "An even more powerful blade"
        assert updated_item.rarity == ItemRarity.VERY_RARE
        assert updated_item.value_gp == 1000
        assert updated_item.properties["damage"] == "1d8+3"
        assert updated_item.updated_at >= created_item.updated_at
    
    async def test_soft_delete_item(
        self, 
        db_session: AsyncSession, 
        created_item: Item, 
        workspace_access: WorkspaceAccess
    ):
        """Test soft deleting an item."""
        controller = ItemController(db_session, workspace_access.workspace_id)
        
        result = await controller.delete(db_session, created_item.id, workspace_access)
        assert result is True
        
        # Verify item is soft deleted
        with pytest.raises(HTTPException) as exc_info:
            await controller.get_required(db_session, created_item.id, workspace_access)
        assert exc_info.value.status_code == 404
    
    # Item-Specific Feature Tests
    
    @pytest.mark.parametrize("item_type", [
        ItemType.WEAPON,
        ItemType.ARMOR,
        ItemType.CONSUMABLE,
        ItemType.TREASURE,
        ItemType.MUNDANE
    ])
    async def test_get_by_type(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess,
        item_type: ItemType
    ):
        """Test filtering items by type."""
        controller = ItemController(db_session, workspace_access.workspace_id)
        
        # Create items of different types
        item_data = ItemCreate(
            name=f"Test {item_type.value}",
            item_type=item_type,
            rarity=ItemRarity.COMMON
        )
        await controller.create(db_session, item_data, workspace_access)
        
        # Create an item of a different type
        other_type = ItemType.ARMOR if item_type != ItemType.ARMOR else ItemType.WEAPON
        other_item_data = ItemCreate(
            name=f"Other {other_type.value}",
            item_type=other_type,
            rarity=ItemRarity.COMMON
        )
        await controller.create(db_session, other_item_data, workspace_access)
        
        # Test type filtering
        items = await controller.get_by_type(db_session, item_type.value, workspace_access)
        
        assert len(items) >= 1
        for item in items:
            assert item.item_type == item_type
    
    @pytest.mark.parametrize("rarity", [
        ItemRarity.COMMON,
        ItemRarity.UNCOMMON,
        ItemRarity.RARE,
        ItemRarity.VERY_RARE,
        ItemRarity.LEGENDARY,
        ItemRarity.ARTIFACT
    ])
    async def test_get_by_rarity(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess,
        rarity: ItemRarity
    ):
        """Test filtering items by rarity."""
        controller = ItemController(db_session, workspace_access.workspace_id)
        
        # Create item with specific rarity
        item_data = ItemCreate(
            name=f"Test {rarity.value} Item",
            item_type=ItemType.WEAPON,
            rarity=rarity
        )
        await controller.create(db_session, item_data, workspace_access)
        
        # Test rarity filtering
        items = await controller.get_by_rarity(db_session, rarity, workspace_access)
        
        assert len(items) >= 1
        for item in items:
            assert item.rarity == rarity
    
    async def test_get_by_value_range(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test filtering items by value range."""
        controller = ItemController(db_session, workspace_access.workspace_id)
        
        # Create items with different values
        low_value_item = ItemCreate(
            name="Cheap Item",
            item_type=ItemType.MUNDANE,
            rarity=ItemRarity.COMMON,
            value_gp=10
        )
        await controller.create(db_session, low_value_item, workspace_access)
        
        high_value_item = ItemCreate(
            name="Expensive Item",
            item_type=ItemType.TREASURE,
            rarity=ItemRarity.LEGENDARY,
            value_gp=5000
        )
        await controller.create(db_session, high_value_item, workspace_access)
        
        # Test value range filtering
        mid_range_items = await controller.get_by_value_range(
            db_session, min_value=50, max_value=1000, workspace_access=workspace_access
        )
        
        # Should not include our test items since they're outside the range
        for item in mid_range_items:
            assert item.value_gp is None or (50 <= item.value_gp <= 1000)
    
    async def test_get_by_weight_range(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test filtering items by weight range."""
        controller = ItemController(db_session, workspace_access.workspace_id)
        
        # Create items with different weights
        light_item = ItemCreate(
            name="Light Item",
            item_type=ItemType.CONSUMABLE,
            rarity=ItemRarity.COMMON,
            weight_lbs=0.5
        )
        await controller.create(db_session, light_item, workspace_access)
        
        heavy_item = ItemCreate(
            name="Heavy Item",
            item_type=ItemType.ARMOR,
            rarity=ItemRarity.COMMON,
            weight_lbs=50.0
        )
        await controller.create(db_session, heavy_item, workspace_access)
        
        # Test weight range filtering
        medium_weight_items = await controller.get_by_weight_range(
            db_session, min_weight=2.0, max_weight=10.0, workspace_access=workspace_access
        )
        
        for item in medium_weight_items:
            if item.weight_lbs is not None:
                assert Decimal('2.0') <= item.weight_lbs <= Decimal('10.0')
    
    async def test_get_most_valuable(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test getting most valuable items."""
        controller = ItemController(db_session, workspace_access.workspace_id)
        
        # Create items with different values
        items_data = [
            ItemCreate(name="Cheap", item_type=ItemType.MUNDANE, value_gp=10),
            ItemCreate(name="Expensive", item_type=ItemType.TREASURE, value_gp=1000),
            ItemCreate(name="Medium", item_type=ItemType.WEAPON, value_gp=500),
        ]
        
        for item_data in items_data:
            await controller.create(db_session, item_data, workspace_access)
        
        # Get most valuable items
        valuable_items = await controller.get_most_valuable(db_session, workspace_access, limit=2)
        
        assert len(valuable_items) == 2
        assert valuable_items[0].value_gp >= valuable_items[1].value_gp  # Ordered by value desc
        assert valuable_items[0].name == "Expensive"
    
    async def test_calculate_total_value(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test calculating total value of all items."""
        controller = ItemController(db_session, workspace_access.workspace_id)
        
        # Create items with known values
        items_data = [
            ItemCreate(name="Item1", item_type=ItemType.WEAPON, value_gp=100),
            ItemCreate(name="Item2", item_type=ItemType.ARMOR, value_gp=200),
            ItemCreate(name="Item3", item_type=ItemType.TREASURE, value_gp=300),
            ItemCreate(name="Item4", item_type=ItemType.CONSUMABLE),  # No value
        ]
        
        for item_data in items_data:
            await controller.create(db_session, item_data, workspace_access)
        
        total_value = await controller.calculate_total_value(db_session, workspace_access)
        assert total_value == 600  # 100 + 200 + 300
    
    async def test_get_item_stats(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test getting comprehensive item statistics."""
        controller = ItemController(db_session, workspace_access.workspace_id)
        
        # Create diverse items
        items_data = [
            ItemCreate(name="Common Sword", item_type=ItemType.WEAPON, rarity=ItemRarity.COMMON, value_gp=50),
            ItemCreate(name="Rare Armor", item_type=ItemType.ARMOR, rarity=ItemRarity.RARE, value_gp=500),
            ItemCreate(name="Magic Potion", item_type=ItemType.CONSUMABLE, rarity=ItemRarity.UNCOMMON, value_gp=25),
            ItemCreate(name="Ancient Artifact", item_type=ItemType.TREASURE, rarity=ItemRarity.LEGENDARY, value_gp=10000),
        ]
        
        for item_data in items_data:
            await controller.create(db_session, item_data, workspace_access)
        
        stats = await controller.get_item_stats(db_session, workspace_access)
        
        # Verify stats structure
        assert "total_items" in stats
        assert "by_type" in stats
        assert "by_rarity" in stats
        assert "total_value" in stats
        assert "average_value" in stats
        assert "most_valuable" in stats
        assert "most_recent" in stats
        
        # Verify counts
        assert stats["total_items"] >= 4
        assert stats["by_type"][ItemType.WEAPON.value] >= 1
        assert stats["by_type"][ItemType.ARMOR.value] >= 1
        assert stats["by_rarity"][ItemRarity.LEGENDARY.value] >= 1
        
        # Verify value calculations
        assert stats["total_value"] >= 10575  # Sum of our test items
        assert stats["average_value"] > 0
    
    async def test_search_by_properties(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test searching items by properties."""
        controller = ItemController(db_session, workspace_access.workspace_id)
        
        # Create items with specific properties
        magical_item = ItemCreate(
            name="Magic Staff",
            item_type=ItemType.WEAPON,
            properties={"magical": True, "spell_level": 3, "damage_type": "fire"}
        )
        await controller.create(db_session, magical_item, workspace_access)
        
        mundane_item = ItemCreate(
            name="Iron Sword",
            item_type=ItemType.WEAPON,
            properties={"magical": False, "material": "iron"}
        )
        await controller.create(db_session, mundane_item, workspace_access)
        
        # Search for magical items
        magical_items = await controller.search_by_properties(
            db_session, workspace_access, property_filters={"magical": True}
        )
        
        assert len(magical_items) >= 1
        for item in magical_items:
            assert item.properties.get("magical") is True
    
    # Validation and Error Handling Tests
    
    async def test_item_name_validation(self, item_controller: ItemController):
        """Test item name validation."""
        from pydantic import ValidationError
        
        # Test empty name (should be caught by schema validation)
        with pytest.raises(ValidationError):
            ItemCreate(
                name="",
                item_type=ItemType.WEAPON
            )
        
        # Test name too long (should be caught by schema validation)
        with pytest.raises(ValidationError):
            ItemCreate(
                name="x" * 256,
                item_type=ItemType.WEAPON
            )
    
    async def test_value_validation(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test value validation in schemas."""
        from pydantic import ValidationError
        
        # Test negative value (should be caught by schema validation)
        with pytest.raises(ValidationError):
            ItemCreate(
                name="Invalid Item",
                item_type=ItemType.WEAPON,
                value_gp=-100
            )
    
    async def test_weight_validation(self, db_session: AsyncSession, workspace_access: WorkspaceAccess):
        """Test weight validation in schemas."""
        from pydantic import ValidationError
        
        # Test negative weight (should be caught by schema validation)
        with pytest.raises(ValidationError):
            ItemCreate(
                name="Invalid Item",
                item_type=ItemType.WEAPON,
                weight_lbs=-1.0
            )
    
    # Workspace Isolation Tests
    
    async def test_workspace_isolation(
        self, 
        db_session: AsyncSession, 
        test_workspace,
        created_item: Item
    ):
        """Test that items are properly isolated by workspace."""
        # Create controller for different workspace
        other_workspace_id = uuid4()
        other_controller = ItemController(db_session, other_workspace_id)
        # Create a mock workspace for the other workspace access
        from app.models.workspace import Workspace
        other_workspace = Workspace(id=other_workspace_id, name="Other", owner_id=uuid4())
        other_workspace_access = WorkspaceAccess(workspace=other_workspace, role=WorkspaceRole.OWNER)
        
        # Try to get item from different workspace
        with pytest.raises(HTTPException) as exc_info:
            await other_controller.get_required(db_session, created_item.id, other_workspace_access)
        assert exc_info.value.status_code == 404
    
    async def test_list_pagination_workspace_isolation(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test that pagination respects workspace boundaries."""
        controller = ItemController(db_session, workspace_access.workspace_id)
        
        # Create items in test workspace
        for i in range(3):
            item_data = ItemCreate(
                name=f"Test Item {i}",
                item_type=ItemType.MUNDANE
            )
            await controller.create(db_session, item_data, workspace_access)
        
        # Create items in different workspace
        other_workspace_id = uuid4()
        other_controller = ItemController(db_session, other_workspace_id)
        # Create a mock workspace for the other workspace access
        from app.models.workspace import Workspace
        other_workspace = Workspace(id=other_workspace_id, name="Other", owner_id=uuid4())
        other_workspace_access = WorkspaceAccess(workspace=other_workspace, role=WorkspaceRole.OWNER)
        
        for i in range(2):
            item_data = ItemCreate(
                name=f"Other Item {i}",
                item_type=ItemType.MUNDANE
            )
            await other_controller.create(db_session, item_data, other_workspace_access)
        
        # List items - should only see items from test workspace
        result = await controller.list_with_pagination(db_session, workspace_access)
        
        # Should have at least our 3 test items, but not the 2 from other workspace
        assert result["total"] >= 3
        for item in result["items"]:
            assert item.workspace_id == workspace_access.workspace_id
    
    # Performance and Edge Case Tests
    
    async def test_large_properties_object(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test handling large properties JSON objects."""
        controller = ItemController(db_session, workspace_access.workspace_id)
        
        # Create item with large properties object
        large_properties = {
            f"property_{i}": f"value_{i}" for i in range(100)
        }
        large_properties["nested"] = {
            "stats": {"str": 18, "dex": 14, "con": 16},
            "abilities": ["fireball", "lightning bolt", "ice shard"],
            "description": "A very long description " * 50
        }
        
        item_data = ItemCreate(
            name="Complex Magic Item",
            item_type=ItemType.WEAPON,
            properties=large_properties
        )
        
        item = await controller.create(db_session, item_data, workspace_access)
        assert item.properties == large_properties
        
        # Verify it can be retrieved
        retrieved = await controller.get_required(db_session, item.id, workspace_access)
        assert retrieved.properties == large_properties
    
    async def test_concurrent_item_creation(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test creating multiple items with same names (should be allowed)."""
        controller = ItemController(db_session, workspace_access.workspace_id)
        
        # Create multiple items with same name (should be allowed for items)
        item_data = ItemCreate(
            name="Generic Sword",
            item_type=ItemType.WEAPON
        )
        
        item1 = await controller.create(db_session, item_data, workspace_access)
        item2 = await controller.create(db_session, item_data, workspace_access)
        
        assert item1.id != item2.id
        assert item1.name == item2.name == "Generic Sword"
    
    # Filter and Search Tests
    
    async def test_advanced_filtering(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test advanced filtering with multiple criteria."""
        controller = ItemController(db_session, workspace_access.workspace_id)
        
        # Create diverse items
        items_data = [
            ItemCreate(
                name="Magic Sword", 
                item_type=ItemType.WEAPON, 
                rarity=ItemRarity.RARE, 
                value_gp=500
            ),
            ItemCreate(
                name="Magic Shield", 
                item_type=ItemType.ARMOR, 
                rarity=ItemRarity.RARE, 
                value_gp=300
            ),
            ItemCreate(
                name="Common Sword", 
                item_type=ItemType.WEAPON, 
                rarity=ItemRarity.COMMON, 
                value_gp=50
            ),
        ]
        
        for item_data in items_data:
            await controller.create(db_session, item_data, workspace_access)
        
        # Test multiple filter criteria
        filters = ItemFilter(
            item_type=ItemType.WEAPON,
            rarity=ItemRarity.RARE,
            min_value=400
        )
        
        query = controller._build_base_query(workspace_access.workspace_id)
        filtered_query = await controller._apply_filters(query, filters)
        result = await db_session.execute(filtered_query)
        items = result.scalars().all()
        
        assert len(items) >= 1
        for item in items:
            assert item.item_type == ItemType.WEAPON
            assert item.rarity == ItemRarity.RARE
            assert item.value_gp >= 400
    
    async def test_search_functionality(
        self, 
        db_session: AsyncSession, 
        workspace_access: WorkspaceAccess
    ):
        """Test search functionality across name and description."""
        controller = ItemController(db_session, workspace_access.workspace_id)
        
        # Create searchable items
        searchable_items = [
            ItemCreate(
                name="Flaming Sword",
                description="A sword wreathed in magical fire",
                item_type=ItemType.WEAPON
            ),
            ItemCreate(
                name="Ice Shield",
                description="A shield that radiates cold energy",
                item_type=ItemType.ARMOR
            ),
            ItemCreate(
                name="Healing Potion",
                description="Restores health when consumed",
                item_type=ItemType.CONSUMABLE
            ),
        ]
        
        for item_data in searchable_items:
            await controller.create(db_session, item_data, workspace_access)
        
        # Search by name
        fire_items = await controller.search(db_session, workspace_access, search_term="fire")
        assert len(fire_items) >= 1
        assert any("fire" in item.description.lower() for item in fire_items if item.description)
        
        # Search by partial name
        sword_items = await controller.search(db_session, workspace_access, search_term="sword")
        assert len(sword_items) >= 1
        assert any("sword" in item.name.lower() for item in sword_items)