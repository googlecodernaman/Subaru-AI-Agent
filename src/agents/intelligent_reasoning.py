"""
Intelligent Reasoning Engine for Dynamic Decision Making

This module provides LLM-driven reasoning at every step of the agent's workflow,
enabling truly intelligent, adaptive behavior without hardcoded rules.
"""

import os
import re
import json
import asyncio
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from ..utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ReasoningContext:
    """Context for LLM reasoning"""
    user_query: str
    current_page_url: str = ""
    page_content_summary: str = ""
    available_elements: List[Dict[str, Any]] = field(default_factory=list)
    products_found: List[Dict[str, Any]] = field(default_factory=list)
    actions_taken: List[str] = field(default_factory=list)
    errors_encountered: List[str] = field(default_factory=list)


class IntelligentReasoningEngine:
    """
    LLM-driven reasoning engine that makes dynamic decisions at each step.
    No hardcoded rules - all decisions are made by consulting the LLM.
    """
    
    # Site categories for intelligent site selection
    SITE_CATEGORIES = {
        "electronics": ["amazon.in", "flipkart.com", "croma.com", "vijaysales.com"],
        "fashion": ["thesouledstore.com", "bewakoof.com", "myntra.com", "ajio.com"],  # Prioritize specialty stores
        "anime_merchandise": ["thesouledstore.com", "bewakoof.com", "amazon.in"],
        "groceries": ["blinkit.com", "bigbasket.com", "zepto.com", "amazon.in"],
        "books": ["amazon.in", "flipkart.com"],
        "home_appliances": ["amazon.in", "flipkart.com", "croma.com"],
        "sports": ["decathlon.in", "amazon.in", "flipkart.com"],
        "general": ["amazon.in", "flipkart.com"]
    }
    
    def __init__(self, llm_client):
        self.llm = llm_client

    async def _run_llm_sub_task(self, prompt: str, sub_task_name: str) -> Optional[Dict[str, Any]]:
        """Helper to run a sub-task LLM call with error handling."""
        if not self.llm:
            logger.warning(f"LLM not available, skipping sub-task: {sub_task_name}")
            return None
        try:
            response = await self._call_llm_async(prompt)
            clean_response = response.strip()
            if clean_response.startswith("```"):
                clean_response = clean_response.split("```")[1]
                if clean_response.startswith("json"):
                    clean_response = clean_response[4:]
            clean_response = clean_response.strip()
            return json.loads(clean_response)
        except Exception as e:
            logger.error(f"LLM sub-task '{sub_task_name}' failed: {e}. Response: '{response[:100]}'")
            return None

    async def _extract_site_preference(self, query: str) -> Dict[str, Any]:
        """
        Sub-task 1: Determine the user's specific site preference.
        """
        prompt = f"""
        You are a site detection specialist. Your ONLY job is to identify if the user specified a website.

        User Query: "{query}"

        FEW-SHOT EXAMPLES:
        - Input: "find me a hoodie on amazon" -> Output: {{"site": "amazon.in"}}
        - Input: "gaming laptop from flipkart" -> Output: {{"site": "flipkart.com"}}
        - Input: "show me t-shirts on the souled store" -> Output: {{"site": "thesouledstore.com"}}
        - Input: "best headphones" -> Output: {{"site": null}}
        - Input: "naruto merch from bewakoof" -> Output: {{"site": "bewakoof.com"}}

        Did the user mention a specific site (amazon, flipkart, myntra, ajio, the souled store, bewakoof, croma, blinkit)?
        
        Return ONLY valid JSON with the site domain or null:
        {{"site": "domain.com | null"}}
        """
        result = await self._run_llm_sub_task(prompt, "extract_site")
        return {"best_sites": [result['site']]} if result and result.get('site') else {}

    async def _extract_search_intent(self, query: str) -> Dict[str, Any]:
        """
        Sub-task 2: Determine the core product, category, and optimal search query.
        """
        prompt = f"""
        You are a product search expert. Your job is to analyze a user query and determine the best way to search for the product.

        User Query: "{query}"

        FEW-SHOT EXAMPLES:
        - Input: "find me anime theme winter hoodie on amazon"
          Output: {{
            "product": {{
              "type": "hoodie",
              "category": "anime_merchandise",
              "search_keywords": ["anime winter hoodie", "anime theme hoodie"]
            }},
            "requirements": {{
              "must_have_keywords": ["anime", "winter", "hoodie"]
            }}
          }}
        - Input: "gaming laptop under 100000 with RTX 4060 and 16gb ram"
          Output: {{
            "product": {{
              "type": "gaming laptop",
              "category": "electronics",
              "search_keywords": ["gaming laptop RTX 4060 16gb"]
            }},
            "requirements": {{
              "must_have_keywords": ["gaming laptop", "RTX 4060", "16gb"]
            }}
          }}
        - Input: "naruto t-shirt"
          Output: {{
            "product": {{
              "type": "t-shirt",
              "category": "anime_merchandise",
              "search_keywords": ["naruto t-shirt", "naruto anime t-shirt"]
            }},
            "requirements": {{
              "must_have_keywords": ["naruto", "t-shirt"]
            }}
          }}

        Analyze the query and provide the product type, category, and search keywords.
        - `category` must be one of: {list(self.SITE_CATEGORIES.keys())}
        - `search_keywords` should be 2-3 optimal queries.
        - `must_have_keywords` are non-negotiable terms for filtering/validation.

        Return ONLY valid JSON:
        {{
            "product": {{
                "type": "specific product type",
                "category": "chosen category",
                "search_keywords": ["optimal query 1", "optimal query 2"]
            }},
            "requirements": {{
                "must_have_keywords": ["keyword1", "keyword2"]
            }}
        }}
        """
        return await self._run_llm_sub_task(prompt, "extract_search_intent") or {}
    
    async def _extract_filters_and_constraints(self, query: str) -> Dict[str, Any]:
        """
        Sub-task 3: Extract budget, specifications, and other constraints.
        """
        prompt = f"""
        You are a product constraint specialist. Your job is to extract all specific requirements and budget from a user query.

        User Query: "{query}"

        FEW-SHOT EXAMPLES:
        - Input: "gaming laptop under 100000 with RTX 4060 and i7"
          Output: {{
            "product": {{ "exact_specs": ["RTX 4060", "i7"] }},
            "budget": {{ "max": 100000 }},
            "priorities": {{ "ranking": ["features", "price"] }}
          }}
        - Input: "show me the highest rated headphones"
          Output: {{
            "priorities": {{ "sort_by": "rating" }}
          }}
        - Input: "t-shirt around 500"
          Output: {{
            "budget": {{ "max": 500, "optimal_range": [400, 500] }}
          }}
        - Input: "find me a phone, but not samsung"
          Output: {{
            "requirements": {{ "avoid": ["samsung"] }}
          }}

        Analyze and extract:
        - `exact_specs`: Specific model numbers, CPU, GPU, RAM, etc.
        - `budget`: max, min, or optimal range.
        - `priorities`: sort preference (rating, price_low_high, newest).
        - `avoid`: Brands or features to exclude.

        Return ONLY valid JSON:
        {{
            "product": {{ "exact_specs": ["spec1", "spec2"] }},
            "requirements": {{ "avoid": ["brand_to_avoid"] }},
            "budget": {{ "max": 100000 }},
            "priorities": {{ "sort_by": "rating" }}
        }}
        """
        return await self._run_llm_sub_task(prompt, "extract_filters") or {}

    async def _extract_action_intent(self, query: str) -> Dict[str, Any]:
        """
        Sub-task 4: Determine the final action (buy, wishlist, browse).
        """
        prompt = f"""
        You are an action detection specialist. Your ONLY job is to identify the user's final goal.

        User Query: "{query}"

        FEW-SHOT EXAMPLES:
        - Input: "find me a hoodie and add it to wishlist" -> Output: {{"primary_action": "wishlist", "add_to_wishlist": true}}
        - Input: "buy a new phone" -> Output: {{"primary_action": "buy", "add_to_cart": true}}
        - Input: "show me some laptops" -> Output: {{"primary_action": "search", "add_to_cart": false, "add_to_wishlist": false}}
        - Input: "save this for later" -> Output: {{"primary_action": "wishlist", "add_to_wishlist": true}}

        Did the user want to 'buy'/'add to cart', 'wishlist'/'save for later', or just 'search'/'browse'?

        Return ONLY valid JSON:
        {{"primary_action": "buy|wishlist|search", "add_to_cart": boolean, "add_to_wishlist": boolean}}
        """
        result = await self._run_llm_sub_task(prompt, "extract_action")
        return {"action_intent": result} if result else {}

    def _merge_dicts(self, base_dict: Dict, new_dict: Dict) -> None:
        """Recursively merges new_dict into base_dict."""
        for key, value in new_dict.items():
            if isinstance(value, dict) and key in base_dict and isinstance(base_dict[key], dict):
                self._merge_dicts(base_dict[key], value)
            elif isinstance(value, list) and key in base_dict and isinstance(base_dict[key], list):
                # Combine and deduplicate lists
                base_dict[key] = list(dict.fromkeys(base_dict[key] + value))
            else:
                base_dict[key] = value

    def _final_validation(self, intent: Dict[str, Any], query: str) -> None:
        """Perform final validation and sanitation on the merged intent."""
        # Ensure must_have_keywords are sane
        if 'product' in intent and 'type' in intent['product']:
            product_type_words = intent['product']['type'].lower().split()
            for word in product_type_words:
                if word not in intent['requirements']['must_have_keywords']:
                    intent['requirements']['must_have_keywords'].append(word)

        # If a site was specified by the LLM, trust it. Otherwise, use category fallback.
        if not intent.get('best_sites') or not intent['best_sites'][0]:
            category = intent.get("product", {}).get("category", "general")
            intent["best_sites"] = self.SITE_CATEGORIES.get(category, ["amazon.in", "flipkart.com"])[:2]
    
    async def analyze_user_intent(self, query: str) -> Dict[str, Any]:
        """
        Deeply analyze user intent to understand exactly what they want.
        Returns structured understanding of the request.
        """
        if not self.llm:
            return self._fallback_intent_analysis(query)
        
        prompt = f"""
        You are an expert shopping assistant. Analyze this user request deeply.
        
        User Query: "{query}"
        
        Perform DEEP SEMANTIC ANALYSIS:
        
        1. PRODUCT IDENTIFICATION:
           - What EXACT product type does the user want?
           - Are there specific model/brand requirements?
           - What category does this fall into?
        
        2. REQUIREMENT EXTRACTION (CRITICAL):
           - What are the MUST-HAVE features? (These are NON-NEGOTIABLE constraints)
           - Extract EXACT specifications mentioned (e.g., "RTX 4060" means ONLY RTX 4060, not 3050 or 4050)
           - What are the NICE-TO-HAVE features?
           - What should be AVOIDED?
        
        3. BUDGET ANALYSIS:
           - Is there a specific budget mentioned?
           - What's the optimal price range (target 80-100% of budget for best value)?
           - Products at 60% of budget are likely INFERIOR, prefer higher budget utilization
        
        4. ACTION INTENT:
           - Just browse/compare?
           - Add to cart for purchase?
           - Add to wishlist for later?
        
        5. PRIORITY RANKING:
           - Rank: price vs quality vs features vs reviews
        
        6. SITE SELECTION (CRITICAL):
           - Did the user explicitly mention a site? (e.g., "on amazon", "from flipkart")
           - If YES, you MUST output ONLY that site in "best_sites".
           - If NO, recommend the best sites for the category.

        CRITICAL: For must_have features, extract EXACT model numbers/specs. 
        "RTX 4060" means ONLY RTX 4060 - NOT RTX 3050, NOT RTX 4050, NOT RTX 4070.
        
        FEW-SHOT EXAMPLES:
        
        Input: "find me anime theme winter hoodie on amazon and add it to wishlist"
        Output:
        {{
            "product": {{
                "type": "winter hoodie",
                "category": "fashion",
                "search_keywords": ["anime winter hoodie", "anime hoodie"],
                "exact_specs": ["anime theme", "winter"]
            }},
            "requirements": {{
                "must_have": ["anime", "hoodie", "winter"],
                "must_have_keywords": ["anime", "hoodie"]
            }},
            "action_intent": {{
                "primary_action": "wishlist",
                "add_to_wishlist": true
            }},
            "best_sites": ["amazon.in"]
        }}

        Input: "gaming laptop under 100000 with RTX 4060"
        Output:
        {{
            "product": {{
                "type": "gaming laptop",
                "category": "electronics",
                "search_keywords": ["gaming laptop RTX 4060"],
                "exact_specs": ["RTX 4060"]
            }},
            "requirements": {{
                "must_have": ["RTX 4060", "gaming laptop"],
                "must_have_keywords": ["RTX 4060"]
            }},
            "budget": {{
                "max": 100000,
                "optimal_range": [80000, 100000]
            }},
            "best_sites": ["amazon.in", "flipkart.com"]
        }}

        Return ONLY valid JSON:
        {{
            "product": {{
                "type": "specific product type",
                "category": "electronics|fashion|groceries|books|home|sports|anime_merchandise|general",
                "search_keywords": ["2-3 optimal search terms INCLUDING exact model if specified"],
                "brand_preferences": ["brands if any"],
                "model_requirements": "specific model if any",
                "exact_specs": ["RTX 4060", "i7-13th gen", etc - EXACT specs that MUST match"]
            }},
            "requirements": {{
                "must_have": ["EXACT features/specs that are NON-NEGOTIABLE"],
                "must_have_keywords": ["keywords that MUST appear in product title"],
                "nice_to_have": ["optional features"],
                "avoid": ["things to exclude"],
                "reject_if_missing": ["if these keywords missing, REJECT the product"]
            }},
            "budget": {{
                "max": null or number,
                "min": null or number,
                "optimal_range": [min, max],
                "strategy": "value_seeking|budget_conscious|premium|flexible",
                "min_acceptable": "80% of max budget - products below this are likely inferior"
            }},
            "action_intent": {{
                "primary_action": "search|compare|buy|wishlist",
                "add_to_cart": true/false,
                "add_to_wishlist": true/false
            }},
            "priorities": {{
                "ranking": ["features", "quality", "price", "reviews"],
                "weights": {{"features": 0.4, "quality": 0.3, "price": 0.2, "reviews": 0.1}}
            }},
            "best_sites": ["recommended sites for this product type"]
        }}
        """
        
        try:
            response = await self._call_llm_async(prompt)
            # Clean response - remove markdown code blocks if present
            clean_response = response.strip()
            if clean_response.startswith("```"):
                clean_response = clean_response.split("```")[1]
                if clean_response.startswith("json"):
                    clean_response = clean_response[4:]
            clean_response = clean_response.strip()
            
            llm_result = json.loads(clean_response)
            
            # Merge with fallback for validation
            fallback_intent = self._fallback_intent_analysis(query)
            return self._merge_and_validate_intent(llm_result, fallback_intent, query)
        except Exception as e:
            logger.warning(f"LLM intent analysis failed: {e}")
            return self._fallback_intent_analysis(query)
    
    def _merge_and_validate_intent(
        self, 
        llm_result: Dict[str, Any], 
        fallback: Dict[str, Any],
        original_query: str
    ) -> Dict[str, Any]:
        """
        Merge LLM result with fallback regex extraction for maximum accuracy.
        """
        query_lower = original_query.lower()
        merged = fallback.copy()
        
        # Get LLM values with safe defaults
        llm_specs = llm_result.get("exact_specs", llm_result.get("product", {}).get("exact_specs", []))
        llm_must_have = llm_result.get("must_have_keywords", llm_result.get("requirements", {}).get("must_have_keywords", []))
        llm_search = llm_result.get("search_query", "")
        llm_sort = llm_result.get("sort_preference", llm_result.get("priorities", {}).get("sort_by"))
        llm_budget = llm_result.get("budget_max", llm_result.get("budget", {}).get("max"))
        
        # Merge specs (combine both sources)
        fallback_specs = [s.lower() for s in fallback["product"].get("exact_specs", [])]
        llm_specs_lower = [s.lower() for s in (llm_specs or [])]
        all_specs = list(set(fallback_specs + llm_specs_lower))
        merged["product"]["exact_specs"] = all_specs
        
        # Merge must_have_keywords
        fallback_must_have = [k.lower() for k in fallback["requirements"].get("must_have_keywords", [])]
        llm_must_have_lower = [k.lower() for k in (llm_must_have or [])]
        all_must_have = list(set(fallback_must_have + llm_must_have_lower))
        merged["requirements"]["must_have_keywords"] = all_must_have
        merged["requirements"]["reject_if_missing"] = all_must_have
        
        # Use LLM search if valid
        if llm_search and any(w in llm_search.lower() for w in ["laptop", "phone", "headphone", "tv", "watch"]):
            search_words = list(dict.fromkeys(llm_search.split()))  # Deduplicate while preserving order
            merged["product"]["search_keywords"] = search_words[:6]
        
        # Use LLM sort preference
        if llm_sort and llm_sort not in ["null", None, ""]:
            merged["priorities"]["sort_by"] = llm_sort
        
        # Use LLM budget if fallback missed it
        if llm_budget and not fallback["budget"].get("max"):
            try:
                merged["budget"]["max"] = float(llm_budget)
                merged["budget"]["min"] = float(llm_budget) * 0.7
                merged["budget"]["optimal_range"] = [float(llm_budget) * 0.8, float(llm_budget)]
            except (ValueError, TypeError):
                pass
        
        # CRITICAL VALIDATIONS
        # 1. "highest rated" → sort_by = "rating"
        if any(w in query_lower for w in ["highest rated", "best rated", "top rated"]):
            merged["priorities"]["sort_by"] = "rating"
        
        # 2. Ensure i7/i5/i3/i9 is captured
        cpu_match = re.search(r'\b(i[3579])\b', query_lower)
        if cpu_match:
            cpu = cpu_match.group(1)
            if cpu not in merged["product"]["exact_specs"]:
                merged["product"]["exact_specs"].append(cpu)
            if cpu not in merged["requirements"]["must_have_keywords"]:
                merged["requirements"]["must_have_keywords"].append(cpu)
                merged["requirements"]["reject_if_missing"].append(cpu)
        
        # 3. Ensure RAM is captured
        ram_match = re.search(r'(\d+)\s*gb', query_lower)
        if ram_match:
            ram = f"{ram_match.group(1)}gb"
            if ram not in [s.lower() for s in merged["product"]["exact_specs"]]:
                merged["product"]["exact_specs"].append(ram)
        
        logger.info(f"Intent: search={merged['product']['search_keywords']}, "
                   f"must_have={merged['requirements']['must_have_keywords']}, "
                   f"sort={merged['priorities'].get('sort_by')}")
        
        return merged
    
    async def select_optimal_sites(self, intent: Dict[str, Any], original_query: str = "") -> List[str]:
        """
        Dynamically select the best sites for this specific product/query.
        CRITICAL: If user explicitly mentioned a site, use ONLY that site.
        """
        # 0. FIRST: Check if explicit site was requested (set by fallback or LLM)
        if intent.get("explicit_site_requested"):
            sites = intent.get("best_sites", [])
            if sites:
                logger.info(f"Using explicitly requested site(s): {sites}")
                return sites
        
        # 1. Check if LLM already identified best sites based on explicit user request
        llm_sites = intent.get("best_sites", [])
        if llm_sites and isinstance(llm_sites, list) and len(llm_sites) > 0:
            # Filter to ensure they are valid supported sites
            valid_sites = []
            for site in llm_sites:
                site_lower = site.lower()
                # Map common names to domains
                if "amazon" in site_lower: valid_sites.append("amazon.in")
                elif "flipkart" in site_lower: valid_sites.append("flipkart.com")
                elif "myntra" in site_lower: valid_sites.append("myntra.com")
                elif "ajio" in site_lower: valid_sites.append("ajio.com")
                elif "souled" in site_lower: valid_sites.append("thesouledstore.com")
                elif "bewakoof" in site_lower: valid_sites.append("bewakoof.com")
                elif "blinkit" in site_lower: valid_sites.append("blinkit.com")
                elif "croma" in site_lower: valid_sites.append("croma.com")
            
            if valid_sites:
                # Remove duplicates while preserving order
                return list(dict.fromkeys(valid_sites))
        
        # 2. FALLBACK: Extract site from original query using regex (SAFETY NET)
        if original_query:
            query_lower = original_query.lower()
            site_patterns = [
                (r'\bon\s+amazon\b|\bfrom\s+amazon\b|\bat\s+amazon\b', 'amazon.in'),
                (r'\bon\s+flipkart\b|\bfrom\s+flipkart\b|\bat\s+flipkart\b', 'flipkart.com'),
                (r'\bon\s+myntra\b|\bfrom\s+myntra\b|\bat\s+myntra\b', 'myntra.com'),
                (r'\bsouled\s*store\b', 'thesouledstore.com'),
                (r'\bbewakoof\b', 'bewakoof.com'),
            ]
            for pattern, site in site_patterns:
                if re.search(pattern, query_lower):
                    logger.info(f"Extracted site from query via regex: {site}")
                    return [site]

        category = intent.get("product", {}).get("category", "general")
        product_type = intent.get("product", {}).get("type", "")
        
        if not self.llm:
            # Use category mapping
            return self.SITE_CATEGORIES.get(category, self.SITE_CATEGORIES["general"])[:2]
        
        prompt = f"""
        Select the BEST e-commerce sites in India for this product:
        
        Product Type: {product_type}
        Category: {category}
        User Requirements: {json.dumps(intent.get('requirements', {}))}
        
        Available Sites:
        - amazon.in (electronics, everything)
        - flipkart.com (electronics, fashion)
        - myntra.com (fashion only)
        - ajio.com (fashion only)
        - thesouledstore.com (anime/fandom merchandise, t-shirts)
        - bewakoof.com (casual wear, printed t-shirts)
        - croma.com (electronics, appliances)
        - blinkit.com (groceries, quick delivery)
        
        Consider:
        1. Which sites have the BEST selection for this product?
        2. Which sites offer COMPETITIVE pricing?
        3. Which sites have GOOD reviews/ratings?
        
        Return ONLY a JSON array of 1-3 best sites:
        ["site1.com", "site2.com"]
        """
        
        try:
            response = await self._call_llm_async(prompt)
            sites = json.loads(response)
            if isinstance(sites, list) and len(sites) > 0:
                return sites[:3]
        except:
            pass
        
        return self.SITE_CATEGORIES.get(category, ["amazon.in", "flipkart.com"])[:2]
    
    async def generate_optimal_search_query(self, intent: Dict[str, Any], site: str) -> str:
        """
        Generate the OPTIMAL search query for a specific site.
        MUST include exact spec requirements (like RTX 4060) in the search.
        """
        product_info = intent.get("product", {})
        requirements = intent.get("requirements", {})
        
        # Get exact specs that must be in search
        exact_specs = product_info.get("exact_specs", [])
        must_have_keywords = requirements.get("must_have_keywords", [])
        
        if not self.llm:
            # CRITICAL: Build search query with PRODUCT TYPE first, then specs
            product_type = product_info.get("type", "")
            keywords = product_info.get("search_keywords", [])
            
            # Start with product type (e.g., "gaming laptop")
            query_parts = [product_type] if product_type else []
            
            # Add exact specs (avoid duplicates)
            for spec in exact_specs:
                spec_lower = spec.lower()
                if spec_lower not in product_type.lower() and spec_lower not in " ".join(query_parts).lower():
                    query_parts.append(spec)
            
            # Build final query (max 5 words)
            base_query = " ".join(query_parts)
            words = base_query.split()[:5]
            return " ".join(words)
        
        prompt = f"""
        Generate the OPTIMAL search query for {site}.
        
        User Intent: {json.dumps(product_info)}
        Requirements: {json.dumps(requirements)}
        Exact Specs Required: {exact_specs}
        
        CRITICAL RULES:
        1. Use 3-5 words
        2. MUST include exact model/spec if specified (e.g., "RTX 4060" - use EXACTLY this)
        3. Focus on PRODUCT TYPE + EXACT SPEC
        4. Don't include price (use filters instead)
        5. For clothing, include theme + type (e.g., "anime hoodie", "naruto t-shirt")
        
        Examples:
        - "gaming laptop under 100000 with RTX 4060" → "gaming laptop RTX 4060"
        - "i7 laptop with 16GB RAM" → "i7 laptop 16GB"
        - "bluetooth headphones with ANC" → "bluetooth headphones ANC"
        - "find me anime theme winter hoodie on amazon" → "anime winter hoodie"
        - "naruto merchandise t-shirt" → "naruto t-shirt"
        - "oversized printed hoodie" → "oversized printed hoodie"
        
        IMPORTANT: 
        - If user specified "RTX 4060", the search MUST contain "RTX 4060" not just "RTX".
        - For anime/fandom merchandise, include the theme (anime, naruto, etc.) in the search.
        
        Return ONLY the search query string (no JSON, no quotes):
        """
        
        try:
            response = await self._call_llm_async(prompt)
            query = response.strip().strip('"').strip("'")
            words = query.split()
            return " ".join(words[:5])
        except:
            # Fallback: Build proper search from product type + specs (avoid duplicates)
            product_type = product_info.get("type", "")
            query_parts = [product_type] if product_type else []
            
            for spec in exact_specs:
                spec_lower = spec.lower()
                if spec_lower not in " ".join(query_parts).lower():
                    query_parts.append(spec)
            
            return " ".join(query_parts)[:50]  # Limit length
    
    async def analyze_page_for_actions(self, page_html: str, intent: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze current page and determine what actions to take.
        Identifies filters, sort options, and interactive elements.
        """
        # Truncate HTML for LLM
        truncated_html = page_html[:8000] if len(page_html) > 8000 else page_html
        
        if not self.llm:
            return {"actions": [], "filters_available": [], "sort_available": False}
        
        budget = intent.get("budget", {})
        requirements = intent.get("requirements", {})
        
        prompt = f"""
        Analyze this e-commerce page HTML and identify ACTIONABLE elements.
        
        Page HTML (truncated): {truncated_html}
        
        User Budget: {json.dumps(budget)}
        User Requirements: {json.dumps(requirements)}
        
        Find and return:
        1. FILTER OPTIONS available (price, brand, rating, features)
        2. SORT OPTIONS available (price low-high, popularity, rating)
        3. Specific CSS SELECTORS or identifiers for these elements
        
        Return JSON:
        {{
            "filters": [
                {{
                    "type": "price|brand|rating|feature",
                    "name": "filter name",
                    "selector": "CSS selector or text to click",
                    "recommended_value": "value to set based on user requirements"
                }}
            ],
            "sort": {{
                "available": true/false,
                "selector": "CSS selector for sort dropdown",
                "recommended_option": "best sort option for user needs",
                "option_selector": "selector for the recommended option"
            }},
            "recommended_actions": [
                "List of actions to take in order"
            ]
        }}
        """
        
        try:
            response = await self._call_llm_async(prompt)
            return json.loads(response)
        except Exception as e:
            logger.warning(f"Page analysis failed: {e}")
            return {"filters": [], "sort": {"available": False}, "recommended_actions": []}
    
    async def evaluate_product(
        self, 
        product, 
        intent: Dict[str, Any],
        all_products: List[Any] = None
    ) -> Dict[str, Any]:
        """
        Evaluate a single product against user requirements.
        Returns detailed scoring and reasoning.
        """
        # Convert to dict if needed
        p = self._product_to_dict(product) if not isinstance(product, dict) else product
        
        if not self.llm:
            return self._fallback_product_evaluation(p, intent)
        
        budget = intent.get("budget", {})
        requirements = intent.get("requirements", {})
        priorities = intent.get("priorities", {})
        
        prompt = f"""
        Evaluate this product against user requirements.
        
        Product:
        - Title: {p.get('title', 'Unknown')}
        - Price: {p.get('price', 'Unknown')}
        - Rating: {p.get('rating', 'N/A')}
        - Reviews: {p.get('reviews_count', 'N/A')}
        - Specs: {json.dumps(p.get('specs', {}))}
        
        User Requirements:
        - Budget: {json.dumps(budget)}
        - Must Have: {requirements.get('must_have', [])}
        - Nice to Have: {requirements.get('nice_to_have', [])}
        - Avoid: {requirements.get('avoid', [])}
        - Priorities: {json.dumps(priorities)}
        
        Evaluate:
        1. Does price fit budget? (consider 80-100% utilization as optimal)
        2. Does it have must-have features?
        3. How well does it match nice-to-have features?
        4. Does it avoid unwanted features?
        5. How good are the reviews?
        
        Return JSON:
        {{
            "overall_score": 0.0 to 1.0,
            "budget_fit": {{
                "score": 0.0 to 1.0,
                "utilization_percent": percentage of budget used,
                "verdict": "under_budget|optimal|over_budget"
            }},
            "feature_match": {{
                "must_have_met": ["features met"],
                "must_have_missing": ["features missing"],
                "score": 0.0 to 1.0
            }},
            "quality_indicators": {{
                "rating_score": 0.0 to 1.0,
                "review_score": 0.0 to 1.0,
                "brand_score": 0.0 to 1.0
            }},
            "recommendation": "highly_recommended|recommended|acceptable|not_recommended",
            "reasoning": "Brief explanation"
        }}
        """
        
        try:
            response = await self._call_llm_async(prompt)
            return json.loads(response)
        except Exception as e:
            logger.warning(f"Product evaluation failed: {e}")
            return self._fallback_product_evaluation(product, intent)
    
    def _product_to_dict(self, product) -> Dict[str, Any]:
        """Convert a product (dataclass or dict) to a dictionary"""
        if isinstance(product, dict):
            return product
        # Handle dataclass objects (like ExtractedProduct)
        return {
            'title': getattr(product, 'title', 'Unknown'),
            'price': getattr(product, 'price_raw', None) or getattr(product, 'price', 'Unknown'),
            'price_value': getattr(product, 'price_value', None),
            'rating': getattr(product, 'rating', None),
            'reviews_count': getattr(product, 'reviews_count', None),
            'url': getattr(product, 'url', None),
            'specs': getattr(product, 'specs', {}) or {},
            'score': getattr(product, 'score', None)
        }
    
    async def compare_products(
        self, 
        products: List[Any], 
        intent: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Compare multiple products and recommend the best one.
        Considers specs, reviews, price, and user requirements.
        """
        if not products:
            return {"recommendation": None, "reasoning": "No products to compare"}
        
        # Convert products to dicts if they're dataclass objects
        products_as_dicts = [self._product_to_dict(p) for p in products]
        
        if not self.llm:
            return self._fallback_comparison(products_as_dicts, intent)
        
        # Take top 5 for comparison
        top_products = products_as_dicts[:5]
        
        prompt = f"""
        Compare these products and recommend the BEST one for the user.
        
        Products:
        {json.dumps([{
            'title': p.get('title', '')[:100],
            'price': p.get('price', 'Unknown'),
            'rating': p.get('rating'),
            'reviews': p.get('reviews_count'),
            'specs': p.get('specs', {})
        } for p in top_products], indent=2)}
        
        User Requirements:
        - Budget: {json.dumps(intent.get('budget', {}))}
        - Must Have (NON-NEGOTIABLE): {intent.get('requirements', {}).get('must_have', [])}
        - Must Have Keywords: {intent.get('requirements', {}).get('must_have_keywords', [])}
        - Exact Specs Required: {intent.get('product', {}).get('exact_specs', [])}
        - Priorities: {json.dumps(intent.get('priorities', {}))}
        
        CRITICAL RULES:
        1. REJECT products that don't have the EXACT required specs (e.g., if "RTX 4060" required, RTX 3050 is NOT acceptable)
        2. REJECT products below 70% of budget (they're likely inferior)
        3. PREFER products at 80-100% of budget (best value)
        4. Only recommend products that meet ALL must-have requirements
        
        Compare on:
        1. REQUIREMENT MATCHING (must have exact specs) - MOST IMPORTANT
        2. VALUE FOR MONEY (price vs features)
        3. BUDGET OPTIMIZATION (80-100% of budget is ideal)
        4. RELIABILITY (ratings and reviews)
        
        Return JSON:
        {{
            "winner": {{
                "index": 0-4,
                "title": "product title",
                "score": 0.0 to 1.0,
                "meets_all_requirements": true/false
            }},
            "comparison_matrix": [
                {{
                    "title": "product",
                    "meets_requirements": true/false,
                    "missing_requirements": ["list of missing must-haves"],
                    "scores": {{"requirements": 0.9, "price": 0.8, "quality": 0.7}},
                    "overall": 0.8,
                    "pros": ["advantages"],
                    "cons": ["disadvantages"]
                }}
            ],
            "recommendation": "Clear recommendation with reasoning about requirement matching",
            "alternatives": ["Alternative options if winner doesn't suit"]
        }}
        """
        
        try:
            response = await self._call_llm_async(prompt)
            return json.loads(response)
        except Exception as e:
            logger.warning(f"Comparison failed: {e}")
            return self._fallback_comparison(products, intent)
    
    async def analyze_reviews(self, reviews_text: str, product_title: str) -> Dict[str, Any]:
        """
        Analyze customer reviews to extract sentiment and key insights.
        """
        if not self.llm or not reviews_text:
            return {"sentiment": "neutral", "score": 0.5, "insights": []}
        
        prompt = f"""
        Analyze these customer reviews for "{product_title}":
        
        Reviews: {reviews_text[:3000]}
        
        Extract:
        1. Overall SENTIMENT (positive/negative/mixed)
        2. Common PRAISES (what people love)
        3. Common COMPLAINTS (what people dislike)
        4. DEAL BREAKERS (serious issues mentioned)
        5. VALUE indicators (is it worth the price?)
        
        Return JSON:
        {{
            "sentiment": "positive|negative|mixed",
            "score": 0.0 to 1.0,
            "summary": "One line summary",
            "praises": ["things people love"],
            "complaints": ["common issues"],
            "deal_breakers": ["serious problems if any"],
            "value_for_money": "excellent|good|fair|poor",
            "recommendation": "buy|consider|avoid"
        }}
        """
        
        try:
            response = await self._call_llm_async(prompt)
            return json.loads(response)
        except:
            return {"sentiment": "neutral", "score": 0.5, "insights": []}
    
    async def decide_next_action(
        self, 
        context: ReasoningContext,
        intent: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Decide the next action to take based on current context.
        This is the core reasoning loop.
        """
        if not self.llm:
            return {"action": "extract_products", "reasoning": "Fallback action"}
        
        prompt = f"""
        You are controlling a browser to help a user shop. Decide the NEXT action.
        
        User Goal: {context.user_query}
        Current URL: {context.current_page_url}
        Actions Taken: {context.actions_taken}
        Products Found: {len(context.products_found)}
        Errors: {context.errors_encountered}
        
        User Intent:
        {json.dumps(intent, indent=2)}
        
        Available Actions:
        1. search - Enter a search query
        2. apply_filter - Apply a filter (price, brand, rating)
        3. apply_sort - Sort results (price, popularity, rating)
        4. extract_products - Scrape product listings
        5. click_product - Click on a specific product for details
        6. add_to_cart - Add selected product to cart
        7. add_to_wishlist - Add to wishlist
        8. analyze_reviews - Read and analyze reviews
        9. compare - Compare products
        10. complete - Task is done
        
        Decide the BEST next action. Consider:
        - Have we applied relevant filters?
        - Have we sorted for best results?
        - Do we have enough products to compare?
        - Does the user want to add to cart?
        
        Return JSON:
        {{
            "action": "action_name",
            "parameters": {{}},
            "reasoning": "Why this action"
        }}
        """
        
        try:
            response = await self._call_llm_async(prompt)
            return json.loads(response)
        except:
            return {"action": "extract_products", "reasoning": "Default extraction"}
    
    async def _call_llm_async(self, prompt: str) -> str:
        """Call LLM asynchronously"""
        if hasattr(self.llm, 'generate_async'):
            return await self.llm.generate_async(prompt)
        elif hasattr(self.llm, 'generate_response'):
            return self.llm.generate_response(prompt)
        else:
            raise ValueError("LLM client has no generate method")
    
    def _fallback_intent_analysis(self, query: str) -> Dict[str, Any]:
        """
        Comprehensive fallback intent analysis - extracts ALL specs robustly.
        This handles cases when LLM is unavailable or fails.
        """
        query_lower = query.lower()
        
        # ================================================================
        # STEP 0: DETECT EXPLICIT SITE MENTION (CRITICAL!)
        # ================================================================
        explicit_sites = []
        site_patterns = [
            (r'\bon\s+amazon\b|\bfrom\s+amazon\b|\bat\s+amazon\b|\bamazon\b', 'amazon.in'),
            (r'\bon\s+flipkart\b|\bfrom\s+flipkart\b|\bat\s+flipkart\b|\bflipkart\b', 'flipkart.com'),
            (r'\bon\s+myntra\b|\bfrom\s+myntra\b|\bat\s+myntra\b|\bmyntra\b', 'myntra.com'),
            (r'\bon\s+ajio\b|\bfrom\s+ajio\b|\bat\s+ajio\b|\bajio\b', 'ajio.com'),
            (r'\bsouled\s*store\b|\bthesouledstore\b', 'thesouledstore.com'),
            (r'\bbewakoof\b', 'bewakoof.com'),
            (r'\bcroma\b', 'croma.com'),
            (r'\bblinkit\b|\bswiggy\s*instamart\b|\bzepto\b', 'blinkit.com'),
            # TYPO TOLERANT PATTERNS
            (r'\bamaz[oe]ne?\b', 'amazon.in'),           # amazone, amazon, amazn
            (r'\bfli?p?kart\b|\bfilpkart\b', 'flipkart.com'),  # flipkart typos
        ]
        for pattern, site in site_patterns:
            if re.search(pattern, query_lower):
                explicit_sites.append(site)
        
        # ================================================================
        # STEP 0.5: TYPO CORRECTION (before product detection)
        # ================================================================
        # Common typo corrections - EXTENSIVE LIST
        typo_corrections = {
            # Product typos - LAPTOP
            'lapotp': 'laptop',
            'laptp': 'laptop',
            'laptoop': 'laptop',
            'labtop': 'laptop',
            'laptpo': 'laptop',
            # GAMING typos
            'gameing': 'gaming',
            'gaiming': 'gaming',
            'gamng': 'gaming',
            'gamin': 'gaming',
            # HEADPHONES typos (CRITICAL - many variants)
            'headpones': 'headphones',
            'headpone': 'headphones',
            'headhones': 'headphones',
            'headhone': 'headphones',
            'hedphones': 'headphones',
            'hedphone': 'headphones',
            'headfones': 'headphones',
            'headfone': 'headphones',
            'headphons': 'headphones',
            'heaphones': 'headphones',
            'headphnoes': 'headphones',
            'headphne': 'headphones',
            'headphnes': 'headphones',
            'headpohnes': 'headphones',
            'headphonse': 'headphones',
            'headphoens': 'headphones',
            # EARBUDS typos
            'earbuds': 'earbuds',
            'earpods': 'earbuds',
            'earbusd': 'earbuds',
            'earbud': 'earbuds',
            # PHONE typos  
            'phoen': 'phone',
            'pohne': 'phone',
            'phnoe': 'phone',
            # CLOTHING typos
            'tshrit': 'tshirt',
            'tshrt': 'tshirt',
            'hoodi': 'hoodie',
            'hoddie': 'hoodie',
            'hoodei': 'hoodie',
            # ANIME typos
            'narutoo': 'naruto',
            'naruot': 'naruto',
            'naurto': 'naruto',
            # SITE typos
            'amazone': 'amazon',
            'amazn': 'amazon',
            'flipkrt': 'flipkart',
            'filpkart': 'flipkart',
        }
        corrected_query = query_lower
        for typo, correction in typo_corrections.items():
            corrected_query = re.sub(r'\b' + typo + r'\b', correction, corrected_query)
        
        # Use corrected query for detection
        query_lower = corrected_query
        
        # ================================================================
        # STEP 1: EXTRACT PRODUCT TYPE DYNAMICALLY
        # ================================================================
        # Instead of hardcoding every product, extract the main product noun
        # from the query using linguistic patterns
        
        product_type = "product"
        category = "general"
        is_laptop = False
        is_phone = False
        is_clothing = False
        clothing_type = None
        
        # ============================================================
        # DYNAMIC PRODUCT EXTRACTION (Primary Method)
        # ============================================================
        # Extract the core product by finding nouns - more specific patterns
        
        # Extended list of non-product words to filter
        non_products = {'a', 'an', 'the', 'my', 'me', 'i', 'for', 'with', 'and', 'or', 'to', 
                       'quality', 'best', 'good', 'high', 'low', 'new', 'some', 'any',
                       'movies', 'movie', 'video', 'videos', 'music', 'watching', 'playing',
                       'online', 'find', 'buy', 'get', 'show', 'search', 'looking', 'need', 'want',
                       'order', 'please', 'help', 'can', 'you', 'personal', 'indoor', 'outdoor',
                       'photography', 'gaming', 'work', 'home', 'office', 'coding', 'programming'}
        
        product_extraction_patterns = [
            # Pattern 1: "looking for [a] [adj] PRODUCT for [purpose]" - specific pattern
            r'looking\s+for\s+(?:a\s+|an\s+)?(?:\w+\s+)?(\w+)\s+for\s+',
            # Pattern 2: word right before "for/under/below/with" (but not "looking for")
            r'(?<!looking\s)(\w+)\s+(?:for|under|below|with|around|about)\s+',
            # Pattern 3: last significant word before price/budget
            r'(\w+)\s+(?:under|below)\s+\d+',
            # Pattern 4: word after specific adjectives (last word pattern)
            r'(?:personal|portable|indoor|outdoor|wireless|bluetooth|gaming|quality|good)\s+(\w+)',
            # Pattern 5: word before "on amazon/flipkart"
            r'(\w+)\s+on\s+(?:amazon|flipkart|myntra)',
        ]
        
        extracted_product = None
        for pattern in product_extraction_patterns:
            match = re.search(pattern, query_lower)
            if match:
                candidate = match.group(1).strip()
                if candidate and candidate not in non_products and len(candidate) > 2:
                    extracted_product = candidate
                    break
        
        # ============================================================
        # KNOWN CATEGORY DETECTION (for site routing)
        # ============================================================
        # CLOTHING PATTERNS
        clothing_patterns = {
            'hoodie': ['hoodie', 'hoodies', 'sweatshirt'],
            'jacket': ['jacket', 'jackets', 'windbreaker', 'bomber'],
            't-shirt': ['tshirt', 't-shirt', 't shirt', 'tee'],
            'shirt': ['shirt', 'shirts'],
            'jeans': ['jeans', 'denim', 'pants'],
            'dress': ['dress', 'dresses', 'gown'],
            'sweater': ['sweater', 'pullover', 'cardigan'],
            'shorts': ['shorts'],
            'track pants': ['track pants', 'joggers', 'sweatpants'],
        }
        
        for clothing_name, patterns in clothing_patterns.items():
            if any(p in query_lower for p in patterns):
                product_type = clothing_name
                category = "fashion"
                is_clothing = True
                clothing_type = clothing_name
                break
        
        # ANIME/FANDOM detection
        is_anime = any(w in query_lower for w in ["anime", "naruto", "one piece", "dragon ball", "attack on titan", "demon slayer", "jujutsu", "manga", "otaku"])
        
        if is_anime and is_clothing:
            product_type = f"anime {clothing_type}"
            category = "anime_merchandise"
        elif is_anime:
            product_type = "anime merchandise"
            category = "anime_merchandise"
        
        # ELECTRONICS PATTERNS (for category routing, not product type)
        if not is_clothing:
            if any(w in query_lower for w in ["laptop", "notebook"]):
                product_type = "gaming laptop" if "gaming" in query_lower else "laptop"
                category = "electronics"
                is_laptop = True
            elif any(w in query_lower for w in ["computer", "pc", "desktop"]):
                product_type = "gaming pc" if "gaming" in query_lower else "computer"
                category = "electronics"
            elif any(w in query_lower for w in ["headphone", "headphones", "earphone", "earphones", "earbuds", "headset"]):
                product_type = "headphones"
                category = "electronics"
            elif re.search(r'\b(phone|mobile|smartphone)\b', query_lower) and not re.search(r'(headphone|earphone)', query_lower):
                product_type = "smartphone"
                category = "electronics"
                is_phone = True
            elif any(w in query_lower for w in ["tv", "television", "smart tv"]):
                product_type = "smart tv"
                category = "electronics"
            # CRITICAL: Use word boundary regex for "watch" to avoid matching "watching"
            elif re.search(r'\b(watch|smartwatch|smart watch)\b', query_lower) and not re.search(r'\bwatching\b', query_lower):
                product_type = "smartwatch"
                category = "electronics"
            # ============================================================
            # FALLBACK: Use extracted product if no known category matched
            # ============================================================
            elif extracted_product:
                product_type = extracted_product
                # Determine category based on common electronics keywords in query
                electronics_indicators = ["indoor", "outdoor", "wireless", "bluetooth", "usb", 
                                          "battery", "charging", "portable", "hd", "4k", "1080p",
                                          "led", "lcd", "display", "screen", "audio", "video",
                                          "projector", "speaker", "camera", "monitor", "printer",
                                          "keyboard", "mouse", "router", "charger", "power bank",
                                          "tablet", "kindle", "console", "gaming", "vr", "drone"]
                if any(w in query_lower for w in electronics_indicators):
                    category = "electronics"
                else:
                    category = "general"
        
        # ================================================================
        # NON-PRODUCT QUERY DETECTION
        # ================================================================
        # Detect queries that are NOT shopping-related
        non_product_indicators = [
            "weather", "time", "date", "news", "temperature",
            "who is", "what is", "how to", "why", "when",
            "tell me about", "explain", "define",
        ]
        is_non_product = any(indicator in query_lower for indicator in non_product_indicators)
        
        # Also check if product_type is still default "product" (nothing detected)
        # and query doesn't contain common shopping words
        shopping_indicators = ["buy", "order", "get", "find", "show", "search", "looking for", 
                               "need", "want", "under", "below", "price", "budget", "₹", "rs",
                               "compare", "better", "best", "vs", "versus", "or"]  # Comparison indicators
        has_shopping_intent = any(word in query_lower for word in shopping_indicators)
        
        # Check for product brand mentions (even in comparison queries)
        phone_brands = ["iphone", "samsung", "oneplus", "realme", "xiaomi", "vivo", "oppo", "pixel", "motorola", "nokia"]
        laptop_brands = ["hp", "dell", "asus", "acer", "lenovo", "msi", "macbook", "thinkpad"]
        has_brand_mention = any(brand in query_lower for brand in phone_brands + laptop_brands)
        
        # For comparison queries with brands, detect as that category
        if has_brand_mention and any(w in query_lower for w in ["compare", "better", "vs", "or"]):
            if any(brand in query_lower for brand in phone_brands):
                product_type = "smartphone"
                category = "electronics"
                is_phone = True
            elif any(brand in query_lower for brand in laptop_brands):
                product_type = "laptop"
                category = "electronics"
                is_laptop = True
        
        if is_non_product or (product_type == "product" and not has_shopping_intent and not has_brand_mention):
            # This is likely a non-shopping query
            product_type = "unknown"
            category = "general"
        
        # ================================================================
        # STEP 2: EXTRACT ALL SPECIFICATIONS (Comprehensive patterns)
        # ================================================================
        exact_specs = []
        must_have_keywords = []
        search_modifiers = []
        
        # Product type is always a must-have
        if is_laptop:
            must_have_keywords.append("laptop")
        if is_phone:
            must_have_keywords.append("phone")
        if is_clothing and clothing_type:
            must_have_keywords.append(clothing_type)
        if is_anime:
            must_have_keywords.append("anime")
        
        # CLOTHING-SPECIFIC MODIFIERS
        clothing_modifiers = []
        if "winter" in query_lower:
            clothing_modifiers.append("winter")
            exact_specs.append("winter")
        if "summer" in query_lower:
            clothing_modifiers.append("summer")
        if "oversized" in query_lower:
            clothing_modifiers.append("oversized")
            exact_specs.append("oversized")
        if "printed" in query_lower or "print" in query_lower:
            clothing_modifiers.append("printed")
        if "graphic" in query_lower:
            clothing_modifiers.append("graphic")
        if "cotton" in query_lower:
            clothing_modifiers.append("cotton")
        if "fleece" in query_lower:
            clothing_modifiers.append("fleece")
            exact_specs.append("fleece")
        
        # Add theme/franchise keywords
        theme_keywords = []
        for theme in ["naruto", "one piece", "dragon ball", "attack on titan", "demon slayer", "jujutsu kaisen", "anime"]:
            if theme in query_lower:
                theme_keywords.append(theme)
                search_modifiers.append(theme)
        
        # --- GPU PATTERNS ---
        gpu_patterns = [
            r'(rtx\s*\d{4}(?:\s*ti)?)',      # RTX 4060, RTX 4070 Ti
            r'(gtx\s*\d{4}(?:\s*ti)?)',      # GTX 1660, GTX 1080 Ti
            r'(rx\s*\d{4}(?:\s*xt)?)',        # RX 6700, RX 7800 XT
            r'(radeon\s*\w+)',                # Radeon graphics
            r'(intel\s*(?:iris|uhd)\s*\w*)',  # Intel Iris, Intel UHD
        ]
        for pattern in gpu_patterns:
            match = re.search(pattern, query_lower)
            if match:
                spec = match.group(1).upper().replace('  ', ' ')
                exact_specs.append(spec)
                must_have_keywords.append(spec)
                search_modifiers.append(spec)
                break  # Only take first GPU match
        
        # --- CPU PATTERNS (CRITICAL - was missing i7, i5, etc. without hyphen) ---
        cpu_patterns = [
            r'\b(i[3579])\s*(?:processor|cpu)?\b',           # i7 processor, i5, i3, i9
            r'\b(i[3579]-\d{4,5}[a-z]*)\b',                  # i7-12700H, i5-13500
            r'\b(i[3579]\s+\d{1,2}(?:th|nd|rd)?\s*gen)\b',   # i7 12th gen, i5 13th gen
            r'\b(core\s*i[3579])\b',                          # Core i7, Core i5
            r'\b(ryzen\s*[3579]\s*\d{4}[a-z]*)\b',           # Ryzen 7 5800H
            r'\b(ryzen\s*[3579])\b',                          # Ryzen 7, Ryzen 5
            r'\b(m[123](?:\s*pro|\s*max)?)\b',               # M1, M2 Pro, M3 Max
            r'\b(snapdragon\s*\d+)\b',                        # Snapdragon 8 Gen 2
            r'\b(dimensity\s*\d+)\b',                         # Dimensity 9200
            r'\b(helio\s*\w+)\b',                             # Helio G99
        ]
        for pattern in cpu_patterns:
            match = re.search(pattern, query_lower)
            if match:
                spec = match.group(1).strip()
                # Normalize: "i7" -> "i7", "core i7" -> "i7"
                if spec.startswith("core "):
                    spec = spec.replace("core ", "")
                exact_specs.append(spec)
                must_have_keywords.append(spec)
                search_modifiers.append(spec)
                break  # Only take first CPU match
        
        # --- RAM PATTERNS ---
        ram_patterns = [
            r'(\d+)\s*gb\s*(?:ram|memory)',    # 16gb ram, 8gb memory
            r'(\d+)\s*gb(?!\s*(?:ssd|storage|rom))',  # 16gb (not followed by ssd/storage)
            r'(\d+)gb\s+ram',                   # 16gb ram
        ]
        for pattern in ram_patterns:
            match = re.search(pattern, query_lower)
            if match:
                ram_value = match.group(1)
                spec = f"{ram_value}GB"
                exact_specs.append(spec)
                # RAM should be in search but not strictly in title
                search_modifiers.append(f"{ram_value}GB")
                break
        
        # --- STORAGE PATTERNS ---
        storage_patterns = [
            r'(\d+)\s*(?:gb|tb)\s*(?:ssd|nvme|storage)',  # 512GB SSD, 1TB NVMe
            r'(\d+)\s*tb\s*(?:hdd|hard)',                  # 1TB HDD
        ]
        for pattern in storage_patterns:
            match = re.search(pattern, query_lower)
            if match:
                search_modifiers.append(match.group(0))
                break
        
        # --- DISPLAY PATTERNS ---
        display_patterns = [
            r'(\d+)\s*(?:hz|hertz)\s*(?:display|screen|refresh)?',  # 144hz, 120hz display
            r'(\d+)\s*inch(?:es)?',                                  # 15 inch, 17 inches
            r'(amoled|oled|ips|va)\s*(?:display|screen)?',          # AMOLED display
            r'(4k|1080p|2k|qhd|fhd)\s*(?:display|screen)?',         # 4K display
        ]
        for pattern in display_patterns:
            match = re.search(pattern, query_lower)
            if match:
                search_modifiers.append(match.group(0))
        
        # --- SORTING/PRIORITY PATTERNS ---
        sort_by = None
        if any(w in query_lower for w in ["highest rated", "best rated", "top rated", "best reviews"]):
            sort_by = "rating"
        elif any(w in query_lower for w in ["cheapest", "lowest price", "budget"]):
            sort_by = "price_low_high"
        elif any(w in query_lower for w in ["newest", "latest", "new arrival"]):
            sort_by = "newest"
        elif any(w in query_lower for w in ["popular", "bestseller", "best selling"]):
            sort_by = "popularity"
        
        # ================================================================
        # STEP 3: DETECT BUDGET
        # ================================================================
        budget_max = None
        
        # Handle special Indian currency patterns first
        lakh_patterns = [
            r'(\d+(?:\.\d+)?)\s*(?:lakh|lakhs|lac|lacs)',  # 1 lakh, 1.5 lakhs
            r'under\s*(\d+)\s*l(?:akh)?\b',                # under 1L, under 1 lakh
            r'below\s*(\d+)\s*l(?:akh)?\b',                # below 1L
            r'(\d+)\s*l\b',                                 # 1L (standalone)
        ]
        for pattern in lakh_patterns:
            match = re.search(pattern, query_lower)
            if match:
                budget_max = float(match.group(1)) * 100000
                break
        
        # Handle "k" patterns (thousands)
        if budget_max is None:
            k_patterns = [
                r'under\s*(\d+(?:\.\d+)?)\s*k\b',   # under 50k
                r'below\s*(\d+(?:\.\d+)?)\s*k\b',   # below 20k
                r'(\d+(?:\.\d+)?)\s*k\b',           # 50k (standalone)
            ]
            for pattern in k_patterns:
                match = re.search(pattern, query_lower)
                if match:
                    budget_max = float(match.group(1)) * 1000
                    break
        
        # Handle regular number patterns
        if budget_max is None:
            budget_patterns = [
                r'under\s*(?:rs\.?|₹|rupees?)?\s*(\d+(?:,\d+)*(?:\.\d+)?)',
                r'below\s*(?:rs\.?|₹|rupees?)?\s*(\d+(?:,\d+)*(?:\.\d+)?)',
                r'(?:budget|price|max|upto|up to)\s*(?:of|is|:)?\s*(?:rs\.?|₹|rupees?)?\s*(\d+(?:,\d+)*)',
                r'(?:rs\.?|₹|rupees?)\s*(\d+(?:,\d+)*)\s*(?:budget|max|or less)',
                r'around\s*(?:rs\.?|₹|rupees?)?\s*(\d+(?:,\d+)*)',
                r'(?:priced\s+)?(?:below|under)\s+(?:one\s+)?(?:lakh|lac)',  # "below one lakh"
            ]
            for pattern in budget_patterns:
                match = re.search(pattern, query_lower)
                if match:
                    try:
                        budget_max = float(match.group(1).replace(',', ''))
                    except:
                        # Handle "below one lakh" type patterns
                        if 'lakh' in pattern or 'lac' in pattern:
                            budget_max = 100000
                    break
        
        # Special case: "one lakh" or "1 lakh" without explicit "under/below"
        if budget_max is None and ('one lakh' in query_lower or 'one lac' in query_lower):
            budget_max = 100000
        
        # ================================================================
        # STEP 4: DETECT ACTION INTENT
        # ================================================================
        add_to_cart = (
            "add to cart" in query_lower or 
            "add cart" in query_lower or
            "buy" in query_lower or 
            "purchase" in query_lower or 
            "order" in query_lower or
            "cart" in query_lower
        )
        add_to_wishlist = any(w in query_lower for w in ["wishlist", "save for later", "save", "later"])
        
        # ================================================================
        # STEP 5: BUILD OPTIMAL SEARCH QUERY
        # ================================================================
        search_keywords = []
        
        # 1. Add clothing modifiers first (e.g., "anime winter hoodie")
        for mod in theme_keywords[:1]:  # Theme first
            search_keywords.append(mod)
        for mod in clothing_modifiers[:2]:  # Then modifiers like "winter"
            search_keywords.append(mod)
        
        # 2. Add product type
        if product_type and product_type != "product":
            for word in product_type.split():
                if word.lower() not in [k.lower() for k in search_keywords]:
                    search_keywords.append(word)
        
        # 3. Add key specs (CPU, GPU, RAM in order of importance)
        for spec in search_modifiers[:3]:  # Limit to top 3 specs for search
            spec_words = spec.split()
            for word in spec_words:
                if word.lower() not in [k.lower() for k in search_keywords]:
                    search_keywords.append(word)
        
        # ================================================================
        # STEP 6: RETURN STRUCTURED INTENT
        # ================================================================
        # Determine best sites - EXPLICIT SITES TAKE PRIORITY
        if explicit_sites:
            best_sites = explicit_sites
        else:
            best_sites = self.SITE_CATEGORIES.get(category, ["amazon.in", "flipkart.com"])[:2]
        
        return {
            "product": {
                "type": product_type,
                "category": category,
                "search_keywords": search_keywords[:6],
                "brand_preferences": [],
                "model_requirements": None,
                "exact_specs": exact_specs
            },
            "requirements": {
                "must_have": exact_specs + must_have_keywords,
                "must_have_keywords": must_have_keywords,
                "nice_to_have": search_modifiers + clothing_modifiers,
                "avoid": [],
                "reject_if_missing": must_have_keywords
            },
            "budget": {
                "max": budget_max,
                "min": budget_max * 0.7 if budget_max else None,
                "optimal_range": [budget_max * 0.8, budget_max] if budget_max else None,
                "strategy": "specific_range" if budget_max else "flexible",
                "min_acceptable": budget_max * 0.7 if budget_max else None
            },
            "action_intent": {
                "primary_action": "wishlist" if add_to_wishlist else ("buy" if add_to_cart else "search"),
                "add_to_cart": add_to_cart,
                "add_to_wishlist": add_to_wishlist
            },
            "priorities": {
                "ranking": ["features", "quality", "price", "reviews"],
                "weights": {"features": 0.4, "quality": 0.3, "price": 0.2, "reviews": 0.1},
                "sort_by": sort_by  # Explicit sort preference
            },
            "best_sites": best_sites,
            "explicit_site_requested": len(explicit_sites) > 0
        }
    
    def _fallback_product_evaluation(self, product, intent: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback product evaluation without LLM"""
        # Convert to dict if needed
        p = self._product_to_dict(product) if not isinstance(product, dict) else product
        
        score = 0.5
        
        # Price scoring
        price_value = p.get('price_value') or 0
        budget = intent.get('budget', {})
        budget_max = budget.get('max')
        
        if budget_max and price_value:
            if price_value <= budget_max:
                utilization = price_value / budget_max
                if utilization >= 0.8:
                    score += 0.2  # Good budget utilization
                elif utilization >= 0.6:
                    score += 0.1
            else:
                score -= 0.3  # Over budget
        
        # Rating scoring
        rating = p.get('rating') or 0
        if rating >= 4.0:
            score += 0.15
        elif rating >= 3.5:
            score += 0.1
        
        return {
            "overall_score": min(1.0, max(0.0, score)),
            "budget_fit": {"score": 0.5, "verdict": "unknown"},
            "feature_match": {"score": 0.5},
            "recommendation": "acceptable",
            "reasoning": "Evaluated using fallback logic"
        }
    
    def _fallback_comparison(self, products: List[Any], intent: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback comparison without LLM"""
        if not products:
            return {"recommendation": None}
        
        # Convert products to dicts if needed
        products_as_dicts = [self._product_to_dict(p) if not isinstance(p, dict) else p for p in products]
        
        # Score products
        scored = []
        budget_max = intent.get('budget', {}).get('max')
        
        for i, p in enumerate(products_as_dicts[:5]):
            score = 0.5
            price = p.get('price_value') or 0
            rating = p.get('rating') or 0
            
            if budget_max and price:
                if price <= budget_max:
                    util = price / budget_max
                    score += 0.3 if util >= 0.8 else 0.15
                else:
                    score -= 0.3
            
            if rating >= 4.0:
                score += 0.2
            
            scored.append((i, score, p))
        
        scored.sort(key=lambda x: x[1], reverse=True)
        winner = scored[0]
        
        return {
            "winner": {
                "index": winner[0],
                "title": winner[2].get('title', 'Unknown'),
                "score": winner[1]
            },
            "recommendation": f"Best option based on price and rating",
            "alternatives": [s[2].get('title', '')[:50] for s in scored[1:3]]
        }
