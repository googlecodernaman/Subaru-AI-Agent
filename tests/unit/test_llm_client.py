"""
Unit tests for LLM client
"""
import pytest
import json
from unittest.mock import Mock, patch, AsyncMock
from src.nlu.llm_client import GroqLLMClient, OllamaLLMClient, LLMClientFactory, LLMSchemaError

class TestGroqLLMClient:
    """Test Groq LLM client"""
    
    @pytest.fixture
    def mock_groq_client(self):
        """Mock Groq client"""
        with patch('src.nlu.llm_client.httpx.AsyncClient') as mock_client:
            yield mock_client
    
    def test_init_with_api_key(self):
        """Test initialization with API key"""
        client = GroqLLMClient(api_key="test-key")
        assert client.api_key == "test-key"
        assert client.model == "llama3-8b-8192"
    
    def test_init_without_api_key(self):
        """Test initialization without API key"""
        with patch.dict('os.environ', {'GROQ_API_KEY': 'env-key'}):
            client = GroqLLMClient()
            assert client.api_key == "env-key"
    
    def test_init_missing_api_key(self):
        """Test initialization with missing API key"""
        with patch.dict('os.environ', {}, clear=True):
            with pytest.raises(ValueError, match="GROQ_API_KEY environment variable is required"):
                GroqLLMClient()
    
    @pytest.mark.asyncio
    async def test_parse_intent_success(self, mock_groq_client):
        """Test successful intent parsing"""
        # Mock response
        mock_response = Mock()
        mock_response.json.return_value = {
            "choices": [{
                "message": {
                    "content": '[{"action": "open_url", "url": "https://amazon.com"}]'
                }
            }]
        }
        mock_response.raise_for_status.return_value = None
        
        mock_client_instance = AsyncMock()
        mock_client_instance.post.return_value = mock_response
        mock_groq_client.return_value.__aenter__.return_value = mock_client_instance
        
        client = GroqLLMClient(api_key="test-key")
        result = await client.parse_intent("Find smartphone on Amazon")
        
        assert result == [{"action": "open_url", "url": "https://amazon.com"}]
    
    @pytest.mark.asyncio
    async def test_parse_intent_invalid_json(self, mock_groq_client):
        """Test intent parsing with invalid JSON response"""
        # Mock response with invalid JSON
        mock_response = Mock()
        mock_response.json.return_value = {
            "choices": [{
                "message": {
                    "content": "Invalid JSON response"
                }
            }]
        }
        mock_response.raise_for_status.return_value = None
        
        mock_client_instance = AsyncMock()
        mock_client_instance.post.return_value = mock_response
        mock_groq_client.return_value.__aenter__.return_value = mock_client_instance
        
        client = GroqLLMClient(api_key="test-key")
        
        with pytest.raises(LLMSchemaError):
            await client.parse_intent("Find smartphone on Amazon")
    
    @pytest.mark.asyncio
    async def test_parse_intent_schema_validation_failure(self, mock_groq_client):
        """Test intent parsing with schema validation failure"""
        # Mock response with invalid schema
        mock_response = Mock()
        mock_response.json.return_value = {
            "choices": [{
                "message": {
                    "content": '[{"invalid_action": "test"}]'
                }
            }]
        }
        mock_response.raise_for_status.return_value = None
        
        mock_client_instance = AsyncMock()
        mock_client_instance.post.return_value = mock_response
        mock_groq_client.return_value.__aenter__.return_value = mock_client_instance
        
        client = GroqLLMClient(api_key="test-key")
        
        with pytest.raises(LLMSchemaError):
            await client.parse_intent("Find smartphone on Amazon")

class TestOllamaLLMClient:
    """Test Ollama LLM client"""
    
    @pytest.fixture
    def mock_ollama_client(self):
        """Mock Ollama client"""
        with patch('src.nlu.llm_client.httpx.AsyncClient') as mock_client:
            yield mock_client
    
    def test_init(self):
        """Test initialization"""
        client = OllamaLLMClient(host="http://localhost:11434", model="llama3")
        assert client.host == "http://localhost:11434"
        assert client.model == "llama3"
    
    @pytest.mark.asyncio
    async def test_parse_intent_success(self, mock_ollama_client):
        """Test successful intent parsing"""
        # Mock response
        mock_response = Mock()
        mock_response.json.return_value = {
            "response": '[{"action": "open_url", "url": "https://amazon.com"}]'
        }
        mock_response.raise_for_status.return_value = None
        
        mock_client_instance = AsyncMock()
        mock_client_instance.post.return_value = mock_response
        mock_ollama_client.return_value.__aenter__.return_value = mock_client_instance
        
        client = OllamaLLMClient()
        result = await client.parse_intent("Find smartphone on Amazon")
        
        assert result == [{"action": "open_url", "url": "https://amazon.com"}]

class TestLLMClientFactory:
    """Test LLM client factory"""
    
    def test_create_groq_client(self):
        """Test creating Groq client"""
        with patch('src.nlu.llm_client.GroqLLMClient') as mock_groq:
            client = LLMClientFactory.create_client("groq", api_key="test-key")
            mock_groq.assert_called_once_with(api_key="test-key")
    
    def test_create_ollama_client(self):
        """Test creating Ollama client"""
        with patch('src.nlu.llm_client.OllamaLLMClient') as mock_ollama:
            client = LLMClientFactory.create_client("ollama", host="http://localhost:11434")
            mock_ollama.assert_called_once_with(host="http://localhost:11434")
    
    def test_create_unsupported_client(self):
        """Test creating unsupported client"""
        with pytest.raises(ValueError, match="Unsupported LLM provider"):
            LLMClientFactory.create_client("unsupported")
