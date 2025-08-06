import pytest
from uuid import uuid4
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException

from app.models.user import User
from app.models.workspace import Workspace
from app.models.campaign import Item, ItemType, ItemRarity
from app.api.controllers.campaign import ItemController
from app.api.schemas_dir.campaign import ItemCreate, ItemUpdate
from app.core.dependencies import WorkspaceAccess, WorkspaceRole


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
def item_controller(db_session: AsyncSession, test_workspace: Workspace):
    """Create an item controller."""
    return ItemController(db_session, test_workspace.id)


@pytest.fixture
def workspace_access(test_workspace: Workspace):
    """Create workspace access for testing."""
    return WorkspaceAccess(test_workspace, WorkspaceRole.OWNER)


class TestItemCRUD:
    """Test Item CRUD operations."""
    
    async def test_create_item_basic(self, item_controller: ItemController):
        """Test basic item creation."""
        item_data = ItemCreate(
            name="Longsword",
            description="A well-crafted longsword",
            item_type=ItemType.WEAPON,
            rarity=ItemRarity.COMMON,
            properties={"damage": "1d8", "weapon_type": "martial"},
            value_gp=15,
            weight_lbs=3.0
        )
        
        item = await item_controller.create(item_data)
        assert item.name == "Longsword"
        assert item.item_type == ItemType.WEAPON
        assert item.rarity == ItemRarity.COMMON
        assert item.value_gp == 15
        assert item.weight_lbs == 3.0
        assert item.properties["damage"] == "1d8"
    
    async def test_create_item_minimal(self, item_controller: ItemController):
        """Test creating item with minimal required fields."""
        item_data = ItemCreate(
            name="Simple Torch",
            item_type=ItemType.MUNDANE,
            # rarity defaults to COMMON
            # other fields optional
        )
        
        item = await item_controller.create(item_data)
        assert item.name == "Simple Torch"
        assert item.item_type == ItemType.MUNDANE
        assert item.rarity == ItemRarity.COMMON
        assert item.properties == {}
        assert item.value_gp is None
        assert item.weight_lbs is None
    
    async def test_create_legendary_item(self, item_controller: ItemController):
        """Test creating a legendary item with complex properties."""
        item_data = ItemCreate(
            name="Vorpal Blade",
            description="A legendary sword that can decapitate foes",
            item_type=ItemType.WEAPON,
            rarity=ItemRarity.LEGENDARY,
            properties={
                "damage": "1d8+3",
                "magical": True,
                "special_abilities": ["vorpal", "keen"],
                "attunement_required": True
            },
            value_gp=50000,
            weight_lbs=3.0
        )
        
        item = await item_controller.create(item_data)
        assert item.name == "Vorpal Blade"
        assert item.rarity == ItemRarity.LEGENDARY
        assert item.properties["magical"] is True
        assert "vorpal" in item.properties["special_abilities"]
        assert item.value_gp == 50000
    
    async def test_update_item(self, item_controller: ItemController):
        """Test updating item."""
        # Create item
        item_data = ItemCreate(
            name="Iron Sword",
            description="A basic iron sword",
            item_type=ItemType.WEAPON,
            rarity=ItemRarity.COMMON,
            value_gp=10
        )
        item = await item_controller.create(item_data)
        item_id = item.id
        
        # Update item
        update_data = ItemUpdate(
            name="Steel Sword",
            description="An upgraded steel sword",
            rarity=ItemRarity.UNCOMMON,
            value_gp=25,
            properties={"damage": "1d8+1", "material": "steel"}
        )
        
        updated_item = await item_controller.update(item_id, update_data)
        assert updated_item.name == "Steel Sword"
        assert updated_item.description == "An upgraded steel sword"
        assert updated_item.rarity == ItemRarity.UNCOMMON
        assert updated_item.value_gp == 25
        assert updated_item.properties["material"] == "steel"


class TestItemTypes:
    """Test item type functionality."""
    
    async def test_create_all_item_types(self, item_controller: ItemController):
        """Test creating items with all item types."""
        item_types_data = [
            (ItemType.WEAPON, "Battleaxe", "A heavy weapon"),
            (ItemType.ARMOR, "Chain Mail", "Medium armor"),
            (ItemType.CONSUMABLE, "Healing Potion", "Restores health"),
            (ItemType.TREASURE, "Golden Chalice", "Valuable artifact"),
            (ItemType.MUNDANE, "Rope", "50 feet of hemp rope")
        ]
        
        created_items = []
        for item_type, name, description in item_types_data:
            item_data = ItemCreate(
                name=name,
                description=description,
                item_type=item_type
            )
            item = await item_controller.create(item_data)
            created_items.append(item)
            assert item.item_type == item_type
        
        assert len(created_items) == 5
    
    def test_item_types_available(self):
        """Test that all item types are available."""
        available_types = [item_type.value for item_type in ItemType]
        
        expected_types = ["weapon", "armor", "consumable", "treasure", "mundane"]
        for expected_type in expected_types:
            assert expected_type in available_types
    
    def test_item_type_values_are_strings(self):
        """Test that item type values are strings."""
        for item_type in ItemType:
            assert isinstance(item_type.value, str)
            assert len(item_type.value) > 0


