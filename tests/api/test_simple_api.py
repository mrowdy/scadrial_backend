import pytest
from uuid import uuid4

from app.api.schemas_dir.campaign import CharacterCreate, CharacterUpdate, CharacterFilter
from app.api.controllers.campaign import CharacterController
from app.core.dependencies import WorkspaceAccess, WorkspaceRole


def test_schema_validation():
    """Test that Pydantic schemas work correctly."""
    
    # Test CharacterCreate schema
    character_data = CharacterCreate(
        name="Test Character",
        description="A test character",
        character_type="npc",
        attributes={"str": 16, "dex": 12}
    )
    
    assert character_data.name == "Test Character"
    assert character_data.character_type == "npc"
    assert character_data.attributes["str"] == 16
    
    # Test CharacterFilter schema
    filter_data = CharacterFilter(
        search="wizard",
        character_type="npc",
        limit=25,
        order_by="name",
        order_dir="asc"
    )
    
    assert filter_data.search == "wizard"
    assert filter_data.character_type == "npc"
    assert filter_data.limit == 25


def test_controller_initialization():
    """Test that controllers initialize correctly."""
    
    # Test that controller class exists and has expected methods
    assert hasattr(CharacterController, 'create')
    assert hasattr(CharacterController, 'get_by_id')
    assert hasattr(CharacterController, 'list_with_pagination')
    assert hasattr(CharacterController, 'update')
    assert hasattr(CharacterController, 'delete')
    
    # Test that we can instantiate the controller
    from app.models.campaign import Character
    mock_db = None
    mock_workspace_id = uuid4()
    controller = CharacterController(mock_db, mock_workspace_id)
    assert controller.model == Character


def test_workspace_access():
    """Test WorkspaceAccess functionality."""
    
    # Mock workspace object with minimal required attributes
    class MockWorkspace:
        def __init__(self):
            self.id = uuid4()
            self.name = "Test Workspace"
    
    mock_workspace = MockWorkspace()
    
    # Test WorkspaceAccess with different roles
    owner_access = WorkspaceAccess(mock_workspace, WorkspaceRole.OWNER)
    assert owner_access.can_read() == True
    assert owner_access.can_write() == True
    assert owner_access.can_manage() == True
    
    gm_access = WorkspaceAccess(mock_workspace, WorkspaceRole.GM)
    assert gm_access.can_read() == True
    assert gm_access.can_write() == True
    assert gm_access.can_manage() == False
    
    player_access = WorkspaceAccess(mock_workspace, WorkspaceRole.PLAYER)
    assert player_access.can_read() == True
    assert player_access.can_write() == False
    assert player_access.can_manage() == False


def test_all_controllers_exist():
    """Test that all campaign entity controller classes exist."""
    
    from app.api.controllers.campaign import (
        CharacterController,
        LocationController,
        SessionController,
        JournalController,
        ItemController,
        InformationController,
        RelationshipController
    )
    
    # Verify all controller classes exist
    assert CharacterController is not None
    assert LocationController is not None
    assert SessionController is not None
    assert JournalController is not None
    assert ItemController is not None
    assert InformationController is not None
    assert RelationshipController is not None


def test_schema_imports():
    """Test that all schemas can be imported successfully."""
    
    from app.api.schemas_dir.campaign import (
        CharacterCreate, CharacterUpdate, CharacterResponse,
        LocationCreate, LocationUpdate, LocationResponse,
        SessionCreate, SessionUpdate, SessionResponse,
        JournalEntryCreate, JournalEntryUpdate, JournalEntryResponse,
        ItemCreate, ItemUpdate, ItemResponse,
        InformationCreate, InformationUpdate, InformationResponse,
        EntityRelationshipCreate, EntityRelationshipResponse
    )
    
    # All schemas imported successfully
    assert True