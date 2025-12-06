"""
Real Intelligent LLM Client for actual analysis and decision making
"""
import os
import json
import asyncio
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
import httpx

@dataclass
class SearchStrategy:
    """Intelligent search strategy"""
    primary_query: str
    alternative_queries: List[str]
    price_filters: Dict[str, Any]
    rating_filters: Dict[str, Any]
    brand_preferences: List[str]
    feature_requirements: List[str]
    sorting_strategy: str

@dataclass
class ProductAnalysis:
    """Real product analysis"""
    relevance_score: float
    price_score: float
    rating_score: float
    feature_match_score: float
    overall_score: float
    reasoning: str
    recommendations: List[str]

class RealIntelligentLLM:
    """Real intelligent LLM that actually analyzes and reasons"""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.groq.com/openai/v1"
        self.model = "llama-3.1-8b-instant"
    
    async def analyze_user_requirements(self, command: str) -> Dict[str, Any]:
        """Actually analyze user requirements using LLM"""
        
        prompt = f"""
        Analyze this user command and extract ALL requirements intelligently:
        Command: "{command}"
        
        You must extract:
        1. Product type and specific requirements
        2. Budget constraints (min/max prices)
        3. Rating requirements (minimum stars)
        4. Brand preferences
        5. Feature requirements
        6. Sorting preferences
        7. Additional actions (login, wishlist, etc.)
        
        Return as detailed JSON:
        {{
            "product_type": "specific product type",
            "search_queries": ["primary query", "alternative query 1", "alternative query 2"],
            "budget": {{
                "min_price": null,
                "max_price": null,
                "currency": "INR"
            }},
            "rating": {{
                "min_stars": null,
                "preferred_stars": null
            }},
            "brands": {{
                "preferred": [],
                "avoid": []
            }},
            "features": {{
                "required": [],
                "preferred": [],
                "avoid": []
            }},
            "sorting": {{
                "primary": "relevance",
                "secondary": "price_low_to_high"
            }},
            "actions": {{
                "login_required": false,
                "wishlist_required": false,
                "compare_products": true
            }},
            "reasoning": "Why these requirements were extracted"
        }}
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
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.3,
                        "max_tokens": 1000
                    },
                    timeout=30
                )
                
                if response.status_code == 200:
                    result = response.json()
                    content = result["choices"][0]["message"]["content"]
                    
                    # Parse JSON response
                    try:
                        analysis = json.loads(content)
                        return analysis
                    except json.JSONDecodeError:
                        # Fallback parsing
                        return self._fallback_analysis(command)
                else:
                    print(f"LLM API Error: {response.status_code}")
                    return self._fallback_analysis(command)
                    
        except Exception as e:
            print(f"LLM Analysis Error: {e}")
            return self._fallback_analysis(command)
    
    def _fallback_analysis(self, command: str) -> Dict[str, Any]:
        """Fallback analysis when LLM fails"""
        command_lower = command.lower()
        
        # Extract budget
        max_price = None
        if "under" in command_lower and "k" in command_lower:
            # Extract number before "k"
            import re
            match = re.search(r'under\s+(\d+)k', command_lower)
            if match:
                max_price = int(match.group(1)) * 1000
        
        # Extract rating
        min_rating = None
        if "rated" in command_lower and "4+" in command_lower:
            min_rating = 4.0
        
        # Extract product type
        product_type = "products"
        if "smartphone" in command_lower:
            product_type = "smartphone"
        elif "spiderman" in command_lower:
            product_type = "spiderman merchandise"
        
        return {
            "product_type": product_type,
            "search_queries": [product_type],
            "budget": {
                "min_price": None,
                "max_price": max_price,
                "currency": "INR"
            },
            "rating": {
                "min_stars": min_rating,
                "preferred_stars": None
            },
            "brands": {
                "preferred": [],
                "avoid": []
            },
            "features": {
                "required": [],
                "preferred": [],
                "avoid": []
            },
            "sorting": {
                "primary": "relevance",
                "secondary": "price_low_to_high"
            },
            "actions": {
                "login_required": "wishlist" in command_lower,
                "wishlist_required": "wishlist" in command_lower,
                "compare_products": True
            },
            "reasoning": "Fallback analysis based on keyword extraction"
        }
    
    async def generate_search_strategy(self, requirements: Dict[str, Any]) -> SearchStrategy:
        """Generate intelligent search strategy"""
        
        prompt = f"""
        Based on these requirements, create an intelligent search strategy:
        {json.dumps(requirements, indent=2)}
        
        Generate:
        1. Primary search query (most likely to find relevant products)
        2. Alternative search queries (if primary fails)
        3. Price filtering strategy
        4. Rating filtering strategy
        5. Brand filtering strategy
        6. Feature filtering strategy
        7. Sorting strategy
        
        Return as JSON:
        {{
            "primary_query": "optimized search query",
            "alternative_queries": ["alternative 1", "alternative 2"],
            "price_filters": {{
                "min_price": null,
                "max_price": null,
                "price_range_strategy": "exact" or "flexible"
            }},
            "rating_filters": {{
                "min_rating": null,
                "rating_strategy": "strict" or "preferred"
            }},
            "brand_preferences": [],
            "feature_requirements": [],
            "sorting_strategy": "best_match"
        }}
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
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.2,
                        "max_tokens": 800
                    },
                    timeout=30
                )
                
                if response.status_code == 200:
                    result = response.json()
                    content = result["choices"][0]["message"]["content"]
                    
                    try:
                        strategy_data = json.loads(content)
                        return SearchStrategy(**strategy_data)
                    except:
                        return self._fallback_strategy(requirements)
                else:
                    return self._fallback_strategy(requirements)
                    
        except Exception as e:
            print(f"Strategy Generation Error: {e}")
            return self._fallback_strategy(requirements)
    
    def _fallback_strategy(self, requirements: Dict[str, Any]) -> SearchStrategy:
        """Fallback strategy generation"""
        return SearchStrategy(
            primary_query=requirements.get("search_queries", ["products"])[0],
            alternative_queries=requirements.get("search_queries", ["products"])[1:],
            price_filters={
                "min_price": requirements.get("budget", {}).get("min_price"),
                "max_price": requirements.get("budget", {}).get("max_price"),
                "price_range_strategy": "exact"
            },
            rating_filters={
                "min_rating": requirements.get("rating", {}).get("min_stars"),
                "rating_strategy": "strict"
            },
            brand_preferences=requirements.get("brands", {}).get("preferred", []),
            feature_requirements=requirements.get("features", {}).get("required", []),
            sorting_strategy="best_match"
        )
    
    async def analyze_products(self, products: List[Dict[str, Any]], requirements: Dict[str, Any]) -> List[ProductAnalysis]:
        """Actually analyze products using LLM"""
        
        if not products:
            return []
        
        prompt = f"""
        Analyze these products against user requirements:
        
        Requirements: {json.dumps(requirements, indent=2)}
        
        Products:
        {json.dumps(products, indent=2)}
        
        For each product, calculate:
        1. Relevance score (0-1): How well it matches the product type
        2. Price score (0-1): How well it fits the budget
        3. Rating score (0-1): How well it meets rating requirements
        4. Feature score (0-1): How well it matches feature requirements
        5. Overall score (0-1): Weighted combination
        6. Reasoning: Why this score was given
        7. Recommendations: What to consider
        
        Return as JSON array:
        [
            {{
                "relevance_score": 0.8,
                "price_score": 0.9,
                "rating_score": 0.7,
                "feature_match_score": 0.6,
                "overall_score": 0.75,
                "reasoning": "Good match for smartphone under 20k",
                "recommendations": ["Good value", "Meets budget"]
            }}
        ]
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
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.1,
                        "max_tokens": 1500
                    },
                    timeout=30
                )
                
                if response.status_code == 200:
                    result = response.json()
                    content = result["choices"][0]["message"]["content"]
                    
                    try:
                        analyses_data = json.loads(content)
                        return [ProductAnalysis(**analysis) for analysis in analyses_data]
                    except:
                        return self._fallback_product_analysis(products, requirements)
                else:
                    return self._fallback_product_analysis(products, requirements)
                    
        except Exception as e:
            print(f"Product Analysis Error: {e}")
            return self._fallback_product_analysis(products, requirements)
    
    def _fallback_product_analysis(self, products: List[Dict[str, Any]], requirements: Dict[str, Any]) -> List[ProductAnalysis]:
        """Fallback product analysis"""
        analyses = []
        
        for product in products:
            # Simple scoring logic
            relevance_score = 0.8  # Assume good relevance
            price_score = 1.0  # Will be calculated properly
            rating_score = 0.8  # Will be calculated properly
            feature_score = 0.7  # Will be calculated properly
            overall_score = (relevance_score + price_score + rating_score + feature_score) / 4
            
            analyses.append(ProductAnalysis(
                relevance_score=relevance_score,
                price_score=price_score,
                rating_score=rating_score,
                feature_match_score=feature_score,
                overall_score=overall_score,
                reasoning="Fallback analysis",
                recommendations=["Manual review recommended"]
            ))
        
        return analyses
