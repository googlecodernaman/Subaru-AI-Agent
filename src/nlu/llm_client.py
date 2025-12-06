"""
LLM client abstraction for Browsing AI Agent
"""
import os
import json
import asyncio
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
import httpx
from jsonschema import validate, ValidationError
from ..utils.logging import get_logger
from ..utils.retry import retry, RetryConfig

logger = get_logger(__name__)

class LLMSchemaError(Exception):
    """Exception raised when LLM response doesn't match schema"""
    pass

class LLMClient(ABC):
    """Abstract base class for LLM clients"""
    
    @abstractmethod
    async def parse_intent(self, command: str) -> List[Dict[str, Any]]:
        """Parse natural language command into structured plan"""
        pass
    
    @abstractmethod
    async def summarize(self, text: str) -> str:
        """Summarize text content"""
        pass

class GroqLLMClient(LLMClient):
    """Groq LLM client implementation"""
    
    def __init__(self, api_key: Optional[str] = None, model: str = "llama3-8b-8192"):
        self.api_key = api_key or os.getenv("GROQ_API_KEY")
        self.model = model
        self.base_url = "https://api.groq.com/openai/v1"
        self.schema = self._load_schema()
        
        if not self.api_key:
            raise ValueError("GROQ_API_KEY environment variable is required")
    
    def _load_schema(self) -> Dict[str, Any]:
        """Load JSON schema for plan validation"""
        schema_path = os.path.join(os.path.dirname(__file__), "intent_schema.json")
        try:
            with open(schema_path, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            logger.warning(f"Schema file not found at {schema_path}, using default schema")
            return {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "enum": ["open_url", "search", "click", "extract", "add_to_cart", "scroll", "wait"]},
                        "selector": {"type": "string"},
                        "text": {"type": "string"},
                        "url": {"type": "string"},
                        "meta": {"type": "object"}
                    },
                    "required": ["action"]
                }
            }
    
    # Retry only on transport-level HTTP errors, not on schema/JSON issues which should surface immediately
    @retry(config=RetryConfig(max_attempts=3, base_delay=1.0), exceptions=(httpx.HTTPError,))
    async def parse_intent(self, command: str) -> List[Dict[str, Any]]:
        """Parse natural language command into structured plan"""
        prompt = self._build_plan_prompt(command)
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": self.model,
                        "messages": [
                            {
                                "role": "system",
                                "content": "You are a web automation expert. Parse user commands into structured JSON plans for web automation. Return ONLY valid JSON, no explanations."
                            },
                            {
                                "role": "user",
                                "content": prompt
                            }
                        ],
                        "temperature": 0.1,
                        "max_tokens": 2000
                    },
                    timeout=30.0
                )
                response.raise_for_status()
                
                result = response.json()
                content = result["choices"][0]["message"]["content"].strip()
                
                # Parse JSON response
                try:
                    plan = json.loads(content)
                except json.JSONDecodeError as e:
                    logger.error(f"Invalid JSON response from Groq: {content}")
                    raise LLMSchemaError(f"Invalid JSON response: {e}")
                
                # Validate against schema
                try:
                    validate(plan, self.schema)
                except ValidationError as e:
                    logger.error(f"Schema validation failed: {e}")
                    raise LLMSchemaError(f"Schema validation failed: {e}")
                
                logger.info(f"Successfully parsed command into {len(plan)} actions")
                return plan
                
        except httpx.HTTPError as e:
            logger.error(f"HTTP error calling Groq API: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error in parse_intent: {e}")
            raise
    
    async def summarize(self, text: str) -> str:
        """Summarize text content"""
        prompt = f"Summarize the following text in 2-3 sentences:\n\n{text}"
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": self.model,
                        "messages": [
                            {
                                "role": "user",
                                "content": prompt
                            }
                        ],
                        "temperature": 0.3,
                        "max_tokens": 200
                    },
                    timeout=15.0
                )
                response.raise_for_status()
                
                result = response.json()
                return result["choices"][0]["message"]["content"].strip()
                
        except Exception as e:
            logger.error(f"Error in summarize: {e}")
            return text[:200] + "..." if len(text) > 200 else text
    
    def _build_plan_prompt(self, command: str) -> str:
        """Build prompt for plan generation"""
        return f"""
User command: "{command}"

Instructions:
- Return only a JSON array following the schema. Do not include any explanatory text.
- Use actions: open_url, search, click, extract, add_to_cart, scroll, wait.
- Use 'search' step with text field of the search phrase.
- Use 'extract' to indicate what to scrape (e.g., price, rating, specs).
- Keep plan minimal and deterministic.
- For e-commerce sites, focus on finding products, extracting key information, and adding to cart.
- Stop at add_to_cart - do not proceed to checkout or payment.

Example for "Find smartphone under 20k on Amazon":
[
  {{"action": "open_url", "url": "https://www.amazon.in"}},
  {{"action": "search", "text": "smartphone under 20000", "selector": "input#twotabsearchtextbox"}},
  {{"action": "click", "selector": "input#nav-search-submit-button"}},
  {{"action": "extract", "selector": "div[data-component-type='s-search-result']", "meta": {{"extract_fields": ["title", "price", "rating"]}}}},
  {{"action": "click", "selector": "h2 a span"}},
  {{"action": "extract", "meta": {{"extract_fields": ["specs", "reviews"]}}}},
  {{"action": "add_to_cart", "selector": "#add-to-cart-button"}}
]
"""

