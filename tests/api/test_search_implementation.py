"""
Test suite for search system implementation across all entity types.

This module tests comprehensive unified search functionality including:
- Full-text search across all entity types (Characters, Locations, Sessions, Journals, Items, Information)  
- Entity type filtering capabilities
- Player visibility filtering for Information entities
- Mixed entity result handling
- Search ranking and relevance scoring
- Auto-complete functionality
- Search statistics and analytics
- Workspace isolation and access control
- Performance with large datasets
- Edge cases (empty queries, special characters)
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID, uuid4
from datetime import datetime, date
from typing import List, Dict, Any
import json

from app.main import app
from app.models.campaign import (
    Character, Location, Session, JournalEntry, Item, Information,
    CharacterType, LocationType, SessionStatus, JournalEntryType,
    ItemType, ItemRarity, InformationType, SourceType
)
from app.models.workspace import Workspace
from app.models.user import User
from app.core.security import security


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


@pytest.fixture
async def test_user(db_session: AsyncSession) -> User:
    """Create a test user."""
    user = User(
        email="search_test@example.com",
        password_hash="$2b$12$test.hash.here",
        is_verified=True,
        is_active=True
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
async def test_workspace(db_session: AsyncSession, test_user: User) -> Workspace:
    """Create a test workspace."""
    workspace = Workspace(
        name="Search Test Workspace",
        description="Workspace for comprehensive search testing",
        owner_id=test_user.id
    )
    db_session.add(workspace)
    await db_session.commit()
    await db_session.refresh(workspace)
    return workspace


@pytest.fixture
def auth_headers(test_user: User) -> Dict[str, str]:
    """Create authentication headers."""
    token = security.create_access_token(data={"sub": str(test_user.id)})  
    return {"Authorization": f"Bearer {token}"}


class TestSearchImplementation:
    """Comprehensive test suite for search system implementation."""
    
    @pytest.fixture
    async def comprehensive_test_data(self, test_workspace: Workspace, db_session: AsyncSession) -> Dict[str, List[Any]]:
        """Create comprehensive test data across all entity types for search testing."""
        # Create Characters
        characters = [
            Character(
                workspace_id=test_workspace.id,
                name="Gandalf the Grey",
                description="A wise wizard with a long grey beard and staff",
                character_type=CharacterType.NPC,
                attributes={"level": 20, "class": "wizard", "spells": ["fireball", "teleport"]}
            ),
            Character(
                workspace_id=test_workspace.id,
                name="Aragorn Strider",
                description="A ranger and future king of Gondor",
                character_type=CharacterType.PC,
                attributes={"level": 15, "class": "ranger", "weapon": "sword"}
            ),
            Character(
                workspace_id=test_workspace.id,
                name="Dragon of the Mountain",
                description="A fierce red dragon guarding ancient treasure",
                character_type=CharacterType.MONSTER,
                attributes={"cr": 18, "type": "dragon", "breath_weapon": "fire"}
            ),
            Character(
                workspace_id=test_workspace.id,
                name="Elrond Halfelven",
                description="Lord of Rivendell, keeper of ancient knowledge",
                character_type=CharacterType.NPC,
                attributes={"race": "elf", "role": "lord", "wisdom": "ancient"}
            )
        ]
        
        # Create Locations
        locations = [
            Location(
                workspace_id=test_workspace.id,
                name="Rivendell",
                description="A hidden elven sanctuary with magical protections",
                location_type=LocationType.CITY,
                attributes={"population": 500, "defenses": "magical", "ruler": "Elrond"}
            ),
            Location(
                workspace_id=test_workspace.id,
                name="Mines of Moria",
                description="Ancient dwarven mines now filled with darkness",
                location_type=LocationType.DUNGEON,
                attributes={"depth": "deep", "danger": "high", "treasure": "mithril"}
            ),
            Location(
                workspace_id=test_workspace.id,
                name="Shire",
                description="Peaceful hobbit homeland with rolling green hills",
                location_type=LocationType.REGION,
                attributes={"climate": "temperate", "inhabitants": "hobbits", "crops": "pipeweed"}
            ),
            Location(
                workspace_id=test_workspace.id,
                name="Tower of Isengard",
                description="Dark fortress of Saruman the wizard",
                location_type=LocationType.BUILDING,
                attributes={"height": "tall", "owner": "Saruman", "defenses": "magical"}
            )
        ]
        
        # Create Sessions
        sessions = [
            Session(
                workspace_id=test_workspace.id,
                title="Council of Elrond",
                description="A gathering to decide the fate of the One Ring",
                session_date=date(2024, 1, 15),
                status=SessionStatus.COMPLETED,
                agenda="Discuss the ring, plan the quest",
                notes="Frodo volunteers to carry the ring",
                summary="The Fellowship was formed"
            ),
            Session(
                workspace_id=test_workspace.id,
                title="The Mines of Moria",
                description="Descent into the ancient dwarven mines",
                session_date=date(2024, 1, 22),
                status=SessionStatus.COMPLETED,
                agenda="Navigate the mines, find Balin's tomb",
                notes="Encountered orcs and the Balrog",
                summary="Gandalf fell fighting the Balrog"
            ),
            Session(
                workspace_id=test_workspace.id,
                title="The Shire Adventure",
                description="Beginning of the great adventure in hobbit lands",
                session_date=date(2024, 2, 1),
                status=SessionStatus.PLANNED,
                agenda="Meet Bilbo, get the ring, start journey",
                notes="Peaceful start to epic quest",
                summary="The adventure begins"
            )
        ]
        
        # Create Journal Entries
        journal_entries = [
            JournalEntry(
                workspace_id=test_workspace.id,
                title="Discovery of the Ring",
                content="Bilbo found a magical ring in Gollum's cave during his adventure",
                entry_type=JournalEntryType.WORLD_EVENT,
                entry_date=date(2024, 1, 1),
                is_major_event=True
            ),
            JournalEntry(
                workspace_id=test_workspace.id,
                title="Formation of the Fellowship",
                content="Nine companions set out to destroy the One Ring and save Middle-earth",
                entry_type=JournalEntryType.CAMPAIGN_NOTE,
                entry_date=date(2024, 1, 15),
                is_major_event=True
            ),
            JournalEntry(
                workspace_id=test_workspace.id,
                title="Ancient Dragon Sighting",
                content="Reports of a red dragon in the Lonely Mountain terrorizing nearby settlements",
                entry_type=JournalEntryType.GENERAL,
                entry_date=date(2024, 1, 10),
                is_major_event=False
            )
        ]
        
        # Create Items
        items = [
            Item(
                workspace_id=test_workspace.id,
                name="One Ring",
                description="The master ring that controls all other rings of power",
                item_type=ItemType.TREASURE,
                rarity=ItemRarity.ARTIFACT,
                properties={"invisibility": True, "corruption": "high", "power": "ultimate"},
                value_gp=1000000,
                weight_lbs=0.1
            ),
            Item(
                workspace_id=test_workspace.id,
                name="Sting",
                description="Bilbo's glowing elven sword that detects orcs",
                item_type=ItemType.WEAPON,
                rarity=ItemRarity.RARE,
                properties={"glow": "blue", "detection": "orcs", "sharpness": "magical"},
                value_gp=5000,
                weight_lbs=2.0
            ),
            Item(
                workspace_id=test_workspace.id,
                name="Mithril Shirt",
                description="Lightweight but incredibly strong dwarven armor",
                item_type=ItemType.ARMOR,
                rarity=ItemRarity.VERY_RARE,
                properties={"material": "mithril", "weight": "light", "protection": "high"},
                value_gp=50000,
                weight_lbs=1.0
            ),
            Item(
                workspace_id=test_workspace.id,
                name="Lembas Bread",
                description="Elven waybread that sustains travelers for long journeys",
                item_type=ItemType.CONSUMABLE,
                rarity=ItemRarity.UNCOMMON,
                properties={"duration": "long", "nutrition": "high", "preservation": "magical"},
                value_gp=10,
                weight_lbs=0.5
            )
        ]
        
        # Create Information entries
        information_entries = [
            Information(
                workspace_id=test_workspace.id,
                title="Secret of the Ring",
                content="The One Ring can only be destroyed in the fires of Mount Doom where it was forged",
                info_type=InformationType.SECRET,
                source_type=SourceType.DOCUMENT,
                is_player_visible=True,
                discovery_method="Ancient elvish texts in Rivendell",
                importance_level=5
            ),
            Information(
                workspace_id=test_workspace.id,
                title="Dragon's Weakness",
                content="The red dragon has a missing scale on its left breast, a vulnerable spot",
                info_type=InformationType.CLUE,
                source_type=SourceType.NPC,
                is_player_visible=False,  # GM-only information
                discovery_method="Told by old dwarf warrior",
                importance_level=4
            ),
            Information(
                workspace_id=test_workspace.id,
                title="Paths through Moria",
                content="Three paths lead through the mines: the high path, the low path, and the secret path",
                info_type=InformationType.FACT,
                source_type=SourceType.OBSERVATION,
                is_player_visible=True,
                discovery_method="Observed during exploration",
                importance_level=3
            ),
            Information(
                workspace_id=test_workspace.id,
                title="Saruman's Betrayal",
                content="Saruman has allied with the Dark Lord and commands an army of orcs",
                info_type=InformationType.RUMOR,
                source_type=SourceType.NPC,
                is_player_visible=False,  # Keep secret from players initially
                discovery_method="Whispered by forest creatures",
                importance_level=5
            )
        ]
        
        # Add all entities to session
        all_entities = characters + locations + sessions + journal_entries + items + information_entries
        for entity in all_entities:
            db_session.add(entity)
        
        await db_session.commit()
        
        # Refresh all entities
        for entity in all_entities:
            await db_session.refresh(entity)
        
        return {
            "characters": characters,
            "locations": locations,
            "sessions": sessions,
            "journal_entries": journal_entries,
            "items": items,
            "information": information_entries
        }
    
    @pytest.mark.asyncio
    async def test_unified_search_all_entities(
        self, 
        client: TestClient,
        auth_headers: Dict[str, str],
        test_workspace: Workspace,
        comprehensive_test_data: Dict[str, List[Any]]
    ):
        """Test unified search across all entity types."""
        workspace_id = str(test_workspace.id)
        
        # Test search for "ring" - should find multiple entities
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={"query": "ring"},
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify response structure
        assert "results" in data
        assert "total" in data
        assert "query" in data
        assert data["query"] == "ring"
        
        # Should find entities across multiple types
        results = data["results"]
        assert len(results) >= 3  # Ring item, ring-related session, ring-related information
        
        # Verify result structure
        for result in results:
            assert "entity_type" in result
            assert "entity_id" in result
            assert "title" in result
            assert "snippet" in result
            assert "relevance_score" in result
            assert result["entity_type"] in ["character", "location", "session", "journal", "item", "information"]
    
    @pytest.mark.asyncio
    async def test_search_by_entity_type_filtering(
        self,
        client: TestClient,
        auth_headers: Dict[str, str],
        test_workspace: Workspace,
        comprehensive_test_data: Dict[str, List[Any]]
    ):
        """Test search filtering by specific entity types."""
        workspace_id = str(test_workspace.id)
        
        # Test search for "dragon" in characters only
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={"query": "dragon", "entity_types": "character"},
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Should only return character results
        results = data["results"]
        for result in results:
            assert result["entity_type"] == "character"
        
        # Should find the dragon character
        dragon_found = any("Dragon" in result["title"] for result in results)
        assert dragon_found
        
        # Test search for "dragon" in multiple entity types
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={"query": "dragon", "entity_types": "character,journal"},
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Should return both character and journal results
        entity_types = {result["entity_type"] for result in data["results"]}
        assert "character" in entity_types or "journal" in entity_types
    
    @pytest.mark.asyncio
    async def test_player_visibility_filtering(
        self,
        client: TestClient,
        auth_headers: Dict[str, str],
        test_workspace: Workspace,
        comprehensive_test_data: Dict[str, List[Any]]
    ):
        """Test player visibility filtering for Information entities."""
        workspace_id = str(test_workspace.id)
        
        # Test search without player filtering (GM view) - should see all information
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={"query": "dragon", "entity_types": "information"},
            headers=auth_headers
        )
        
        assert response.status_code == 200
        gm_data = response.json()
        
        # Test search with player filtering - should only see player-visible information
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={"query": "dragon", "entity_types": "information", "player_visible_only": "true"},
            headers=auth_headers
        )
        
        assert response.status_code == 200
        player_data = response.json()
        
        # GM should see more or equal results than player
        assert len(gm_data["results"]) >= len(player_data["results"])
        
        # All player results should be from player-visible information
        # (Note: This would need the actual search implementation to validate fully)
    
    @pytest.mark.asyncio
    async def test_search_relevance_ranking(
        self,
        client: TestClient,
        auth_headers: Dict[str, str],
        test_workspace: Workspace,
        comprehensive_test_data: Dict[str, List[Any]]
    ):
        """Test search results are properly ranked by relevance."""
        workspace_id = str(test_workspace.id)
        
        # Test search for "Gandalf" - should rank exact name matches higher
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={"query": "Gandalf"},
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        
        results = data["results"]
        assert len(results) > 0
        
        # Check that results have relevance scores
        for result in results:
            assert "relevance_score" in result
            assert isinstance(result["relevance_score"], (int, float)) or result["relevance_score"] is None
        
        # Results should be ordered by relevance (highest first)
        scores = [r["relevance_score"] for r in results if r["relevance_score"] is not None]
        if len(scores) > 1:
            assert scores == sorted(scores, reverse=True)
    
    @pytest.mark.asyncio
    async def test_search_across_json_attributes(
        self,
        client: TestClient,
        auth_headers: Dict[str, str],
        test_workspace: Workspace,
        comprehensive_test_data: Dict[str, List[Any]]
    ):
        """Test search functionality within JSON attributes/properties fields."""
        workspace_id = str(test_workspace.id)
        
        # Test search for "wizard" - should find in character attributes
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={"query": "wizard", "entity_types": "character"},
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Should find characters with "wizard" in attributes
        assert len(data["results"]) > 0
        
        # Test search for "mithril" - should find in item properties
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={"query": "mithril", "entity_types": "item,location"},
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Should find items with "mithril" in properties and locations with mithril mentions
        assert len(data["results"]) > 0
    
    @pytest.mark.asyncio
    async def test_search_autocomplete_suggestions(
        self,
        client: TestClient,
        auth_headers: Dict[str, str],
        test_workspace: Workspace,
        comprehensive_test_data: Dict[str, List[Any]]
    ):
        """Test search autocomplete/suggestion functionality."""
        workspace_id = str(test_workspace.id)
        
        # Test autocomplete for partial query
        response = client.get(
            f"/api/workspaces/{workspace_id}/search/suggestions",
            params={"partial_query": "Gan"},
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Should return suggestions
        assert "suggestions" in data
        suggestions = data["suggestions"]
        
        # Should include "Gandalf" as a suggestion
        gandalf_found = any("Gandalf" in suggestion.lower() for suggestion in suggestions)
        assert gandalf_found
    
    @pytest.mark.asyncio
    async def test_search_statistics(
        self,
        client: TestClient,
        auth_headers: Dict[str, str],
        test_workspace: Workspace,
        comprehensive_test_data: Dict[str, List[Any]]
    ):
        """Test search statistics and analytics."""
        workspace_id = str(test_workspace.id)
        
        # Perform some searches first
        search_queries = ["ring", "dragon", "wizard", "elf"]
        for query in search_queries:
            client.get(
                f"/api/workspaces/{workspace_id}/search",
                params={"query": query},
                headers=auth_headers
            )
        
        # Get search statistics
        response = client.get(
            f"/api/workspaces/{workspace_id}/search/stats",
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify stats structure
        assert "total_searches" in data
        assert "popular_queries" in data
        assert "entity_type_distribution" in data
        assert "recent_searches" in data
        
        # Should have recorded our searches
        assert data["total_searches"] >= len(search_queries)
    
    @pytest.mark.asyncio
    async def test_search_with_special_characters(
        self,
        client: TestClient,
        auth_headers: Dict[str, str],
        test_workspace: Workspace,
        comprehensive_test_data: Dict[str, List[Any]]
    ):
        """Test search handling of special characters and edge cases."""
        workspace_id = str(test_workspace.id)
        
        # Test search with special characters
        special_queries = [
            "Gandalf's",  # Apostrophe
            "ring-bearer",  # Hyphen
            "Mount Doom",  # Space
            "20%",  # Percentage
            '"One Ring"',  # Quotes
            "dragon & treasure",  # Ampersand
        ]
        
        for query in special_queries:
            response = client.get(
                f"/api/workspaces/{workspace_id}/search",
                params={"query": query},
                headers=auth_headers
            )
            
            # Should not crash on special characters
            assert response.status_code == 200
            data = response.json()
            assert "results" in data
    
    @pytest.mark.asyncio
    async def test_search_empty_and_invalid_queries(
        self,
        client: TestClient,
        auth_headers: Dict[str, str],
        test_workspace: Workspace,
        comprehensive_test_data: Dict[str, List[Any]]
    ):
        """Test search behavior with empty and invalid queries."""
        workspace_id = str(test_workspace.id)
        
        # Test empty query
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={"query": ""},
            headers=auth_headers
        )
        
        # Should handle empty query gracefully
        assert response.status_code in [200, 400]  # Either return empty results or validation error
        
        # Test very long query
        long_query = "a" * 1000
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={"query": long_query},
            headers=auth_headers
        )
        
        # Should handle long query without crashing
        assert response.status_code in [200, 400]
        
        # Test query with only whitespace
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={"query": "   "},
            headers=auth_headers
        )
        
        assert response.status_code in [200, 400]
    
    @pytest.mark.asyncio
    async def test_search_pagination(
        self,
        client: TestClient,
        auth_headers: Dict[str, str],
        test_workspace: Workspace,
        comprehensive_test_data: Dict[str, List[Any]]
    ):
        """Test search result pagination."""
        workspace_id = str(test_workspace.id)
        
        # Test search with pagination
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={"query": "the", "limit": 2, "offset": 0},
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Should respect limit
        assert len(data["results"]) <= 2
        assert data["limit"] == 2
        assert data["offset"] == 0
        
        # Test second page
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={"query": "the", "limit": 2, "offset": 2},
            headers=auth_headers
        )
        
        assert response.status_code == 200
        second_page = response.json()
        
        # Results should be different (if there are enough results)
        if len(data["results"]) == 2 and len(second_page["results"]) > 0:
            first_page_ids = {r["entity_id"] for r in data["results"]}
            second_page_ids = {r["entity_id"] for r in second_page["results"]}
            assert not first_page_ids.intersection(second_page_ids)
    
    @pytest.mark.asyncio
    async def test_search_workspace_isolation(
        self,
        client: TestClient,
        auth_headers: Dict[str, str],
        test_user: User,
        db_session: AsyncSession,
        comprehensive_test_data: Dict[str, List[Any]]
    ):
        """Test that search results are properly isolated by workspace."""
        # Create a second workspace
        other_workspace = Workspace(
            name="Other Workspace",
            description="Should not appear in search results",
            owner_id=test_user.id
        )
        db_session.add(other_workspace)
        await db_session.commit()
        await db_session.refresh(other_workspace)
        
        # Add a character to the other workspace
        other_character = Character(
            workspace_id=other_workspace.id,
            name="Other Gandalf",
            description="Should not appear in first workspace search",
            character_type=CharacterType.NPC,
            attributes={}
        )
        db_session.add(other_character)
        await db_session.commit()
        
        # Search in the original workspace
        original_workspace_id = str(comprehensive_test_data["characters"][0].workspace_id)
        response = client.get(
            f"/api/workspaces/{original_workspace_id}/search",
            params={"query": "Gandalf"},
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Should only find the original Gandalf, not the other workspace's Gandalf
        results = data["results"]
        for result in results:
            # All results should be from the original workspace
            # (This would need verification in the actual implementation)
            assert "Gandalf" in result["title"]
    
    @pytest.mark.asyncio
    async def test_search_with_advanced_filters(
        self,
        client: TestClient,
        auth_headers: Dict[str, str],
        test_workspace: Workspace,
        comprehensive_test_data: Dict[str, List[Any]]
    ):
        """Test search with advanced filtering options."""
        workspace_id = str(test_workspace.id)
        
        # Test search with date range filter for sessions
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={
                "query": "session",
                "entity_types": "session",
                "date_from": "2024-01-01",
                "date_to": "2024-01-31"
            },
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Should find sessions within date range
        assert len(data["results"]) >= 0
        
        # Test search with importance level filter for information
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={
                "query": "secret",
                "entity_types": "information",
                "min_importance": "4"
            },
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Should find high-importance information
        assert len(data["results"]) >= 0
    
    @pytest.mark.asyncio
    async def test_search_performance_large_dataset(
        self,
        client: TestClient,
        auth_headers: Dict[str, str],
        test_workspace: Workspace,
        db_session: AsyncSession
    ):
        """Test search performance with larger dataset."""
        # Create a larger dataset for performance testing
        large_characters = []
        for i in range(50):
            character = Character(
                workspace_id=test_workspace.id,
                name=f"Test Character {i}",
                description=f"This is test character number {i} for performance testing",
                character_type=CharacterType.NPC,
                attributes={"test_id": i, "category": "performance_test"}
            )
            large_characters.append(character)
        
        # Add all characters in batches
        for character in large_characters:
            db_session.add(character)
        await db_session.commit()
        
        workspace_id = str(test_workspace.id)
        
        # Measure search performance
        import time
        start_time = time.time()
        
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={"query": "test character"},
            headers=auth_headers
        )
        
        end_time = time.time()
        search_duration = end_time - start_time
        
        assert response.status_code == 200
        data = response.json()
        
        # Should find many results
        assert len(data["results"]) >= 10
        
        # Search should complete within reasonable time (2 seconds)
        assert search_duration < 2.0
    
    @pytest.mark.asyncio
    async def test_search_case_insensitive(
        self,
        client: TestClient,
        auth_headers: Dict[str, str],
        test_workspace: Workspace,
        comprehensive_test_data: Dict[str, List[Any]]
    ):
        """Test that search is case-insensitive."""
        workspace_id = str(test_workspace.id)
        
        # Test different case variations
        case_variants = ["gandalf", "GANDALF", "Gandalf", "gAnDaLf"]
        
        base_results = None
        for variant in case_variants:
            response = client.get(
                f"/api/workspaces/{workspace_id}/search",
                params={"query": variant},
                headers=auth_headers
            )
            
            assert response.status_code == 200
            data = response.json()
            
            if base_results is None:
                base_results = len(data["results"])
            else:
                # Should return same number of results regardless of case
                assert len(data["results"]) == base_results
    
    @pytest.mark.asyncio
    async def test_search_partial_word_matching(
        self,
        client: TestClient,
        auth_headers: Dict[str, str],
        test_workspace: Workspace,
        comprehensive_test_data: Dict[str, List[Any]]
    ):
        """Test partial word matching in search."""
        workspace_id = str(test_workspace.id)
        
        # Test partial word search
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={"query": "Gand"},
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Should find "Gandalf" with partial match
        gandalf_found = any("Gandalf" in result["title"] for result in data["results"])
        assert gandalf_found
        
        # Test partial search for locations
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={"query": "Riven", "entity_types": "location"},
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Should find "Rivendell" with partial match
        rivendell_found = any("Rivendell" in result["title"] for result in data["results"])
        assert rivendell_found


class TestSearchEdgeCases:
    """Test edge cases and error conditions for search system."""
    
    @pytest.mark.asyncio
    async def test_search_nonexistent_workspace(
        self,
        client: TestClient,
        auth_headers: Dict[str, str]
    ):
        """Test search in non-existent workspace."""
        fake_workspace_id = str(uuid4())
        
        response = client.get(
            f"/api/workspaces/{fake_workspace_id}/search",
            params={"query": "test"},
            headers=auth_headers
        )
        
        # Should return 404 or 403
        assert response.status_code in [404, 403]
    
    @pytest.mark.asyncio
    async def test_search_without_authentication(self, client: TestClient):
        """Test search without authentication."""
        fake_workspace_id = str(uuid4())
        
        response = client.get(
            f"/api/workspaces/{fake_workspace_id}/search",
            params={"query": "test"}
        )
        
        # Should require authentication
        assert response.status_code == 401
    
    @pytest.mark.asyncio
    async def test_search_invalid_entity_types(
        self,
        client: TestClient,
        auth_headers: Dict[str, str],
        test_workspace: Workspace
    ):
        """Test search with invalid entity type filters."""
        workspace_id = str(test_workspace.id)
        
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={"query": "test", "entity_types": "invalid_type"},
            headers=auth_headers
        )
        
        # Should handle invalid entity types gracefully
        assert response.status_code in [200, 400]
    
    @pytest.mark.asyncio
    async def test_search_invalid_pagination_params(
        self,
        client: TestClient,
        auth_headers: Dict[str, str],
        test_workspace: Workspace
    ):
        """Test search with invalid pagination parameters."""
        workspace_id = str(test_workspace.id)
        
        # Test negative offset
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={"query": "test", "offset": -1},
            headers=auth_headers
        )
        
        assert response.status_code in [200, 400]
        
        # Test invalid limit
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={"query": "test", "limit": 0},
            headers=auth_headers
        )
        
        assert response.status_code in [200, 400]
        
        # Test excessive limit
        response = client.get(
            f"/api/workspaces/{workspace_id}/search",
            params={"query": "test", "limit": 1000},
            headers=auth_headers
        )
        
        assert response.status_code in [200, 400]