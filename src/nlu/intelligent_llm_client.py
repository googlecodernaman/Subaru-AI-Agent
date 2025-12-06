"""
Intelligent LLM Client for complex reasoning and decision making
"""
import os
import json
import asyncio
from typing import Dict, Any, List, Optional
import httpx
from jsonschema import validate, ValidationError
from ..utils.logging import get_logger
from ..utils.retry import retry, RetryConfig

logger = get_logger(__name__)

class IntelligentLLMClient:
    """Enhanced LLM client for intelligent reasoning"""
    
    def __init__(self, api_key: Optional[str] = None, model: str = "llama-3.1-8b-instant"):
        self.api_key = api_key or os.getenv("GROQ_API_KEY")
        self.model = model
        self.base_url = "https://api.groq.com/openai/v1"
        
        if not self.api_key:
            raise ValueError("GROQ_API_KEY environment variable is required")
    
    @retry(config=RetryConfig(max_attempts=3, base_delay=1.0))
    async def intelligent_reasoning(self, prompt: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """Perform intelligent reasoning with context"""
        
        system_prompt = """You are an intelligent shopping assistant with advanced reasoning capabilities. 
        You can analyze products, compare features, understand user preferences, and make informed recommendations.
        Always provide detailed reasoning for your decisions and be thorough in your analysis."""
        
        full_prompt = f"""
        Context: {json.dumps(context, indent=2) if context else "None"}
        
        Task: {prompt}
        
        Provide a comprehensive analysis with detailed reasoning. Return your response as valid JSON.
        """
        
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
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": full_prompt}
                        ],
                        "temperature": 0.1,
                        "max_tokens": 4000
                    },
                    timeout=60.0
                )
                response.raise_for_status()
                result = response.json()
                content = result["choices"][0]["message"]["content"].strip()
                
                # Try to parse as JSON
                try:
                    return json.loads(content)
                except json.JSONDecodeError:
                    # If not JSON, return as structured response
                    return {
                        "reasoning": content,
                        "success": True,
                        "raw_response": content
                    }
                    
        except httpx.HTTPError as e:
            logger.error(f"HTTP error in intelligent reasoning: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error in intelligent reasoning: {e}")
            raise
    
    async def analyze_user_preferences(self, command: str) -> Dict[str, Any]:
        """Analyze user command to extract preferences and requirements"""
        
        prompt = f"""
        Analyze this user command and extract detailed preferences and requirements:
        
        Command: "{command}"
        
        Extract and return as JSON:
        {{
            "budget": {{
                "min": null,
                "max": null,
                "currency": "INR",
                "flexibility": "high|medium|low"
            }},
            "brands": {{
                "preferred": [],
                "avoid": [],
                "flexibility": "high|medium|low"
            }},
            "features": {{
                "must_have": [],
                "nice_to_have": [],
                "avoid": [],
                "priority_order": []
            }},
            "quality_preferences": {{
                "rating_min": null,
                "review_count_min": null,
                "reliability_important": true,
                "warranty_important": true
            }},
            "usage_context": {{
                "primary_use": "",
                "frequency": "daily|weekly|occasional",
                "user_experience_level": "beginner|intermediate|expert"
            }},
            "decision_factors": {{
                "price_weight": 0.3,
                "quality_weight": 0.3,
                "reviews_weight": 0.2,
                "features_weight": 0.2
            }}
        }}
        """
        
        return await self.intelligent_reasoning(prompt)
    
    async def generate_search_strategy(self, command: str, preferences: Dict[str, Any], site: str) -> Dict[str, Any]:
        """Generate intelligent search strategy"""
        
        prompt = f"""
        Generate an intelligent search strategy for this shopping task:
        
        Command: "{command}"
        User Preferences: {json.dumps(preferences, indent=2)}
        Target Site: {site}
        
        Create a comprehensive search strategy that includes:
        1. Multiple search query variations
        2. Filtering strategy
        3. Sorting approach
        4. Refinement tactics
        
        Return as JSON:
        {{
            "search_queries": [
                {{
                    "query": "primary search query",
                    "priority": 1,
                    "reasoning": "why this query is good"
                }}
            ],
            "filters": [
                {{
                    "type": "price_range|brand|rating|availability",
                    "value": "filter value",
                    "priority": 1,
                    "reasoning": "why this filter helps"
                }}
            ],
            "sorting": {{
                "primary": "relevance|price|rating|newest",
                "secondary": "relevance|price|rating|newest",
                "reasoning": "why this sorting is optimal"
            }},
            "refinement_strategy": {{
                "if_no_results": "strategy for no results",
                "if_too_many": "strategy for too many results",
                "if_wrong_type": "strategy for wrong product type"
            }}
        }}
        """
        
        return await self.intelligent_reasoning(prompt)
    
    async def compare_products(self, products: List[Dict[str, Any]], preferences: Dict[str, Any]) -> Dict[str, Any]:
        """Intelligently compare products"""
        
        prompt = f"""
        Compare these products intelligently based on user preferences:
        
        Products: {json.dumps(products, indent=2)}
        User Preferences: {json.dumps(preferences, indent=2)}
        
        Provide detailed comparison with:
        1. Feature-by-feature analysis
        2. Value for money assessment
        3. Pros and cons for each product
        4. Recommendation with detailed reasoning
        5. Risk assessment for each option
        
        Return as JSON:
        {{
            "comparison_matrix": {{
                "features": {{}},
                "prices": {{}},
                "ratings": {{}},
                "value_scores": {{}}
            }},
            "detailed_analysis": [
                {{
                    "product_index": 0,
                    "title": "product title",
                    "pros": ["pro1", "pro2"],
                    "cons": ["con1", "con2"],
                    "value_score": 0.85,
                    "risk_level": "low|medium|high",
                    "best_for": "description of ideal user"
                }}
            ],
            "recommendations": [
                {{
                    "product_index": 0,
                    "confidence": 0.9,
                    "reasoning": "detailed reasoning",
                    "alternatives": [1, 2]
                }}
            ],
            "summary": "Overall comparison summary and key insights"
        }}
        """
        
        return await self.intelligent_reasoning(prompt)
    
    async def evaluate_search_results(self, search_results: Dict[str, Any], original_command: str) -> Dict[str, Any]:
        """Evaluate search results quality and suggest improvements"""
        
        prompt = f"""
        Evaluate the quality of these search results and suggest improvements:
        
        Original Command: "{original_command}"
        Search Results: {json.dumps(search_results, indent=2)}
        
        Analyze:
        1. Relevance of results to original command
        2. Quality and completeness of product information
        3. Diversity of options
        4. Potential issues or gaps
        5. Suggestions for improvement
        
        Return as JSON:
        {{
            "quality_score": 0.85,
            "relevance_score": 0.9,
            "completeness_score": 0.8,
            "diversity_score": 0.7,
            "issues": [
                {{
                    "type": "missing_info|low_quality|irrelevant",
                    "description": "description of issue",
                    "severity": "low|medium|high"
                }}
            ],
            "improvements": [
                {{
                    "action": "refine_search|apply_filters|try_different_query",
                    "description": "what to do",
                    "expected_impact": "high|medium|low"
                }}
            ],
            "recommendation": "proceed|refine|try_alternative"
        }}
        """
        
        return await self.intelligent_reasoning(prompt)
    
    async def generate_decision_reasoning(self, selected_product: Dict[str, Any], alternatives: List[Dict[str, Any]], preferences: Dict[str, Any]) -> Dict[str, Any]:
        """Generate detailed reasoning for product selection"""
        
        prompt = f"""
        Generate detailed reasoning for why this product was selected:
        
        Selected Product: {json.dumps(selected_product, indent=2)}
        Alternatives Considered: {json.dumps(alternatives, indent=2)}
        User Preferences: {json.dumps(preferences, indent=2)}
        
        Provide:
        1. Why this product is the best choice
        2. How it matches user preferences
        3. Trade-offs made
        4. Potential concerns and mitigations
        5. Alternative scenarios
        
        Return as JSON:
        {{
            "selection_reasoning": "detailed explanation of why this product was chosen",
            "preference_alignment": {{
                "budget": "how it fits budget",
                "features": "how it matches feature requirements",
                "quality": "quality assessment",
                "reviews": "review analysis"
            }},
            "trade_offs": [
                {{
                    "aspect": "price|features|quality",
                    "what_was_traded": "what was compromised",
                    "what_was_gained": "what was gained",
                    "justification": "why this trade-off makes sense"
                }}
            ],
            "concerns": [
                {{
                    "concern": "potential issue",
                    "severity": "low|medium|high",
                    "mitigation": "how to address it"
                }}
            ],
            "alternatives": [
                {{
                    "product": "alternative product",
                    "why_not_chosen": "reason for not selecting",
                    "when_to_consider": "when this might be better"
                }}
            ]
        }}
        """
        
        return await self.intelligent_reasoning(prompt)
    
    async def suggest_next_actions(self, current_state: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Suggest next actions based on current state"""
        
        prompt = f"""
        Based on the current state and context, suggest the best next actions:
        
        Current State: "{current_state}"
        Context: {json.dumps(context, indent=2)}
        
        Suggest:
        1. Immediate next steps
        2. Alternative approaches if current path fails
        3. Verification steps
        4. Optimization opportunities
        
        Return as JSON:
        {{
            "immediate_actions": [
                {{
                    "action": "action to take",
                    "priority": 1,
                    "reasoning": "why this action is needed",
                    "expected_outcome": "what this should achieve"
                }}
            ],
            "alternative_approaches": [
                {{
                    "approach": "alternative strategy",
                    "when_to_use": "when to try this",
                    "success_probability": 0.8
                }}
            ],
            "verification_steps": [
                "step1", "step2", "step3"
            ],
            "optimization_opportunities": [
                {{
                    "area": "search|filtering|comparison",
                    "improvement": "what to improve",
                    "impact": "expected impact"
                }}
            ]
        }}
        """
        
        return await self.intelligent_reasoning(prompt)
