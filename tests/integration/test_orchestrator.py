"""
Integration tests for orchestrator
"""
import pytest
from unittest.mock import Mock, AsyncMock, patch
from src.agents.orchestrator import Orchestrator, ExecutionResult, ActionLog

class TestOrchestrator:
    """Test orchestrator integration"""
    
    @pytest.fixture
    def mock_orchestrator(self):
        """Create orchestrator with mocked dependencies"""
        with patch('src.agents.orchestrator.LLMClientFactory') as mock_llm_factory, \
             patch('src.agents.orchestrator.PlaywrightRunner') as mock_playwright, \
             patch('src.agents.orchestrator.NERExtractor') as mock_ner, \
             patch('src.agents.orchestrator.SQLiteRepository') as mock_storage:
            
            # Mock LLM client
            mock_llm_client = AsyncMock()
            mock_llm_client.parse_intent.return_value = [
                {"action": "open_url", "url": "https://amazon.com"},
                {"action": "search", "text": "smartphone", "selector": "input#search"},
                {"action": "extract", "selector": ".product", "meta": {"extract_fields": ["title", "price"]}}
            ]
            mock_llm_factory.create_client.return_value = mock_llm_client
            
            # Mock Playwright runner
            mock_playwright_instance = AsyncMock()
            mock_playwright_instance.start.return_value = None
            mock_playwright_instance.stop.return_value = None
            mock_playwright_instance.open_url.return_value = {"success": True, "url": "https://amazon.com"}
            mock_playwright_instance.search.return_value = {"success": True, "query": "smartphone"}
            mock_playwright_instance.extract.return_value = {
                "success": True,
                "data": {"item_1": {"title": "Test Phone", "price": "19999"}}
            }
            mock_playwright_instance.get_page_text.return_value = "Test Phone ₹19,999 4.5 stars"
            mock_playwright_instance.get_current_url.return_value = "https://amazon.com/product/123"
            mock_playwright.return_value = mock_playwright_instance
            
            # Mock NER extractor
            mock_ner_instance = Mock()
            mock_ner_instance.extract.return_value = {
                "title": "Test Phone",
                "price": 19999.0,
                "rating": 4.5,
                "specs": {"color": "Black"}
            }
            mock_ner.return_value = mock_ner_instance
            
            # Mock storage
            mock_storage_instance = AsyncMock()
            mock_storage.return_value = mock_storage_instance
            
            orchestrator = Orchestrator()
            return orchestrator
    
    @pytest.mark.asyncio
    async def test_execute_command_success(self, mock_orchestrator):
        """Test successful command execution"""
        result = await mock_orchestrator.execute_command(
            command="Find smartphone on Amazon",
            options={"site": "amazon", "demo": False, "dry_run": False},
            request_id="test-123",
            user_id="test-user"
        )
        
        assert "plan" in result
        assert "result" in result
        assert result["result"]["selected_item"]["title"] == "Test Phone"
        assert result["result"]["selected_item"]["price"] == 19999.0
        assert len(result["result"]["action_log"]) == 3
    
    @pytest.mark.asyncio
    async def test_execute_command_dry_run(self, mock_orchestrator):
        """Test dry run execution"""
        result = await mock_orchestrator.execute_command(
            command="Find smartphone on Amazon",
            options={"site": "amazon", "demo": False, "dry_run": True},
            request_id="test-123",
            user_id="test-user"
        )
        
        assert "plan" in result
        assert result["result"] is None
        assert len(result["plan"]) == 3
    
    @pytest.mark.asyncio
    async def test_execute_command_with_fallback_plan(self, mock_orchestrator):
        """Test command execution with fallback plan"""
        # Mock LLM to raise exception
        mock_orchestrator.llm_client.parse_intent.side_effect = Exception("LLM Error")
        
        result = await mock_orchestrator.execute_command(
            command="Find smartphone on Amazon",
            options={"site": "amazon", "demo": False, "dry_run": False},
            request_id="test-123",
            user_id="test-user"
        )
        
        assert "plan" in result
        assert "result" in result
        # Should use fallback plan
        assert len(result["plan"]) == 3
    
    @pytest.mark.asyncio
    async def test_execute_plan_with_failed_action(self, mock_orchestrator):
        """Test plan execution with failed action"""
        # Mock Playwright to fail on search
        mock_orchestrator.playwright_runner.search.return_value = {
            "success": False,
            "error": "Search failed"
        }
        
        result = await mock_orchestrator.execute_command(
            command="Find smartphone on Amazon",
            options={"site": "amazon", "demo": False, "dry_run": False},
            request_id="test-123",
            user_id="test-user"
        )
        
        assert "result" in result
        assert result["result"]["selected_item"] is None
        assert len(result["result"]["action_log"]) == 2  # Should stop after failed action
        assert result["result"]["action_log"][1]["status"] == "failed"
    
    def test_load_site_config(self, mock_orchestrator):
        """Test site configuration loading"""
        with patch('builtins.open', mock_open_site_config()):
            config = mock_orchestrator._load_site_config("amazon")
            
            assert config["site_name"] == "amazon"
            assert "selectors" in config
            assert "base_url" in config
    
    def test_enhance_plan_with_selectors(self, mock_orchestrator):
        """Test plan enhancement with site selectors"""
        plan = [
            {"action": "search", "text": "smartphone"},
            {"action": "extract", "meta": {"extract_fields": ["title"]}}
        ]
        
        site_config = {
            "selectors": {
                "search_box": "input#search",
                "product_card": ".product"
            }
        }
        
        enhanced_plan = mock_orchestrator._enhance_plan_with_selectors(plan, site_config)
        
        assert enhanced_plan[0]["selector"] == "input#search"
        assert enhanced_plan[1]["selector"] == ".product"
    
    def test_create_fallback_plan(self, mock_orchestrator):
        """Test fallback plan creation"""
        with patch('builtins.open', mock_open_site_config()):
            plan = mock_orchestrator._create_fallback_plan(
                "Find smartphone",
                {"site": "amazon"}
            )
            
            assert len(plan) == 3
            assert plan[0]["action"] == "open_url"
            assert plan[1]["action"] == "search"
            assert plan[2]["action"] == "extract"

def mock_open_site_config():
    """Mock site configuration file"""
    import yaml
    config_data = {
        "site_name": "amazon",
        "base_url": "https://www.amazon.in",
        "selectors": {
            "search_box": "input#search",
            "product_card": ".product"
        }
    }
    
    mock_file = Mock()
    mock_file.__enter__.return_value = mock_file
    mock_file.__exit__.return_value = None
    mock_file.read.return_value = yaml.dump(config_data)
    
    return Mock(return_value=mock_file)
