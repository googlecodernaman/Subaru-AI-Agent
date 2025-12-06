"""
Enhanced LLM client with Gemini API and intelligent multi-step planning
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
    
    @abstractmethod
    async def analyze_context(self, command: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze context and provide intelligent next steps"""
        pass
    
    @abstractmethod
    async def select_sites(self, command: str) -> List[str]:
        """Intelligently select relevant sites for the task"""
        pass

class GeminiLLMClient(LLMClient):
    """Google Gemini API client implementation"""
    
    def __init__(self, api_key: Optional[str] = None, model: str = "gemini-1.5-flash"):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.model = model
        self.base_url = "https://generativelanguage.googleapis.com/v1beta"
        self.schema = self._load_schema()
        
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY environment variable is required")
    
    def _load_schema(self) -> Dict[str, Any]:
        """Load JSON schema for plan validation"""
        schema_path = os.path.join(os.path.dirname(__file__), "intent_schema.json")
        try:
            with open(schema_path, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            logger.warning("Schema file not found, using flexible validation")
            return {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "action": {"type": "string"},
                        "selector": {"type": "string"},
                        "text": {"type": "string"},
                        "url": {"type": "string"},
                        "meta": {"type": "object"},
                        "details": {"type": "string"},
                        "criteria": {"type": "string"},
                        "order": {"type": "string"},
                        "value": {"type": "string"},
                        "limit": {"type": "integer"},
                        "product_ids": {"type": "string"}
                    },
                    "required": ["action"],
                    "additionalProperties": True
                }
            }
    
    @retry(config=RetryConfig(max_attempts=3, base_delay=1.0), exceptions=(httpx.HTTPError, httpx.TimeoutException))
    async def parse_intent(self, command: str) -> List[Dict[str, Any]]:
        """Parse natural language command into structured plan using Gemini"""
        
        system_prompt = """You are an intelligent e-commerce agent planner. Convert user commands into structured action plans.

Available actions:
- open_url: Navigate to a website
- search: Search for products using search box
- click: Click on elements
- extract: Extract product information
- scroll: Scroll the page
- wait: Wait for elements to load

IMPORTANT: Return ONLY valid JSON without any comments, explanations, or code blocks.
Each action must have at least an "action" field. Use simple string values only.

Example format:
[
  {"action": "open_url", "url": "https://amazon.in"},
  {"action": "search", "text": "smartphone"},
  {"action": "extract"}
]"""

        user_prompt = f"User command: '{command}'\n\nReturn ONLY the JSON array, no explanations:"
        
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{self.base_url}/models/{self.model}:generateContent",
                    params={"key": self.api_key},
                    json={
                        "contents": [
                            {
                                "parts": [
                                    {"text": f"{system_prompt}\n\n{user_prompt}"}
                                ]
                            }
                        ],
                        "generationConfig": {
                            "temperature": 0.3,
                            "topP": 0.8,
                            "maxOutputTokens": 2048
                        }
                    },
                    headers={"Content-Type": "application/json"}
                )
                
                if response.status_code != 200:
                    logger.error(f"Gemini API error: {response.status_code} - {response.text}")
                    raise LLMSchemaError(f"API error: {response.status_code}")
                
                result = response.json()
                
                if "candidates" not in result or not result["candidates"]:
                    logger.error(f"No candidates in Gemini response: {result}")
                    raise LLMSchemaError("No response candidates from Gemini")
                
                content = result["candidates"][0]["content"]["parts"][0]["text"]
                
                # Clean the response - remove comments and extra text
                import re
                
                # Extract JSON from code blocks
                json_match = re.search(r'```json\s*(.*?)\s*```', content, re.DOTALL)
                if json_match:
                    content = json_match.group(1)
                else:
                    # Look for JSON array pattern
                    json_match = re.search(r'\[.*\]', content, re.DOTALL)
                    if json_match:
                        content = json_match.group()
                    else:
                        logger.error(f"No JSON found in response: {content}")
                        raise LLMSchemaError("No valid JSON in response")
                
                # Remove comments from JSON
                content = re.sub(r'//.*(?=\n|$)', '', content)  # Remove line comments
                content = re.sub(r'/\*.*?\*/', '', content, flags=re.DOTALL)  # Remove block comments
                
                # Remove invalid control characters
                import unicodedata
                content = ''.join(char for char in content if unicodedata.category(char)[0] != 'C' or char in '\r\n\t')
                
                # Clean up formatting
                content = content.strip()
                
                try:
                    parsed_plan = json.loads(content)
                    validate(parsed_plan, self.schema)
                    logger.info(f"Successfully parsed and validated plan with {len(parsed_plan)} steps")
                    return parsed_plan
                except (json.JSONDecodeError, ValidationError) as e:
                    logger.warning(f"Initial parsing failed: {e}")
                    logger.debug(f"Content causing issue: {content[:500]}...")
                    
                    # Try to fix common JSON issues
                    try:
                        # Fix incomplete URLs
                        fixed_content = content
                        
                        # Replace incomplete URL patterns
                        fixed_content = re.sub(r'"url":\s*"https:\s*"', '"url": "https://amazon.in"', fixed_content)
                        fixed_content = re.sub(r'"url":\s*"https:\s*{', '"url": "https://amazon.in",\n  {', fixed_content)
                        fixed_content = re.sub(r'"url":\s*"https:\s*\}', '"url": "https://amazon.in"\n  }', fixed_content)
                        
                        # Fix missing opening braces after URLs
                        fixed_content = re.sub(r'"https:\s*{', '"https://amazon.in"\n  },\n  {', fixed_content)
                        
                        # Fix completely malformed entries - remove them entirely  
                        lines = fixed_content.split('\n')
                        clean_lines = []
                        for line in lines:
                            # Skip lines with incomplete JSON
                            if '"url": "https:' in line and not line.strip().endswith('",') and not line.strip().endswith('"'):
                                continue
                            clean_lines.append(line)
                        
                        fixed_content = '\n'.join(clean_lines)
                        
                        # Remove any remaining control characters more aggressively
                        fixed_content = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', fixed_content)
                        
                        # Ensure proper JSON structure
                        if not fixed_content.strip().startswith('['):
                            fixed_content = '[' + fixed_content
                        if not fixed_content.strip().endswith(']'):
                            fixed_content = fixed_content + ']'
                        
                        parsed_plan = json.loads(fixed_content)
                        validate(parsed_plan, self.schema)
                        logger.info(f"Successfully parsed plan after fixing with {len(parsed_plan)} steps")
                        return parsed_plan
                        
                    except (json.JSONDecodeError, ValidationError) as e2:
                        logger.error(f"Failed to fix JSON: {e2}")
                        logger.error(f"Original content: {content[:200]}...")
                        logger.error(f"Fixed content: {fixed_content[:200]}...")
                        
                        # Last resort: create a simple fallback plan
                        logger.warning("Creating fallback plan due to parsing failures")
                        return [
                            {"action": "open_url", "url": "https://amazon.in"},
                            {"action": "search", "text": "smartphone"},
                            {"action": "extract"}
                        ]
                    
        except Exception as e:
            logger.error(f"Failed to parse intent with Gemini: {e}")
            raise
    
    async def select_sites(self, command: str) -> List[str]:
        """Intelligently select relevant sites based on command"""
        
        site_descriptions = {
            "amazon.in": "General e-commerce: electronics, smartphones, books, home appliances, fashion",
            "flipkart.com": "General e-commerce: electronics, smartphones, fashion, home goods",
            "thesouledstore.com": "Fashion merchandise: t-shirts, hoodies, pop culture apparel, accessories",
            "bewakoof.com": "Trendy fashion: casual wear, graphic t-shirts, hoodies, footwear",
            "blinkit.com": "Quick commerce: groceries, daily essentials, fresh produce, household items"
        }
        
        prompt = f"""Given this user command: "{command}"

Available sites and their specialties:
{json.dumps(site_descriptions, indent=2)}

Select the most relevant sites for this task. Consider:
- What type of products/services are needed
- Site specializations and strengths
- User intent and context

Return ONLY a JSON array of site domains in order of relevance.
Example: ["amazon.in", "flipkart.com"]"""

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.post(
                    f"{self.base_url}/models/{self.model}:generateContent",
                    params={"key": self.api_key},
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {
                            "temperature": 0.2,
                            "maxOutputTokens": 512
                        }
                    },
                    headers={"Content-Type": "application/json"}
                )
                
                if response.status_code == 200:
                    result = response.json()
                    if "candidates" in result and result["candidates"]:
                        content = result["candidates"][0]["content"]["parts"][0]["text"]
                        import re
                        json_match = re.search(r'\[.*\]', content, re.DOTALL)
                        if json_match:
                            try:
                                sites = json.loads(json_match.group())
                                if isinstance(sites, list):
                                    return sites
                            except json.JSONDecodeError:
                                pass
        except Exception as e:
            logger.warning(f"Site selection failed, using heuristic: {e}")
        
        # Fallback heuristic site selection
        command_lower = command.lower()
        
        if any(word in command_lower for word in ["grocery", "groceries", "food", "fresh", "daily", "essential", "restock"]):
            return ["blinkit.com"]
        
        if any(word in command_lower for word in ["merch", "merchandise", "tshirt", "hoodie", "apparel", "clothing", "fashion"]):
            if any(brand in command_lower for brand in ["naruto", "anime", "marvel", "disney", "pop culture"]):
                return ["thesouledstore.com", "bewakoof.com"]
            return ["bewakoof.com", "thesouledstore.com"]
        
        if "smartphone" in command_lower or "mobile" in command_lower or "phone" in command_lower:
            return ["amazon.in", "flipkart.com"]
        
        if "amazon" in command_lower:
            return ["amazon.in"]
        
        if "flipkart" in command_lower:
            return ["flipkart.com"]
            
        # Default: general e-commerce sites
        return ["amazon.in", "flipkart.com"]
    
    async def analyze_context(self, command: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze current context and suggest next intelligent actions"""
        
        prompt = f"""Analyze this e-commerce automation context and suggest next steps:

User Command: "{command}"
Current Context: {json.dumps(context, indent=2)}

Consider:
- What has been accomplished so far
- What information is still needed
- How to make the search more effective
- User preferences and requirements
- Site-specific navigation patterns

Provide intelligent next steps as JSON with fields:
- next_actions: Array of specific actions to take
- reasoning: Why these actions are recommended
- user_value: How this helps the user

Return ONLY valid JSON."""

        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                response = await client.post(
                    f"{self.base_url}/models/{self.model}:generateContent",
                    params={"key": self.api_key},
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {
                            "temperature": 0.4,
                            "maxOutputTokens": 1024
                        }
                    }
                )
                
                if response.status_code == 200:
                    result = response.json()
                    if "candidates" in result and result["candidates"]:
                        content = result["candidates"][0]["content"]["parts"][0]["text"]
                        import re
                        json_match = re.search(r'\{.*\}', content, re.DOTALL)
                        if json_match:
                            try:
                                return json.loads(json_match.group())
                            except json.JSONDecodeError:
                                pass
        except Exception as e:
            logger.warning(f"Context analysis failed: {e}")
        
        return {"next_actions": [], "reasoning": "Context analysis unavailable", "user_value": "Continuing with basic flow"}
    
    async def summarize(self, text: str) -> str:
        """Summarize text content"""
        prompt = f"Summarize this content concisely:\n\n{text[:2000]}"
        
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.post(
                    f"{self.base_url}/models/{self.model}:generateContent",
                    params={"key": self.api_key},
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {
                            "temperature": 0.3,
                            "maxOutputTokens": 256
                        }
                    }
                )
                
                if response.status_code == 200:
                    result = response.json()
                    if "candidates" in result and result["candidates"]:
                        return result["candidates"][0]["content"]["parts"][0]["text"]
        except Exception as e:
            logger.warning(f"Summarization failed: {e}")
        
        return text[:200] + "..." if len(text) > 200 else text

# Legacy Groq client for backward compatibility
class GroqLLMClient(LLMClient):
    """Groq LLM client implementation (legacy)"""
    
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
            return {"type": "array", "items": {"type": "object", "properties": {"action": {"type": "string"}}, "required": ["action"]}}
    
    async def parse_intent(self, command: str) -> List[Dict[str, Any]]:
        # Legacy implementation - simplified for backward compatibility
        return [
            {"action": "open_url"},
            {"action": "search", "text": command},
            {"action": "extract_results"}
        ]
    
    async def summarize(self, text: str) -> str:
        return text[:200] + "..." if len(text) > 200 else text
    
    async def analyze_context(self, command: str, context: Dict[str, Any]) -> Dict[str, Any]:
        return {"next_actions": [], "reasoning": "Legacy client", "user_value": "Basic functionality"}
    
    async def select_sites(self, command: str) -> List[str]:
        return ["amazon.in", "flipkart.com"]

class LLMClientFactory:
    """Factory for creating LLM clients"""
    
    @staticmethod
    def create_client(provider: str = "gemini", **kwargs) -> LLMClient:
        """Create LLM client based on provider"""
        if provider.lower() == "gemini":
            return GeminiLLMClient(**kwargs)
        elif provider.lower() == "groq":
            return GroqLLMClient(**kwargs)
        else:
            raise ValueError(f"Unsupported LLM provider: {provider}")