class TestItemRarity:
    """Test item rarity functionality."""
    
    async def test_create_all_rarity_levels(self, item_controller: ItemController):
        """Test creating items with all rarity levels."""
        rarity_data = [
            (ItemRarity.COMMON, "Common Sword", 10),
            (ItemRarity.UNCOMMON, "Magic Sword", 100),
            (ItemRarity.RARE, "Enchanted Sword", 1000),
            (ItemRarity.VERY_RARE, "Legendary Sword", 10000),
            (ItemRarity.LEGENDARY, "Artifact Sword", 100000),
            (ItemRarity.ARTIFACT, "Divine Sword", 1000000)
        ]
        
        created_items = []
        for rarity, name, value in rarity_data:
            item_data = ItemCreate(
                name=name,
                item_type=ItemType.WEAPON,
                rarity=rarity,
                value_gp=value
            )
            item = await item_controller.create(item_data)
            created_items.append(item)
            assert item.rarity == rarity
            assert item.value_gp == value
        
        assert len(created_items) == 6
    
    def test_rarity_levels_available(self):
        """Test that all rarity levels are available."""
        available_rarities = [rarity.value for rarity in ItemRarity]
        
        expected_rarities = ["common", "uncommon", "rare", "very_rare", "legendary", "artifact"]
        for expected_rarity in expected_rarities:
            assert expected_rarity in available_rarities
    
    def test_rarity_values_are_strings(self):
        """Test that rarity values are strings."""
        for rarity in ItemRarity:
            assert isinstance(rarity.value, str)
            assert len(rarity.value) > 0


