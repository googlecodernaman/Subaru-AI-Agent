from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from enum import Enum
from .llm_client import LLMClient

class IntentType(Enum):
    NAVIGATE = "navigate"
    CLICK = "click"
    TYPE = "type"
    WAIT = "wait"
    EXTRACT = "extract"
    UNKNOWN = "unknown"

@dataclass
class Entity:
    """Named entity extracted from user input"""
    type: str
    value: str
    confidence: float
    start_pos: int
    end_pos: int

@dataclass
class Intent:
    """Parsed intent with entities"""
    type: IntentType
    confidence: float
    entities: List[Entity]
    raw_text: str

class IntentParser:
    """Parse user intents using LLM"""
    
    def __init__(self, llm_client: LLMClient):
        self.llm_client = llm_client
        self.intent_schema = {
            "type": "object",
            "properties": {
                "intent": {
                    "type": "string",
                    "enum": [intent.value for intent in IntentType]
                },
                "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                "entities": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "type": {"type": "string"},
                            "value": {"type": "string"},
                            "confidence": {"type": "number"},
                            "start_pos": {"type": "integer"},
                            "end_pos": {"type": "integer"}
                        }
                    }
                }
            }
        }
    
    async def parse_intent(self, user_input: str) -> Intent:
        """Parse user input into structured intent"""
        prompt = self._build_intent_prompt(user_input)
        
        try:
            response = await self.llm_client.generate_structured_response(
                prompt, self.intent_schema
            )
            
            intent_type = IntentType(response.get("intent", "unknown"))
            confidence = response.get("confidence", 0.0)
            entities_data = response.get("entities", [])
            
            entities = [
                Entity(
                    type=entity["type"],
                    value=entity["value"],
                    confidence=entity["confidence"],
                    start_pos=entity["start_pos"],
                    end_pos=entity["end_pos"]
                )
                for entity in entities_data
            ]
            
            return Intent(
                type=intent_type,
                confidence=confidence,
                entities=entities,
                raw_text=user_input
            )
            
        except Exception as e:
            # Fallback to unknown intent
            return Intent(
                type=IntentType.UNKNOWN,
                confidence=0.0,
                entities=[],
                raw_text=user_input
            )
    
    def _build_intent_prompt(self, user_input: str) -> str:
        """Build prompt for intent parsing"""
        return f"""
        Parse the following user input into a structured intent for web automation:
        
        User input: "{user_input}"
        
        Available intents:
        - navigate: User wants to go to a URL or page
        - click: User wants to click on an element
        - type: User wants to type text into an element
        - wait: User wants to wait for something
        - extract: User wants to extract data from the page
        - unknown: Intent is unclear
        
        Extract any relevant entities like URLs, element selectors, text content, etc.
        Return the result in the specified JSON schema.
        """