class OllamaLLMClient(LLMClient):
    """Ollama LLM client implementation"""
    
    def __init__(self, host: str = "http://localhost:11434", model: str = "llama3"):
        self.host = host
        self.model = model
        self.schema = self._load_schema()
    
    def _load_schema(self) -> Dict[str, Any]:
        """Load JSON schema for plan validation"""
        schema_path = os.path.join(os.path.dirname(__file__), "intent_schema.json")
        try:
            with open(schema_path, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            logger.warning(f"Schema file not found at {schema_path}, using default schema")
            return {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "enum": ["open_url", "search", "click", "extract", "add_to_cart", "scroll", "wait"]},
                        "selector": {"type": "string"},
                        "text": {"type": "string"},
                        "url": {"type": "string"},
                        "meta": {"type": "object"}
                    },
                    "required": ["action"]
                }
            }
    
    @retry(config=RetryConfig(max_attempts=3, base_delay=1.0), exceptions=(httpx.HTTPError,))
    async def parse_intent(self, command: str) -> List[Dict[str, Any]]:
        """Parse natural language command into structured plan"""
        prompt = self._build_plan_prompt(command)
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.host}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": prompt,
                        "stream": False,
                        "options": {
                            "temperature": 0.1,
                            "top_p": 0.9
                        }
                    },
                    timeout=60.0
                )
                response.raise_for_status()
                
                result = response.json()
                content = result["response"].strip()
                
                # Parse JSON response
                try:
                    plan = json.loads(content)
                except json.JSONDecodeError as e:
                    logger.error(f"Invalid JSON response from Ollama: {content}")
                    raise LLMSchemaError(f"Invalid JSON response: {e}")
                
                # Validate against schema
                try:
                    validate(plan, self.schema)
                except ValidationError as e:
                    logger.error(f"Schema validation failed: {e}")
                    raise LLMSchemaError(f"Schema validation failed: {e}")
                
                logger.info(f"Successfully parsed command into {len(plan)} actions")
                return plan
                
        except httpx.HTTPError as e:
            logger.error(f"HTTP error calling Ollama API: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error in parse_intent: {e}")
            raise
    
    async def summarize(self, text: str) -> str:
        """Summarize text content"""
        prompt = f"Summarize the following text in 2-3 sentences:\n\n{text}"
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.host}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": prompt,
                        "stream": False,
                        "options": {
                            "temperature": 0.3
                        }
                    },
                    timeout=30.0
                )
                response.raise_for_status()
                
                result = response.json()
                return result["response"].strip()
                
        except Exception as e:
            logger.error(f"Error in summarize: {e}")
            return text[:200] + "..." if len(text) > 200 else text
    
    def _build_plan_prompt(self, command: str) -> str:
        """Build prompt for plan generation"""
        return f"""
User command: "{command}"

Instructions:
- Return only a JSON array following the schema. Do not include any explanatory text.
- Use actions: open_url, search, click, extract, add_to_cart, scroll, wait.
- Use 'search' step with text field of the search phrase.
- Use 'extract' to indicate what to scrape (e.g., price, rating, specs).
- Keep plan minimal and deterministic.
- For e-commerce sites, focus on finding products, extracting key information, and adding to cart.
- Stop at add_to_cart - do not proceed to checkout or payment.

Example for "Find smartphone under 20k on Amazon":
[
  {{"action": "open_url", "url": "https://www.amazon.in"}},
  {{"action": "search", "text": "smartphone under 20000", "selector": "input#twotabsearchtextbox"}},
  {{"action": "click", "selector": "input#nav-search-submit-button"}},
  {{"action": "extract", "selector": "div[data-component-type='s-search-result']", "meta": {{"extract_fields": ["title", "price", "rating"]}}}},
  {{"action": "click", "selector": "h2 a span"}},
  {{"action": "extract", "meta": {{"extract_fields": ["specs", "reviews"]}}}},
  {{"action": "add_to_cart", "selector": "#add-to-cart-button"}}
]
"""

class LLMClientFactory:
    """Factory for creating LLM clients"""
    
    @staticmethod
    def create_client(provider: str, **kwargs) -> LLMClient:
        """Create LLM client based on provider"""
        provider = provider.lower()
        
        if provider == "groq":
            return GroqLLMClient(**kwargs)
        elif provider == "ollama":
            return OllamaLLMClient(**kwargs)
        else:
            raise ValueError(f"Unsupported LLM provider: {provider}. Supported providers: groq, ollama")