class TestItemValueCalculations:
    """Test item value calculation functionality."""
    
    async def test_calculate_total_value(
        self, 
        item_controller: ItemController, 
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test calculating total value of all items."""
        # Create items with different values
        items_data = [
            ("Sword", 50),
            ("Shield", 25),
            ("Potion", 10),
            ("Gem", 100)
        ]
        
        total_expected = 0
        for name, value in items_data:
            item_data = ItemCreate(
                name=name,
                item_type=ItemType.TREASURE if name == "Gem" else ItemType.WEAPON,
                value_gp=value
            )
            await item_controller.create(item_data)
            total_expected += value
        
        # Calculate total value
        total_value = await item_controller.calculate_total_value(db_session, workspace_access)
        assert total_value == total_expected
    
    async def test_calculate_total_value_excludes_null_values(
        self, 
        item_controller: ItemController, 
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test that total value calculation excludes items with null values."""
        # Create items with and without values
        valued_item = ItemCreate(
            name="Valuable Sword",
            item_type=ItemType.WEAPON,
            value_gp=100
        )
        await item_controller.create(valued_item)
        
        priceless_item = ItemCreate(
            name="Priceless Artifact",
            item_type=ItemType.TREASURE,
            # value_gp is None
        )
        await item_controller.create(priceless_item)
        
        # Total should only include valued items
        total_value = await item_controller.calculate_total_value(db_session, workspace_access)
        assert total_value == 100


class TestItemFiltering:
    """Test item filtering functionality."""
    
    async def test_filter_by_type(
        self, 
        item_controller: ItemController, 
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test filtering items by type."""
        # Create items of different types
        weapon_data = ItemCreate(name="Sword", item_type=ItemType.WEAPON)
        armor_data = ItemCreate(name="Shield", item_type=ItemType.ARMOR)
        consumable_data = ItemCreate(name="Potion", item_type=ItemType.CONSUMABLE)
        
        await item_controller.create(weapon_data)
        await item_controller.create(armor_data)
        await item_controller.create(consumable_data)
        
        # Filter by weapon type
        weapons = await item_controller.get_by_type(db_session, ItemType.WEAPON.value, workspace_access)
        assert len(weapons) == 1
        assert weapons[0].name == "Sword"
        assert weapons[0].item_type == ItemType.WEAPON
    
    async def test_filter_by_rarity(
        self, 
        item_controller: ItemController, 
        workspace_access: WorkspaceAccess,
        db_session: AsyncSession
    ):
        """Test filtering items by rarity."""
        # Create items with different rarities
        common_item = ItemCreate(name="Common Sword", item_type=ItemType.WEAPON, rarity=ItemRarity.COMMON)
        rare_item = ItemCreate(name="Rare Sword", item_type=ItemType.WEAPON, rarity=ItemRarity.RARE)
        legendary_item = ItemCreate(name="Legendary Sword", item_type=ItemType.WEAPON, rarity=ItemRarity.LEGENDARY)
        
        await item_controller.create(common_item)
        await item_controller.create(rare_item)
        await item_controller.create(legendary_item)
        
        # Filter by rare items
        rare_items = await item_controller.filter_by_rarity(db_session, ItemRarity.RARE.value, workspace_access)
        assert len(rare_items) == 1
        assert rare_items[0].name == "Rare Sword"
        assert rare_items[0].rarity == ItemRarity.RARE
    
    async def test_value_range_filtering(self, item_controller: ItemController):
        """Test filtering items by value range."""
        # Create items with different values
        items_data = [
            ("Cheap Item", 10),
            ("Medium Item", 100),
            ("Expensive Item", 1000)
        ]
        
        for name, value in items_data:
            item_data = ItemCreate(
                name=name,
                item_type=ItemType.TREASURE,
                value_gp=value
            )
            await item_controller.create(item_data)
        
        # Test filtering by value range through pagination
        result = await item_controller.list_with_pagination(
            page=1, 
            size=10, 
            filters={"min_value": 50, "max_value": 500}
        )
        
        assert result["total"] == 1
        assert result["items"][0].name == "Medium Item"
        assert result["items"][0].value_gp == 100


class TestItemPagination:
    """Test item pagination and search."""
    
    async def test_list_with_pagination(self, item_controller: ItemController):
        """Test paginated listing of items."""
        # Create multiple items
        for i in range(7):
            item_data = ItemCreate(
                name=f"Item {i}",
                description=f"Description for item {i}",
                item_type=ItemType.TREASURE
            )
            await item_controller.create(item_data)
        
        # Test pagination
        result = await item_controller.list_with_pagination(page=1, size=3)
        assert result["total"] == 7
        assert len(result["items"]) == 3
        assert result["page"] == 1
        assert result["size"] == 3
        
        # Test second page
        result_page2 = await item_controller.list_with_pagination(page=2, size=3)
        assert len(result_page2["items"]) == 3
        assert result_page2["page"] == 2
    
    async def test_list_with_search(self, item_controller: ItemController):
        """Test searching items."""
        # Create items with different names and descriptions
        items_data = [
            ("Magic Sword", "A sword imbued with magical power"),
            ("Magic Shield", "A shield with magical protection"),
            ("Iron Armor", "Heavy armor made of iron")
        ]
        
        for name, description in items_data:
            item_data = ItemCreate(
                name=name,
                description=description,
                item_type=ItemType.WEAPON if "Sword" in name else ItemType.ARMOR
            )
            await item_controller.create(item_data)
        
        # Search for "Magic"
        result = await item_controller.list_with_pagination(
            page=1, size=10, search="Magic"
        )
        
        assert result["total"] == 2
        item_names = [item.name for item in result["items"]]
        assert "Magic Sword" in item_names
        assert "Magic Shield" in item_names
        assert "Iron Armor" not in item_names
    
    async def test_list_with_combined_filters(self, item_controller: ItemController):
        """Test combining multiple filters."""
        # Create items with different properties
        items_data = [
            ("Common Sword", ItemType.WEAPON, ItemRarity.COMMON, 10),
            ("Rare Sword", ItemType.WEAPON, ItemRarity.RARE, 100),
            ("Common Shield", ItemType.ARMOR, ItemRarity.COMMON, 15),
            ("Rare Shield", ItemType.ARMOR, ItemRarity.RARE, 150)
        ]
        
        for name, item_type, rarity, value in items_data:
            item_data = ItemCreate(
                name=name,
                item_type=item_type,
                rarity=rarity,
                value_gp=value
            )
            await item_controller.create(item_data)
        
        # Filter for rare weapons only
        result = await item_controller.list_with_pagination(
            page=1, 
            size=10, 
            filters={
                "item_type": ItemType.WEAPON.value,
                "rarity": ItemRarity.RARE.value
            }
        )
        
        assert result["total"] == 1
        assert result["items"][0].name == "Rare Sword"
        assert result["items"][0].item_type == ItemType.WEAPON
        assert result["items"][0].rarity == ItemRarity.RARE


class TestItemProperties:
    """Test item properties functionality."""
    
    async def test_complex_item_properties(self, item_controller: ItemController):
        """Test items with complex property structures."""
        item_data = ItemCreate(
            name="Staff of Power",
            description="A powerful magical staff",
            item_type=ItemType.WEAPON,
            rarity=ItemRarity.VERY_RARE,
            properties={
                "damage": "1d6",
                "spells": {
                    "at_will": ["detect magic", "light"],
                    "1_per_day": ["fireball", "lightning_bolt"],
                    "charges": {
                        "max": 20,
                        "current": 20,
                        "recharge": "1d8+12 at dawn"
                    }
                },
                "resistance": ["force"],
                "attunement": {"required": True, "by": "spellcaster"}
            },
            value_gp=25000,
            weight_lbs=4.0
        )
        
        item = await item_controller.create(item_data)
        assert item.properties["spells"]["charges"]["max"] == 20
        assert "fireball" in item.properties["spells"]["1_per_day"]
        assert item.properties["attunement"]["required"] is True
    
    async def test_item_properties_empty_default(self, item_controller: ItemController):
        """Test that items default to empty properties dict."""
        item_data = ItemCreate(
            name="Simple Item",
            item_type=ItemType.MUNDANE
        )
        
        item = await item_controller.create(item_data)
        assert item.properties == {}
        assert isinstance(item.properties, dict)