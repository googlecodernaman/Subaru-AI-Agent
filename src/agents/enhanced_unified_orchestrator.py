"""
Intelligent Orchestrator with enhanced multi-step planning and site-aware navigation
"""
from __future__ import annotations

import os
import re
import math
import asyncio
import time
import json
import yaml
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple

from ..executors.playwright_runner import PlaywrightRunner
from ..executors.dynamic_action_executor import DynamicActionExecutor
from ..nlu.enhanced_llm_client import LLMClientFactory, LLMSchemaError
from ..utils.logging import get_logger
from ..utils.credentials import get_credentials
from ..storage.elasticsearch_client import get_elasticsearch_cache, ElasticsearchProductCache
from .intelligent_reasoning import IntelligentReasoningEngine, ReasoningContext
from .retrieval_verifier import RetrievalVerifier, create_verification_loop, HallucinationDetector
from ..models.evidence import EvidenceCollector, create_evidence_for_product
from ..models.confidence import (
    ConfidenceCalculator, 
    FallbackTemplates, 
    SlotValidator,
    should_use_fallback
)

logger = get_logger(__name__)


@dataclass
class ActionRecord:
    step: int
    type: str
    input: Dict[str, Any] = field(default_factory=dict)
    observation: Dict[str, Any] = field(default_factory=dict)
    status: str = "pending"
    error: Optional[str] = None
    llm_reasoning: Optional[str] = None


@dataclass
class ExtractedProduct:
    title: str
    price_raw: Optional[str] = None
    price_value: Optional[float] = None
    rating: Optional[float] = None
    url: Optional[str] = None
    score: Optional[float] = None
    specs: Optional[Dict[str, Any]] = None
    reviews_count: Optional[int] = None


@dataclass
class UserPreferences:
    size: Optional[str] = None
    color_preferences: List[str] = field(default_factory=list)
    price_range: Optional[Dict[str, float]] = None
    brand_preferences: List[str] = field(default_factory=list)
    clothing_types: List[str] = field(default_factory=list)


class IntelligentOrchestrator:
    """Enhanced orchestrator with intelligent multi-step planning and execution"""

    def __init__(self):
        self.runner = PlaywrightRunner()
        self.llm = None
        self.site_configs: Dict[str, Dict[str, Any]] = {}
        self.user_preferences = UserPreferences()
        self._load_site_configs()
        
        # Initialize Elasticsearch cache
        self.es_cache = get_elasticsearch_cache()
        if self.es_cache.is_available():
            logger.info("✅ Elasticsearch cache enabled")
        else:
            logger.info("⚠️ Elasticsearch not available, using live scraping only")
        
        # Try Gemini first, fallback to Groq
        gemini_key = os.getenv("GEMINI_API_KEY")
        groq_key = os.getenv("GROQ_API_KEY")
        
        if gemini_key:
            try:
                self.llm = LLMClientFactory.create_client("gemini", api_key=gemini_key)
                logger.info("Initialized with Gemini LLM client")
            except Exception as e:
                logger.warning(f"Failed to init Gemini client: {e}")
        
        if not self.llm and groq_key:
            try:
                self.llm = LLMClientFactory.create_client("groq", api_key=groq_key)
                logger.info("Initialized with Groq LLM client")
            except Exception as e:
                logger.warning(f"Failed to init Groq client: {e}")
        
        # Initialize intelligent reasoning engine
        self.reasoning_engine = IntelligentReasoningEngine(self.llm)
        
        # Initialize dynamic action executor (will be set after browser starts)
        self.action_executor: Optional[DynamicActionExecutor] = None

    def _load_site_configs(self):
        """Load site configurations"""
        base_dir = os.path.join("configs", "sites")
        for fname in os.listdir(base_dir):
            if fname.endswith(".yml") or fname.endswith(".yaml"):
                path = os.path.join(base_dir, fname)
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        data = yaml.safe_load(f)
                        if data and data.get("site_name"):
                            site_name = data["site_name"].lower()
                            domain = self._normalize_site(site_name)
                            self.site_configs[domain] = data
                except Exception as e:
                    logger.warning(f"Failed loading site config {fname}: {e}")

    def _normalize_site(self, site: str) -> str:
        """Normalize site name to domain"""
        site = site.lower()
        if site in ("amazon", "amazon.in"): return "amazon.in"
        if site in ("flipkart", "flipkart.com"): return "flipkart.com"
        if site in ("blinkit", "blinkit.com"): return "blinkit.com"
        if site in ("thesouledstore", "thesouledstore.com"): return "thesouledstore.com"
        if site in ("bewkoof", "bewakoof.com"): return "bewkoof.com"
        return site

    async def _extract_search_strategy(self, command: str) -> Dict[str, Any]:
        """Use LLM to extract intelligent search strategy and information"""
        try:
            if not self.llm:
                logger.info("No LLM available, using intelligent fallback analysis")
                return self._intelligent_fallback_analysis(command)
            
            prompt = f"""
            You are a semantic analyzer for product search. Analyze this user request and extract precise search information.
            
            User Request: "{command}"
            
            SEMANTIC ANALYSIS STEPS:
            1. Identify the TARGET PRODUCT (what exactly the user wants)
            2. Extract CORE ATTRIBUTES (brand, model, key features)
            3. Determine BUDGET STRATEGY (price positioning)
            4. Identify SPECIFIC REQUIREMENTS (performance, features, use case)
            
            Return JSON with:
            {{
                "target_product": "Specific product type (e.g., 'gaming laptop', 'bluetooth headphones')",
                "primary_keywords": "2-3 words optimized for search (product type + key attribute)",
                "category": "Product category",
                "semantic_intent": {{
                    "use_case": "How will product be used",
                    "priority_features": ["Most important features in order"],
                    "budget_strategy": "value_seeking|premium|budget_conscious|specific_range"
                }},
                "filters": {{
                    "price_range": {{"min": null, "max": number, "target_range": [min, max]}},
                    "brand": ["specific brands if mentioned"],
                    "specifications": {{"key": "value pairs for specs"}},
                    "features": ["required features"],
                    "performance_tier": "entry|mid|high|premium"
                }},
                "search_refinement": {{
                    "exclude_terms": ["terms to avoid in search"],
                    "boost_terms": ["terms to emphasize"],
                    "alternative_queries": ["backup search terms if primary fails"]
                }},
                "add_to_cart": true/false
            }}
            
            EXAMPLES:
            
            User: "gaming laptop under 100000 with RTX 4060"
            {{
                "target_product": "gaming laptop",
                "primary_keywords": "gaming laptop RTX",
                "category": "electronics",
                "semantic_intent": {{
                    "use_case": "gaming",
                    "priority_features": ["RTX 4060 GPU", "gaming performance", "under 100000"],
                    "budget_strategy": "specific_range"
                }},
                "filters": {{
                    "price_range": {{"max": 100000, "target_range": [80000, 100000]}},
                    "specifications": {{"GPU": "RTX 4060", "type": "gaming"}},
                    "performance_tier": "mid"
                }},
                "search_refinement": {{
                    "boost_terms": ["RTX 4060", "gaming"],
                    "exclude_terms": ["business laptop", "ultrabook"],
                    "alternative_queries": ["RTX 4060 laptop", "gaming laptop 100000"]
                }}
            }}
            
            User: "bluetooth headphones with longest battery backup under 2000"
            {{
                "target_product": "bluetooth headphones",
                "primary_keywords": "bluetooth headphones battery",
                "category": "electronics",
                "semantic_intent": {{
                    "use_case": "music listening",
                    "priority_features": ["long battery life", "bluetooth connectivity", "under 2000"],
                    "budget_strategy": "value_seeking"
                }},
                "filters": {{
                    "price_range": {{"max": 2000, "target_range": [1500, 2000]}},
                    "features": ["long battery", "bluetooth 5.0+"],
                    "performance_tier": "mid"
                }},
                "search_refinement": {{
                    "boost_terms": ["battery backup", "playtime", "hours"],
                    "exclude_terms": ["wired", "earbuds"],
                    "alternative_queries": ["wireless headphones battery", "bluetooth headset long battery"]
                }}
            }}
            
            Return ONLY valid JSON.
            """
            
            response = await self.llm.generate_async(prompt)
            import json
            search_info = json.loads(response.strip())
            logger.info(f"LLM extracted search strategy: {search_info}")
            return search_info
            
        except Exception as e:
            logger.warning(f"LLM search strategy extraction failed: {e}, using intelligent fallback")
            return self._intelligent_fallback_analysis(command)

    def _extract_search_query_fallback(self, command: str) -> str:
        """Fallback method to extract clean search terms from command"""
        # Remove common instruction phrases
        clean_command = command.lower()
        patterns_to_remove = [
            r'\band add to cart\b',
            r'\badd to cart\b', 
            r'\bfind\s+',
            r'\bsearch for\s+',
            r'\blook for\s+',
            r'\bbuy\s+',
            r'\bpurchase\s+',
            r'\bget\s+',
            r'\border\s+'
        ]
        
        for pattern in patterns_to_remove:
            clean_command = re.sub(pattern, '', clean_command).strip()
        
        return clean_command.strip()

    def _intelligent_fallback_analysis(self, command: str) -> Dict[str, Any]:
        """Intelligent fallback analysis without LLM"""
        command_lower = command.lower()
        
        # Detect target product
        target_product = "unknown"
        if "laptop" in command_lower:
            if "gaming" in command_lower:
                target_product = "gaming laptop"
            else:
                target_product = "laptop"
        elif "headphone" in command_lower:
            target_product = "bluetooth headphones" if "bluetooth" in command_lower else "headphones"
        elif "phone" in command_lower:
            target_product = "smartphone"
        elif "earbuds" in command_lower:
            target_product = "wireless earbuds"
        
        # Extract budget information
        budget_info = {}
        budget_match = re.search(r"under\s*(\d+)(k)?(?:000)?", command_lower)
        if budget_match:
            budget_value = float(budget_match.group(1))
            if budget_match.group(2) or budget_value < 1000:  # 'k' suffix or small number
                budget_value *= 1000
            budget_info = {
                "max": budget_value,
                "target_range": [budget_value * 0.8, budget_value]  # Target 80-100% of budget
            }
        
        # Extract features
        features = []
        if "battery" in command_lower or "backup" in command_lower:
            features.append("long battery life")
        if "rtx" in command_lower:
            gpu_match = re.search(r"rtx\s*(\d+)", command_lower)
            if gpu_match:
                features.append(f"RTX {gpu_match.group(1)}")
        if "ram" in command_lower:
            features.append("high RAM")
        if "gaming" in command_lower:
            features.append("gaming performance")
        if "streaming" in command_lower:
            features.append("streaming capable")
        
        # Determine budget strategy
        budget_strategy = "value_seeking"
        if "budget" in command_lower or "cheap" in command_lower:
            budget_strategy = "budget_conscious"
        elif "best" in command_lower or "premium" in command_lower:
            budget_strategy = "premium"
        elif budget_info:
            budget_strategy = "specific_range"
        
        # Generate optimized search keywords
        if target_product == "gaming laptop":
            primary_keywords = "gaming laptop"
            if "rtx" in command_lower:
                primary_keywords += " RTX"
        elif target_product == "bluetooth headphones":
            primary_keywords = "bluetooth headphones"
            if "battery" in command_lower:
                primary_keywords += " battery"
        else:
            primary_keywords = target_product
        
        return {
            "target_product": target_product,
            "primary_keywords": primary_keywords,
            "category": "electronics",
            "semantic_intent": {
                "use_case": "general",
                "priority_features": features[:3],  # Top 3 features
                "budget_strategy": budget_strategy
            },
            "filters": {
                "price_range": budget_info,
                "features": features,
                "performance_tier": "mid"
            },
            "search_refinement": {
                "boost_terms": features[:2],
                "exclude_terms": [],
                "alternative_queries": [primary_keywords]
            },
            "add_to_cart": self._should_add_to_cart(command)
        }

    def _should_add_to_cart(self, command: str) -> bool:
        """Check if the command includes add to cart intent"""
        command_lower = command.lower()
        cart_keywords = [
            'add to cart',
            'add to basket',
            'buy',
            'purchase',
            'order',
            'get this',
            'add this'
        ]
        return any(keyword in command_lower for keyword in cart_keywords)

    async def _detect_and_apply_filters(self, search_info: Dict[str, Any], domain: str) -> bool:
        """Detect and apply filters on the current page using LLM guidance"""
        try:
            if not self.llm or not search_info.get("filters"):
                return True  # No filters to apply
            
            # Get current page content to analyze available filters
            page_content = await self.runner.page.content()
            
            # Use LLM to identify filter elements on the page
            prompt = f"""
            Analyze this product search page HTML to identify filter elements that match the user's requirements.
            
            User's filter requirements: {search_info.get("filters", {})}
            Domain: {domain}
            
            Page HTML (truncated): {page_content[:3000]}...
            
            Find CSS selectors for:
            1. Price range filters (min/max price inputs or price range sliders)
            2. Brand filters (checkboxes or links for brands)
            3. Category/subcategory filters
            4. Feature filters (like color, size, etc.)
            5. Rating filters
            
            Return JSON with filter selectors and actions:
            {{
                "price_filters": {{"min_selector": "...", "max_selector": "...", "apply_button": "..."}},
                "brand_filters": {{"brand_name": "selector_for_brand_checkbox"}},
                "feature_filters": {{"filter_name": "selector"}},
                "sort_filters": {{"relevance": "...", "price_low_high": "...", "price_high_low": "..."}}
            }}
            
            Return only valid JSON or {{"no_filters": true}} if no filters are detected.
            """
            
            response = await self.llm.generate_async(prompt)
            import json
            filter_data = json.loads(response.strip())
            
            if filter_data.get("no_filters"):
                logger.info("No applicable filters detected on page")
                return True
            
            # Apply detected filters
            await self._apply_detected_filters(filter_data, search_info["filters"])
            return True
            
        except Exception as e:
            logger.warning(f"Filter detection/application failed: {e}")
            return True  # Don't fail the whole search for filter issues

    async def _apply_detected_filters(self, filter_data: Dict[str, Any], user_filters: Dict[str, Any]) -> None:
        """Apply the detected filters based on user requirements"""
        try:
            # Apply price filters
            if "price_filters" in filter_data and "price_range" in user_filters:
                price_range = user_filters["price_range"]
                price_filters = filter_data["price_filters"]
                
                if price_range.get("min") and price_filters.get("min_selector"):
                    await self.runner.page.fill(price_filters["min_selector"], str(price_range["min"]))
                    await asyncio.sleep(1)
                
                if price_range.get("max") and price_filters.get("max_selector"):
                    await self.runner.page.fill(price_filters["max_selector"], str(price_range["max"]))
                    await asyncio.sleep(1)
                
                if price_filters.get("apply_button"):
                    await self.runner.page.click(price_filters["apply_button"])
                    await asyncio.sleep(2)
            
            # Apply brand filters
            if "brand_filters" in filter_data and "brand" in user_filters:
                for brand in user_filters["brand"]:
                    brand_lower = brand.lower()
                    for filter_brand, selector in filter_data["brand_filters"].items():
                        if brand_lower in filter_brand.lower():
                            await self.runner.page.click(selector)
                            await asyncio.sleep(1)
                            break
            
            # Apply feature filters (color, size, etc.)
            if "feature_filters" in filter_data:
                for feature_type, feature_values in user_filters.items():
                    if feature_type in ["color", "size", "features"] and isinstance(feature_values, list):
                        for value in feature_values:
                            value_lower = value.lower()
                            for filter_name, selector in filter_data["feature_filters"].items():
                                if value_lower in filter_name.lower():
                                    await self.runner.page.click(selector)
                                    await asyncio.sleep(1)
                                    break
            
            logger.info("Applied available filters successfully")
            
        except Exception as e:
            logger.warning(f"Error applying filters: {e}")

    async def _compare_products(self, products: List[ExtractedProduct], user_requirements: str) -> Dict[str, Any]:
        """Use LLM to compare products based on user requirements"""
        try:
            if not self.llm or len(products) < 2:
                return {"comparison": "Insufficient products for comparison", "recommendation": None}
            
            # Take top 5 products for comparison
            top_products = products[:5]
            
            # Format product data for LLM
            product_data = []
            for i, product in enumerate(top_products, 1):
                product_info = {
                    "rank": i,
                    "title": product.title,
                    "price": product.price_raw,
                    "rating": product.rating,
                    "url": product.url,
                    "specs": product.specs or {}
                }
                product_data.append(product_info)
            
            prompt = f"""
            You are a product comparison expert. Analyze these products against the specific user requirements and ensure diverse recommendations.
            
            User Requirements: "{user_requirements}"
            
            Products to compare:
            {json.dumps(product_data, indent=2)}
            
            IMPORTANT ANALYSIS CRITERIA:
            1. REQUIREMENT MATCHING: How well does each product meet the SPECIFIC user requirements?
            2. BUDGET OPTIMIZATION: For "under X" budgets, prioritize products using 80-100% of budget (better value)
            3. FEATURE DIFFERENTIATION: Identify unique strengths of each product
            4. USE CASE ALIGNMENT: Match product strengths to user's intended use
            5. DIVERSITY: Ensure different products for different needs (don't always pick the same one)
            
            SPECIFIC ANALYSIS FOR DIFFERENT PRODUCT TYPES:
            - Gaming Laptops: Focus on GPU, CPU, RAM, storage, cooling, display
            - Headphones: Focus on battery, audio quality, comfort, connectivity
            - Smartphones: Focus on camera, performance, battery, display, price-to-performance
            
            BUDGET ANALYSIS RULES:
            - If user says "under 100000", products around 80000-95000 are BETTER VALUE than 50000 products
            - Don't recommend the cheapest option unless user specifically wants "budget" or "cheapest"
            - Higher utilization of stated budget often means better specifications
            
            Return detailed JSON analysis:
            {{
                "requirement_analysis": {{
                    "user_priorities": ["extracted priority list from requirements"],
                    "budget_target": "optimal price range based on user budget",
                    "use_case": "primary use case identified"
                }},
                "product_rankings": [
                    {{
                        "rank": 1,
                        "title": "Product name",
                        "price": "price",
                        "score": 0.95,
                        "strengths": ["key advantages"],
                        "weaknesses": ["limitations"],
                        "best_for": "specific use case this product excels at",
                        "requirement_match": 0.9
                    }}
                ],
                "best_match": {{
                    "rank": 1,
                    "title": "Recommended product name",
                    "reasoning": "Detailed explanation why this specific product best meets the user's exact requirements",
                    "value_proposition": "Why this price point is optimal for user's budget"
                }},
                "comparison_matrix": {{
                    "performance": {{"product1": "high", "product2": "medium"}},
                    "value_for_money": {{"product1": "excellent", "product2": "good"}},
                    "build_quality": {{"product1": "premium", "product2": "good"}}
                }},
                "detailed_analysis": {{
                    "price_analysis": "Why recommended price point is optimal for user's budget",
                    "feature_analysis": "Key feature differences and which matter most for user's needs",
                    "quality_analysis": "Build quality and reliability comparison"
                }},
                "recommendation": "Final recommendation with specific reasoning for this user's exact requirements",
                "alternatives": [
                    {{
                        "title": "Alternative product",
                        "reason": "When to choose this instead"
                    }}
                ]
            }}
            """
            
            response = await self.llm.generate_async(prompt)
            import json
            comparison = json.loads(response.strip())
            logger.info("Generated detailed product comparison")
            return comparison
            
        except Exception as e:
            logger.warning(f"Product comparison failed: {e}")
            return {
                "comparison": f"Comparison failed: {str(e)}",
                "recommendation": "Please review the products manually"
            }

    async def _perform_login(self, domain: str) -> bool:
        """
        Perform login on the site using dynamic element discovery.
        Uses homepage sign-in links instead of direct login URLs (more reliable).
        Has a 60-second timeout to prevent hanging.
        """
        try:
            # Add timeout to prevent login from hanging forever
            return await asyncio.wait_for(
                self._perform_login_internal(domain),
                timeout=60.0  # 60 second timeout for login
            )
        except asyncio.TimeoutError:
            logger.warning(f"Login timed out for {domain} after 60 seconds")
            return False
        except Exception as e:
            logger.error(f"Login failed for {domain}: {e}")
            return False
    
    async def _perform_login_internal(self, domain: str) -> bool:
        """Internal login implementation"""
        try:
            credentials = get_credentials(domain)
            if not credentials or not credentials.get("username") or not credentials.get("password"):
                logger.info(f"No credentials configured for {domain}, skipping login")
                return True  # Not an error, just skip login
            
            logger.info(f"Attempting login for {domain}")
            page = self.runner.page
            
            # Strategy 0: Check if we have a direct login URL and use it FIRST (User Preference)
            login_url = credentials.get("login_url")
            sign_in_clicked = False
            
            if login_url:
                logger.info(f"Using direct login URL for {domain}: {login_url}")
                await self.runner.open_url(login_url)
                await asyncio.sleep(2)
                sign_in_clicked = True
            else:
                # Strategy 1: Find and click sign-in link from current page (homepage)
                # Common sign-in link selectors for various sites
                sign_in_selectors = [
                    # Amazon
                    "a#nav-link-accountList",
                    "a:has-text('Sign in')",
                    "a:has-text('Hello, sign in')",
                    "span:has-text('Hello, sign in')",
                    "#nav-signin-tooltip a",
                    # Flipkart
                    "a:has-text('Login')",
                    "button:has-text('Login')",
                    # Generic
                    "a[href*='signin']",
                    "a[href*='login']",
                    "a[href*='sign-in']",
                    ".signin-link",
                    ".login-link",
                ]
                
                for selector in sign_in_selectors:
                    try:
                        element = await page.query_selector(selector)
                        if element:
                            await element.click()
                            await asyncio.sleep(2)
                            sign_in_clicked = True
                            logger.info(f"Clicked sign-in link using: {selector}")
                            break
                    except Exception:
                        continue
            
            if not sign_in_clicked:
                logger.warning(f"No sign-in link or login URL found for {domain}")
                return False
            
            # Check if we're on an error page
            current_url = page.url
            page_content = await page.content()
            if "looking for something" in page_content.lower() or "page not found" in page_content.lower():
                logger.warning(f"Login page not found, trying alternative approach")
                # Navigate back to homepage and try again
                await self.runner.open_url(f"https://www.{domain}")
                await asyncio.sleep(2)
                return await self._perform_login_from_homepage(domain, credentials)
            
            # Now perform the actual login
            return await self._execute_login_form(domain, credentials)
                        
        except Exception as e:
            logger.error(f"Login failed for {domain}: {e}")
            return False
    
    async def _perform_login_from_homepage(self, domain: str, credentials: Dict[str, Any]) -> bool:
        """Fallback: Navigate to homepage and trigger login from there"""
        try:
            page = self.runner.page
            
            # For Amazon, hover over account menu to reveal sign-in
            if "amazon" in domain:
                try:
                    account_menu = await page.query_selector("#nav-link-accountList")
                    if account_menu:
                        await account_menu.hover()
                        await asyncio.sleep(1)
                        
                        # Click the sign in button in dropdown
                        signin_btn = await page.query_selector("#nav-flyout-ya-signin a, a:has-text('Sign in')")
                        if signin_btn:
                            await signin_btn.click()
                            await asyncio.sleep(2)
                            return await self._execute_login_form(domain, credentials)
                except Exception as e:
                    logger.debug(f"Amazon hover login failed: {e}")
            
            # For other sites, try clicking any login/signin link
            login_links = await page.query_selector_all("a[href*='login'], a[href*='signin'], button:has-text('Login')")
            for link in login_links[:3]:
                try:
                    await link.click()
                    await asyncio.sleep(2)
                    
                    # Check if login form appeared
                    email_input = await page.query_selector("input[type='email'], input[name='email'], #ap_email, input[type='text'][name*='user']")
                    if email_input:
                        return await self._execute_login_form(domain, credentials)
                except Exception:
                    continue
            
            logger.warning(f"Could not find login form for {domain}")
            return False
            
        except Exception as e:
            logger.error(f"Homepage login failed for {domain}: {e}")
            return False
    
    async def _execute_login_form(self, domain: str, credentials: Dict[str, Any]) -> bool:
        """Execute the actual login form filling and submission"""
        try:
            page = self.runner.page
            username = credentials.get("username")
            password = credentials.get("password")
            
            # Dynamic email/username field detection
            email_selectors = [
                credentials.get("username_selector"),
                "#ap_email",  # Amazon
                "#email",
                "input[type='email']",
                "input[name='email']",
                "input[name='username']",
                "input[type='text'][autocomplete='email']",
                "input[type='text'][name*='user']",
            ]
            
            email_filled = False
            for selector in email_selectors:
                if not selector:
                    continue
                try:
                    element = await page.query_selector(selector)
                    if element and await element.is_visible():
                        await element.fill(username)
                        email_filled = True
                        logger.info(f"Entered email using: {selector}")
                        await asyncio.sleep(1)
                        break
                except Exception:
                    continue
            
            if not email_filled:
                logger.warning("Could not find email input field")
                return False
            
            # Check for continue button (Amazon style two-step login)
            continue_selectors = [
                credentials.get("continue_selector"),
                "#continue",
                "input[type='submit'][id='continue']",
                "button:has-text('Continue')",
                "input:has-text('Continue')",
            ]
            
            for selector in continue_selectors:
                if not selector:
                    continue
                try:
                    element = await page.query_selector(selector)
                    if element and await element.is_visible():
                        await element.click()
                        logger.info(f"Clicked continue using: {selector}")
                        await asyncio.sleep(2)
                        break
                except Exception:
                    continue
            
            # Dynamic password field detection
            password_selectors = [
                credentials.get("password_selector"),
                "#ap_password",  # Amazon
                "#password",
                "input[type='password']",
                "input[name='password']",
            ]
            
            password_filled = False
            for selector in password_selectors:
                if not selector:
                    continue
                try:
                    element = await page.query_selector(selector)
                    if element and await element.is_visible():
                        await element.fill(password)
                        password_filled = True
                        logger.info(f"Entered password using: {selector}")
                        await asyncio.sleep(1)
                        break
                except Exception:
                    continue
            
            if not password_filled:
                logger.warning("Could not find password input field")
                return False
            
            # Submit login
            submit_selectors = [
                credentials.get("submit_selector"),
                "#signInSubmit",  # Amazon
                "button[type='submit']",
                "input[type='submit']",
                "button:has-text('Sign in')",
                "button:has-text('Login')",
                "button:has-text('Sign-In')",
            ]
            
            for selector in submit_selectors:
                if not selector:
                    continue
                try:
                    element = await page.query_selector(selector)
                    if element and await element.is_visible():
                        await element.click()
                        logger.info(f"Submitted login using: {selector}")
                        await asyncio.sleep(3)
                        break
                except Exception:
                    continue
            
            # Verify login success
            await asyncio.sleep(2)
            is_logged_in = await self._verify_login_success(domain)
            
            if is_logged_in:
                logger.info(f"✅ Successfully logged in to {domain}")
                return True
            else:
                logger.warning(f"⚠️ Login may have failed for {domain}")
                return False
                
        except Exception as e:
            logger.error(f"Login form execution failed: {e}")
            return False
    
    async def _verify_login_success(self, domain: str) -> bool:
        """Verify if login was successful by checking for logged-in indicators"""
        try:
            page = self.runner.page
            
            # Check for common logged-in indicators
            logged_in_selectors = [
                # Amazon
                "#nav-link-accountList span:has-text('Account')",
                "span.nav-line-1:not(:has-text('Hello, sign in'))",
                "#nav-item-signout",
                # Flipkart
                "a[href*='logout']",
                ".profile-name",
                # Generic
                "a:has-text('My Account')",
                "a:has-text('Logout')",
                "a:has-text('Sign Out')",
                ".user-menu",
                ".account-dropdown",
            ]
            
            for selector in logged_in_selectors:
                try:
                    element = await page.query_selector(selector)
                    if element:
                        return True
                except Exception:
                    continue
            
            # Also check if we're NOT on login page anymore
            current_url = page.url
            if "signin" not in current_url.lower() and "login" not in current_url.lower():
                # Might be logged in, return cautious true
                return True
            
            return False
            
        except Exception:
            return False

    async def execute_agentic_command(self, command: str, options: Dict[str, Any], request_id: str, user_id: Optional[str] = None) -> Dict[str, Any]:
        """Execute command with intelligent multi-step planning using LLM reasoning"""
        started = time.time()
        action_log: List[ActionRecord] = []
        products: List[ExtractedProduct] = []
        per_site_results: Dict[str, int] = {}
        headed = options.get("demo", False)  # Default to headless mode
        
        try:
            logger.info(f"Starting browser with headed={headed}")
            try:
                await self.runner.start(headed=headed)
                logger.info("Browser started successfully")
                
                # Initialize dynamic action executor after browser starts
                self.action_executor = DynamicActionExecutor(self.llm, self.runner)
                
            except Exception as browser_error:
                error_msg = str(browser_error)
                if "Failed to start browser:" in error_msg:
                    clean_error = error_msg
                else:
                    clean_error = f"Failed to start browser: {error_msg}"
                
                logger.error(f"Browser startup failed: {error_msg}")
                return {
                    "success": False,
                    "error": clean_error,
                    "action_history": [],
                    "products_discovered": 0
                }
            
            # ============================================================
            # STEP 1: DEEP INTENT ANALYSIS using IntelligentReasoningEngine
            # ============================================================
            logger.info("Performing deep intent analysis...")
            intent = await self.reasoning_engine.analyze_user_intent(command)
            
            action_log.append(ActionRecord(
                step=1, type="intelligent_intent_analysis",
                input={"command": command},
                observation={
                    "product": intent.get("product", {}),
                    "budget": intent.get("budget", {}),
                    "action_intent": intent.get("action_intent", {}),
                    "priorities": intent.get("priorities", {})
                },
                status="ok",
                llm_reasoning=f"Product: {intent.get('product', {}).get('type', 'unknown')}, "
                              f"Budget: {intent.get('budget', {}).get('max', 'flexible')}, "
                              f"Action: {intent.get('action_intent', {}).get('primary_action', 'search')}"
            ))
            
            # ============================================================
            # STEP 2: INTELLIGENT SITE SELECTION based on product category
            # ============================================================
            selected_sites = await self.reasoning_engine.select_optimal_sites(intent, original_query=command)
            
            action_log.append(ActionRecord(
                step=2, type="intelligent_site_selection",
                input={"product_category": intent.get("product", {}).get("category", "general")},
                observation={"selected_sites": selected_sites},
                status="ok",
                llm_reasoning=f"Selected {selected_sites} based on product category and user requirements"
            ))
            
            # ============================================================
            # STEP 3: EXECUTE WORKFLOW ON EACH SITE WITH DYNAMIC ACTIONS
            # ============================================================
            for site_domain in selected_sites:
                site_products = await self._execute_intelligent_site_workflow(
                    site_domain, command, intent, action_log
                )
                products.extend(site_products)
                per_site_results[site_domain] = len(site_products)
                
                # Break if we have sufficient results
                if len(products) >= 10:
                    break
            
            # ============================================================
            # STEP 4: INTELLIGENT PRODUCT COMPARISON AND SELECTION
            # ============================================================
            comparison_result = None
            if len(products) >= 2:
                comparison_result = await self.reasoning_engine.compare_products(products, intent)
                action_log.append(ActionRecord(
                    step=len(action_log)+1, type="intelligent_comparison",
                    input={"total_products": len(products)},
                    observation={
                        "winner": comparison_result.get("winner", {}),
                        "recommendation": comparison_result.get("recommendation", "")
                    },
                    status="ok"
                ))
            
            # Select best product based on comparison and scoring WITH requirement filtering
            selected = self._intelligent_product_selection(products, command, comparison_result, intent)
            
            action_log.append(ActionRecord(
                step=len(action_log)+1, type="product_selection",
                input={"total_candidates": len(products), "filtered_by_requirements": True},
                observation={"selected": selected.title if selected else None},
                status="ok"
            ))
            
            # ============================================================
            # STEP 5: EXECUTE FINAL ACTIONS (Cart/Wishlist) if requested
            # ============================================================
            cart_result = None
            wishlist_result = None
            action_intent = intent.get("action_intent", {})
            
            if action_intent.get("add_to_cart") and selected:
                logger.info(f"Adding to cart: {selected.title}")
                
                # Need to login first for cart actions - BUT CHECK IF ALREADY LOGGED IN
                if selected.url:
                    domain = self._extract_domain(selected.url)
                    
                    # Check if already logged in (using persistent browser profile)
                    already_logged_in = False
                    if hasattr(self.runner, 'is_logged_in'):
                        already_logged_in = await self.runner.is_logged_in(domain)
                    
                    if already_logged_in:
                        logger.info(f"✅ Already logged in to {domain}, skipping login")
                    else:
                        login_success = await self._perform_login(domain)
                        if login_success:
                            logger.info("Login successful, proceeding to add to cart")
                        else:
                            logger.warning("Login may have failed, will still try to add to cart")
                
                cart_result = await self.action_executor.add_to_cart(selected.url)
                
                # If add to cart failed due to login requirement, retry after login prompt
                if not cart_result.success and "sign in" in cart_result.message.lower():
                    logger.info("Cart action requires login, attempting login...")
                    await self._perform_login(domain)
                    cart_result = await self.action_executor.add_to_cart(selected.url)
                
                action_log.append(ActionRecord(
                    step=len(action_log)+1, type="add_to_cart",
                    input={"product": selected.title},
                    observation={"success": cart_result.success, "message": cart_result.message},
                    status="ok" if cart_result.success else "failed"
                ))
            
            if action_intent.get("add_to_wishlist") and selected:
                logger.info(f"Adding to wishlist: {selected.title}")
                
                # Need to login first for wishlist actions - BUT CHECK IF ALREADY LOGGED IN
                if selected.url:
                    domain = self._extract_domain(selected.url)
                    
                    # Check if already logged in (using persistent browser profile)
                    already_logged_in = False
                    if hasattr(self.runner, 'is_logged_in'):
                        already_logged_in = await self.runner.is_logged_in(domain)
                    
                    if already_logged_in:
                        logger.info(f"✅ Already logged in to {domain}, skipping login for wishlist")
                    else:
                        login_success = await self._perform_login(domain)
                        if not login_success:
                            logger.warning("Login may have failed, will still try to add to wishlist")
                
                wishlist_result = await self.action_executor.add_to_wishlist(selected.url)
                action_log.append(ActionRecord(
                    step=len(action_log)+1, type="add_to_wishlist",
                    input={"product": selected.title},
                    observation={"success": wishlist_result.success, "message": wishlist_result.message},
                    status="ok" if wishlist_result.success else "failed"
                ))
            
            # ============================================================
            # STEP 6: BUILD EVIDENCE CHAIN AND CALCULATE CONFIDENCE
            # ============================================================
            evidence_collector = EvidenceCollector()
            
            # Add evidence for scraped products
            for product in products:
                if product.title:
                    evidence_collector.add_scraped_evidence(
                        claim="product_available",
                        snippet=product.title[:200],
                        url=product.url or "",
                        confidence=0.9
                    )
            
            # Add evidence for selected product
            if selected:
                evidence_collector.add_scraped_evidence(
                    claim="selected_product_title",
                    snippet=selected.title,
                    url=selected.url or "",
                    confidence=0.95
                )
                if selected.price_raw:
                    evidence_collector.add_scraped_evidence(
                        claim="selected_product_price",
                        snippet=str(selected.price_raw),
                        url=selected.url or "",
                        confidence=0.9
                    )
            
            # Add LLM reasoning evidence
            if comparison_result:
                evidence_collector.add_llm_evidence(
                    claim="product_recommendation",
                    reasoning=str(comparison_result.get("recommendation", ""))[:500],
                    confidence=0.65
                )
            
            # Finalize evidence chain
            evidence_chain = evidence_collector.finalize()
            
            # Calculate confidence score
            confidence = ConfidenceCalculator.calculate(
                evidence_chain=evidence_chain,
                retrieval_success=len(products) > 0,
                products_found=len(products),
                llm_confidence=0.7 if self.llm else 0.5,
                is_cached=False,
                sources=list(per_site_results.keys())
            )
            
            # Check if fallback is needed
            fallback_response = should_use_fallback(
                confidence_score=confidence,
                evidence_chain=evidence_chain,
                intent=intent,
                products_found=len(products)
            )
            
            return {
                "success": selected is not None,
                "intent_analysis": intent,
                "selected_product": {
                    "title": selected.title,
                    "price": selected.price_raw,
                    "rating": selected.rating,
                    "url": selected.url,
                    "score": selected.score,
                    "specs": selected.specs,
                    "reviews_count": selected.reviews_count
                } if selected else None,
                "products_discovered": len(products),
                "per_site_counts": per_site_results,
                "products_preview": [self._product_to_dict(p) for p in products[:8]],
                "product_comparison": comparison_result,
                "action_history": [self._record_to_dict(r) for r in action_log],
                "original_command": command,
                "selected_sites": selected_sites,
                "add_to_cart_result": {"success": cart_result.success, "message": cart_result.message} if cart_result else None,
                "add_to_wishlist_result": {"success": wishlist_result.success, "message": wishlist_result.message} if wishlist_result else None,
                "elapsed_sec": round(time.time()-started, 2),
                # NEW: Evidence and confidence metadata
                "evidence_chain": evidence_chain.to_dict(),
                "confidence": confidence.to_dict(),
                "fallback": fallback_response.to_dict() if fallback_response else None
            }
            
        except Exception as e:
            logger.error(f"Intelligent execution failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "action_history": [self._record_to_dict(r) for r in action_log],
                "products_discovered": len(products)
            }
        finally:
            try:
                if hasattr(self, 'runner') and self.runner:
                    await self.runner.stop()
            except Exception as cleanup_error:
                logger.warning(f"Cleanup failed: {cleanup_error}")
                pass

    async def _execute_intelligent_site_workflow(
        self, 
        domain: str, 
        command: str, 
        intent: Dict[str, Any], 
        action_log: List[ActionRecord]
    ) -> List[ExtractedProduct]:
        """Execute intelligent workflow on a site with dynamic action execution"""
        products = []
        
        # ============================================================
        # STEP 1: GENERATE OPTIMAL SEARCH QUERY (not raw command)
        # ============================================================
        search_query = await self.reasoning_engine.generate_optimal_search_query(intent, domain)
        
        logger.info(f"Optimized search query for {domain}: '{search_query}' (from: '{command}')")
        
        action_log.append(ActionRecord(
            step=len(action_log)+1, type="search_query_optimization",
            input={"original": command, "site": domain},
            observation={"optimized_query": search_query},
            status="ok"
        ))
        
        # ============================================================
        # STEP 2: CHECK ELASTICSEARCH CACHE
        # ============================================================
        if self.es_cache.is_available():
            try:
                budget = intent.get("budget", {})
                cached_products = await self.es_cache.search_cached_products(
                    keywords=search_query,
                    max_price=budget.get("max"),
                    min_price=budget.get("optimal_range", [None])[0] if budget.get("optimal_range") else None,
                    min_rating=3.5,
                    sites=[domain],
                    limit=20
                )
                
                if len(cached_products) >= 10:
                    logger.info(f"✅ ES Cache HIT: {len(cached_products)} products from {domain}")
                    action_log.append(ActionRecord(
                        step=len(action_log)+1, type="cache_hit",
                        input={"query": search_query, "site": domain},
                        observation={"products_found": len(cached_products)},
                        status="ok"
                    ))
                    
                    for p in cached_products:
                        products.append(ExtractedProduct(
                            title=p.get('title', 'Unknown'),
                            price_raw=f"₹{p.get('price', 0):,.0f}",
                            price_value=p.get('price'),
                            rating=p.get('rating'),
                            url=p.get('url'),
                            specs=p.get('specs', {}),
                            reviews_count=p.get('reviews_count')
                        ))
                    
                    return products
            except Exception as e:
                logger.warning(f"Cache check failed: {e}")
        
        # ============================================================
        # STEP 3: NAVIGATE AND LOGIN (for Amazon - only if not already logged in)
        # ============================================================
        site_config = self.site_configs.get(domain, {})
        site_url = site_config.get("url", f"https://{domain}")
        
        await self.runner.open_url(site_url)
        await asyncio.sleep(2)
        
        # For Amazon, check if already logged in before attempting login
        if "amazon" in domain.lower():
            # Check if already logged in (using persistent browser profile)
            already_logged_in = False
            if hasattr(self.runner, 'is_logged_in'):
                already_logged_in = await self.runner.is_logged_in(domain)
            
            if already_logged_in:
                logger.info(f"✅ Already logged in to Amazon, skipping login step")
                action_log.append(ActionRecord(
                    step=len(action_log)+1, type="amazon_login_check",
                    input={"site": domain},
                    observation={"already_logged_in": True},
                    status="ok"
                ))
            else:
                logger.info(f"Amazon detected - not logged in, performing login")
                login_success = await self._perform_login(domain)
                action_log.append(ActionRecord(
                    step=len(action_log)+1, type="amazon_login",
                    input={"site": domain},
                    observation={"success": login_success},
                    status="ok" if login_success else "warning"
                ))
                
                # Navigate back to homepage after login
                if login_success:
                    await self.runner.open_url(site_url)
                    await asyncio.sleep(2)
        
        # Execute search with optimized query
        search_result = await self.runner.search_site(domain, search_query)
        
        action_log.append(ActionRecord(
            step=len(action_log)+1, type="site_search",
            input={"site": domain, "query": search_query},
            observation=search_result,
            status="ok" if search_result.get("success") else "failed"
        ))
        
        if not search_result.get("success"):
            return products
        
        # ============================================================
        # STEP 4: DISCOVER AND APPLY FILTERS/SORT DYNAMICALLY
        # ============================================================
        await asyncio.sleep(2)  # Wait for page to load
        
        # Discover page elements with timeout
        try:
            discovered = await asyncio.wait_for(
                self.action_executor.discover_page_elements("search_results"),
                timeout=30.0  # 30 second timeout for element discovery
            )
        except asyncio.TimeoutError:
            logger.warning("Element discovery timed out, proceeding without filters")
            discovered = {"filters": [], "sort": [], "cart": []}
        
        action_log.append(ActionRecord(
            step=len(action_log)+1, type="element_discovery",
            input={"page_type": "search_results"},
            observation={
                "filters_found": len(discovered.get("filters", [])),
                "sort_found": len(discovered.get("sort", [])),
                "cart_found": len(discovered.get("cart", []))
            },
            status="ok"
        ))
        
        # Apply price filter if budget specified
        budget = intent.get("budget", {})
        if budget.get("max") or budget.get("optimal_range"):
            price_filter = {
                "min": budget.get("optimal_range", [None])[0] if budget.get("optimal_range") else None,
                "max": budget.get("max")
            }
            
            filter_result = await self.action_executor.apply_filter("price", price_filter, intent)
            
            action_log.append(ActionRecord(
                step=len(action_log)+1, type="apply_price_filter",
                input={"filter": price_filter},
                observation={"success": filter_result.success, "message": filter_result.message},
                status="ok" if filter_result.success else "warning"
            ))
        
        # Apply brand filter if specified
        brand_prefs = intent.get("product", {}).get("brand_preferences", [])
        if brand_prefs:
            for brand in brand_prefs[:2]:  # Try first 2 brands
                filter_result = await self.action_executor.apply_filter("brand", brand, intent)
                if filter_result.success:
                    action_log.append(ActionRecord(
                        step=len(action_log)+1, type="apply_brand_filter",
                        input={"brand": brand},
                        observation={"success": True},
                        status="ok"
                    ))
                    break
        
        # Apply CATEGORY filter for clothing/merchandise (e.g., "Hoodies", "T-shirts")
        product_type = intent.get("product", {}).get("type", "")
        category = intent.get("product", {}).get("category", "")
        
        clothing_types = ["hoodie", "jacket", "t-shirt", "shirt", "jeans", "dress", "sweater", "shorts"]
        if category in ["fashion", "anime_merchandise"]:
            # Extract the specific clothing type to filter by
            for clothing_type in clothing_types:
                if clothing_type in product_type.lower():
                    # Apply as category filter
                    filter_result = await self.action_executor.apply_filter("category", clothing_type.title(), intent)
                    action_log.append(ActionRecord(
                        step=len(action_log)+1, type="apply_category_filter",
                        input={"category": clothing_type},
                        observation={"success": filter_result.success, "message": filter_result.message},
                        status="ok" if filter_result.success else "warning"
                    ))
                    break
        
        # Apply sorting based on user priorities OR explicit sort_by from intent
        explicit_sort = intent.get("priorities", {}).get("sort_by")
        
        if explicit_sort:
            # User explicitly requested sorting (e.g., "highest rated")
            sort_by = explicit_sort
            if sort_by == "rating":
                sort_by = "rating"  # Map to actual sort option
            elif sort_by == "price_low":
                sort_by = "price_low_high"
            logger.info(f"Applying explicit sort: {sort_by}")
        else:
            # Infer from priorities
            priorities = intent.get("priorities", {}).get("ranking", [])
            primary_priority = priorities[0] if priorities else "relevance"
            sort_map = {
                "price": "price_low_high",
                "quality": "rating",
                "features": "relevance",
                "reviews": "popularity"
            }
            sort_by = sort_map.get(primary_priority, "relevance")
            
            # If budget strategy is value_seeking, sort by rating
            if intent.get("budget", {}).get("strategy") == "value_seeking":
                sort_by = "rating"
        
        sort_result = await self.action_executor.apply_sort(sort_by)
        
        action_log.append(ActionRecord(
            step=len(action_log)+1, type="apply_sort",
            input={"sort_by": sort_by, "explicit": bool(explicit_sort)},
            observation={"success": sort_result.success},
            status="ok" if sort_result.success else "warning"
        ))
        
        # ============================================================
        # STEP 5: EXTRACT PRODUCTS
        # ============================================================
        await asyncio.sleep(2)  # Wait for filtered results
        
        products = await self._extract_detailed_products(domain, max_items=15)
        
        action_log.append(ActionRecord(
            step=len(action_log)+1, type="product_extraction",
            input={"site": domain},
            observation={"products_found": len(products)},
            status="ok" if products else "warning"
        ))
        
        # Paginate if needed
        if len(products) < 8:
            paginated = await self._intelligent_pagination(domain, max_pages=2)
            products.extend(paginated)
        
        # ============================================================
        # STEP 6: CACHE RESULTS IN ELASTICSEARCH
        # ============================================================
        if self.es_cache.is_available() and products:
            try:
                products_to_cache = [{
                    'title': p.title,
                    'price_value': p.price_value,
                    'price': p.price_raw,
                    'rating': p.rating,
                    'url': p.url,
                    'specs': p.specs or {},
                    'reviews_count': p.reviews_count
                } for p in products]
                
                await self.es_cache.cache_products(
                    products=products_to_cache,
                    site=domain,
                    category=intent.get("product", {}).get("category", "general"),
                    search_keywords=[search_query],
                    ttl_hours=24
                )
            except Exception as e:
                logger.warning(f"Failed to cache products: {e}")
        
        return products

    async def _apply_intelligent_filters(self, domain: str, command: str, action_log: List[ActionRecord]):
        """Apply intelligent filters based on command analysis"""
        filters_applied = []
        
        # Price filter
        budget = self._extract_budget(command)
        if budget and domain in ["amazon.in", "flipkart.com"]:
            try:
                if domain == "amazon.in":
                    # Try to apply price filter on Amazon
                    price_filter_sel = "span:has-text('Price')"
                    if await self.runner.page.query_selector(price_filter_sel):
                        await self.runner.page.click(price_filter_sel)
                        await self.runner.page.wait_for_timeout(1000)
                        filters_applied.append(f"price_under_{int(budget['max'])}")
            except Exception as e:
                logger.warning(f"Failed to apply price filter: {e}")
        
        # Brand/category filters for fashion sites
        if domain in ["thesouledstore.com", "bewkoof.com"]:
            if "naruto" in command.lower():
                try:
                    # Look for anime/character filters
                    anime_filter = await self.runner.page.query_selector("a:has-text('Anime'), a:has-text('Naruto')")
                    if anime_filter:
                        await anime_filter.click()
                        filters_applied.append("anime_category")
                except Exception:
                    pass
        
        if filters_applied:
            action_log.append(ActionRecord(
                step=len(action_log)+1, type="apply_filters",
                input={"site": domain, "command": command},
                observation={"filters_applied": filters_applied},
                status="ok"
            ))

    async def _extract_detailed_products(self, domain: str, max_items: int = 15) -> List[ExtractedProduct]:
        """Extract products with detailed information including specs and reviews"""
        if domain == "amazon.in":
            return await self._extract_products_amazon_detailed(max_items)
        elif domain == "flipkart.com":
            return await self._extract_products_flipkart_detailed(max_items)
        else:
            return await self._extract_products_generic_detailed(domain, max_items)

    async def _extract_products_amazon_detailed(self, max_items: int = 10) -> List[ExtractedProduct]:
        """Extract Amazon products with detailed specs and reviews"""
        # Try multiple selectors for Amazon product cards
        selectors_to_try = [
            "div[data-component-type='s-search-result']",
            "[data-testid='result-info-container']", 
            ".s-result-item",
            "[data-cy='title-recipe-faceout']",
            ".s-card-container"
        ]
        
        products = []
        page = self.runner.page
        
        if not page:
            return products
            
        # Try different selectors until one works
        elements = []
        used_selector = None
        
        for selector in selectors_to_try:
            try:
                logger.info(f"Trying Amazon selector: {selector}")
                await page.wait_for_selector(selector, timeout=5000)
                elements = await page.query_selector_all(selector)
                if elements:
                    used_selector = selector
                    logger.info(f"Found {len(elements)} products with selector: {selector}")
                    break
            except Exception as e:
                logger.debug(f"Selector {selector} failed: {e}")
                continue
        
        if not elements:
            logger.warning("No Amazon product elements found with any selector")
            return products
            
        for el in elements[:max_items]:
            try:
                # Try multiple title selectors
                title = None
                title_selectors = ["h2 a span", "h2 span", ".a-size-mini span", "[data-cy='title-recipe-faceout'] span"]
                for title_sel in title_selectors:
                    title_el = await el.query_selector(title_sel)
                    if title_el:
                        title = (await title_el.inner_text()).strip()
                        if title:
                            break
                
                if not title:
                    continue
                    
                # Price extraction with multiple selectors
                price_raw = None
                price_selectors = [
                    "span.a-price span.a-offscreen",
                    "span.a-price-whole", 
                    ".a-price .a-offscreen",
                    "[data-testid='price-current']"
                ]
                for price_sel in price_selectors:
                    price_el = await el.query_selector(price_sel)
                    if price_el:
                        price_raw = (await price_el.inner_text()).strip()
                        if price_raw:
                            break
                
                price_value = self._parse_price(price_raw) if price_raw else None
                
                # Rating extraction
                rating = None
                rating_selectors = ["span.a-icon-alt", "[data-cy='reviews-block'] span"]
                for rating_sel in rating_selectors:
                    rating_el = await el.query_selector(rating_sel)
                    if rating_el:
                        rating_text = await rating_el.inner_text()
                        rating = self._parse_rating(rating_text)
                        if rating:
                            break
                
                # Reviews count
                reviews_count = None
                reviews_selectors = ["a[href*='#customerReviews'] span", "span[aria-label*='stars']"]
                for reviews_sel in reviews_selectors:
                    reviews_el = await el.query_selector(reviews_sel)
                    if reviews_el:
                        reviews_text = await reviews_el.inner_text()
                        reviews_count = self._parse_reviews_count(reviews_text)
                        if reviews_count:
                            break
                
                # Product URL
                url = None
                link_selectors = ["h2 a", "a[data-cy='title-recipe-faceout']"]
                for link_sel in link_selectors:
                    link_el = await el.query_selector(link_sel)
                    if link_el:
                        url = await link_el.get_attribute("href")
                        if url and url.startswith("/"):
                            url = "https://www.amazon.in" + url
                        break
                
                # Extract basic specs from title
                specs = self._extract_specs_from_text(title)
                
                products.append(ExtractedProduct(
                    title=title,
                    price_raw=price_raw,
                    price_value=price_value,
                    rating=rating,
                    url=url,
                    specs=specs,
                    reviews_count=reviews_count
                ))
                
            except Exception as e:
                logger.debug(f"Failed to extract product data: {e}")
                continue
                
        logger.info(f"Successfully extracted {len(products)} Amazon products")
        return products

    async def _extract_products_flipkart_detailed(self, max_items: int = 10) -> List[ExtractedProduct]:
        """Extract Flipkart products with detailed specs and reviews"""
        # Try multiple selectors for Flipkart product cards
        selectors_to_try = [
            "div[data-id]",
            "div._4ddWXP",
            "div._13oc-S",
            "div._2kHMtA",
            "div._1AtVbE"
        ]
        
        products = []
        page = self.runner.page
        
        if not page:
            return products
            
        # Try different selectors until one works
        elements = []
        used_selector = None
        
        for selector in selectors_to_try:
            try:
                logger.info(f"Trying Flipkart selector: {selector}")
                await page.wait_for_selector(selector, timeout=5000)
                elements = await page.query_selector_all(selector)
                if elements:
                    used_selector = selector
                    logger.info(f"Found {len(elements)} products with selector: {selector}")
                    break
            except Exception as e:
                logger.debug(f"Selector {selector} failed: {e}")
                continue
        
        if not elements:
            logger.warning("No Flipkart product elements found with any selector")
            return products
            
        for el in elements[:max_items]:
            try:
                # Try multiple title selectors
                title = None
                title_selectors = ["a._1fQZEK", "div._4rR01T", "a.IRpwTa", "div.s1Q9rs"]
                for title_sel in title_selectors:
                    title_el = await el.query_selector(title_sel)
                    if title_el:
                        title = (await title_el.inner_text()).strip()
                        if title:
                            break
                
                if not title:
                    continue
                    
                # Price extraction with multiple selectors
                price_raw = None
                price_selectors = [
                    "div._30jeq3",
                    "div._25b18c",
                    "div._1_WHN1",
                    "div._3I9_wc"
                ]
                for price_sel in price_selectors:
                    price_el = await el.query_selector(price_sel)
                    if price_el:
                        price_raw = (await price_el.inner_text()).strip()
                        if price_raw:
                            break
                
                price_value = self._parse_price(price_raw) if price_raw else None
                
                # Rating extraction
                rating = None
                rating_selectors = ["div._3LWZlK", "div._1i2dxs", "span._1lRcqv"]
                for rating_sel in rating_selectors:
                    rating_el = await el.query_selector(rating_sel)
                    if rating_el:
                        rating_text = await rating_el.inner_text()
                        rating = self._parse_rating(rating_text)
                        if rating:
                            break
                
                # Reviews count
                reviews_count = None
                reviews_selectors = ["span._2_R_DZ", "span[class*='review']"]
                for reviews_sel in reviews_selectors:
                    reviews_el = await el.query_selector(reviews_sel)
                    if reviews_el:
                        reviews_text = await reviews_el.inner_text()
                        reviews_count = self._parse_reviews_count(reviews_text)
                        if reviews_count:
                            break
                
                # Product URL
                url = None
                link_selectors = ["a._1fQZEK", "a.IRpwTa"]
                for link_sel in link_selectors:
                    link_el = await el.query_selector(link_sel)
                    if link_el:
                        url = await link_el.get_attribute("href")
                        if url and url.startswith("/"):
                            url = "https://www.flipkart.com" + url
                        break
                
                # Extract basic specs from title
                specs = self._extract_specs_from_text(title)
                
                products.append(ExtractedProduct(
                    title=title,
                    price_raw=price_raw,
                    price_value=price_value,
                    rating=rating,
                    url=url,
                    specs=specs,
                    reviews_count=reviews_count
                ))
                
            except Exception as e:
                logger.debug(f"Failed to extract product data: {e}")
                continue
                
        logger.info(f"Successfully extracted {len(products)} Flipkart products")
        return products

    async def _extract_products_generic_detailed(self, domain: str, max_items: int = 10) -> List[ExtractedProduct]:
        """Extract products from other sites with available detail"""
        products = []
        conf = self.site_configs.get(domain, {})
        
        if not conf:
            return products
            
        # Use generic extraction with enhanced detail gathering
        selector = conf.get("selectors", {}).get("product_card", "")
        if not selector:
            return products
            
        try:
            page = self.runner.page
            await page.wait_for_selector(selector, timeout=7000)
            cards = await page.query_selector_all(selector)
            
            for card in cards[:max_items]:
                try:
                    title = await self._safe_inner_text(card, conf.get("selectors", {}).get("product_title", ""))
                    if not title:
                        continue
                        
                    price_raw = await self._safe_inner_text(card, conf.get("selectors", {}).get("product_price", ""))
                    rating_txt = await self._safe_inner_text(card, conf.get("selectors", {}).get("product_rating", ""))
                    
                    price_val = self._parse_price(price_raw) if price_raw else None
                    rating_val = self._parse_rating(rating_txt) if rating_txt else None
                    
                    products.append(ExtractedProduct(
                        title=title.strip(),
                        price_raw=price_raw,
                        price_value=price_val,
                        rating=rating_val,
                        specs=self._extract_specs_from_text(title)
                    ))
                    
                except Exception:
                    continue
                    
        except Exception:
            pass
            
        return products

    async def _intelligent_pagination(self, domain: str, max_pages: int = 3) -> List[ExtractedProduct]:
        """Intelligent pagination with quality assessment"""
        collected = []
        
        for page_num in range(2, max_pages + 1):
            try:
                # Try to navigate to next page
                next_clicked = False
                
                # Try common next page patterns
                next_selectors = [
                    "a[aria-label='Go to next page']",
                    "a:has-text('Next')",
                    "a:has-text('→')",
                    ".next-page",
                    "[aria-label*='next']"
                ]
                
                for sel in next_selectors:
                    try:
                        if await self.runner.page.query_selector(sel):
                            await self.runner.page.click(sel)
                            await self.runner.page.wait_for_timeout(2000)
                            next_clicked = True
                            break
                    except:
                        continue
                
                if not next_clicked:
                    break
                
                # Extract products from current page
                page_products = await self._extract_detailed_products(domain, max_items=10)
                
                # Quality check - stop if products are becoming irrelevant
                if len(page_products) < 3:
                    break
                    
                collected.extend(page_products)
                
            except Exception:
                break
                
        return collected

    async def _execute_suggested_actions(self, domain: str, actions: List[Dict], action_log: List[ActionRecord]) -> List[ExtractedProduct]:
        """Execute LLM-suggested actions for improvement"""
        products = []
        
        for action in actions[:3]:  # Limit to 3 suggested actions
            action_type = action.get("action", "")
            
            try:
                if action_type == "refine_search":
                    query = action.get("text", "")
                    if query:
                        search_result = await self.runner.search_site(domain, query)
                        if search_result.get("success"):
                            refined_products = await self._extract_detailed_products(domain, max_items=8)
                            products.extend(refined_products)
                            
                elif action_type == "apply_filters":
                    # Apply specific filters mentioned in action
                    await self._apply_intelligent_filters(domain, action.get("text", ""), action_log)
                    
                elif action_type == "sort":
                    sort_type = action.get("meta", {}).get("sort_by", "relevance")
                    await self._apply_sorting(domain, sort_type)
                    
                action_log.append(ActionRecord(
                    step=len(action_log)+1, type=f"llm_suggested_{action_type}",
                    input=action,
                    observation={"products_found": len(products)},
                    status="ok"
                ))
                    
            except Exception as e:
                action_log.append(ActionRecord(
                    step=len(action_log)+1, type=f"llm_suggested_{action_type}",
                    input=action,
                    observation={"error": str(e)},
                    status="failed"
                ))
                
        return products

    async def _apply_sorting(self, domain: str, sort_type: str):
        """Apply sorting based on type"""
        try:
            if domain == "amazon.in":
                sort_dropdown = "#s-result-sort-select"
                if await self.runner.page.query_selector(sort_dropdown):
                    await self.runner.page.click(sort_dropdown)
                    await self.runner.page.wait_for_timeout(500)
                    
                    if sort_type == "price_low_to_high":
                        await self.runner.page.click("option:has-text('Price: Low to High')")
                    elif sort_type == "rating":
                        await self.runner.page.click("option:has-text('Customer Review')")
                        
        except Exception as e:
            logger.warning(f"Sorting failed: {e}")

    def _filter_products_by_requirements(
        self, 
        products: List[ExtractedProduct], 
        intent: Dict[str, Any]
    ) -> List[ExtractedProduct]:
        """
        Filter products to ONLY include those that meet must-have requirements.
        Products missing required specs (like RTX 4060) are REJECTED.
        """
        if not products:
            return []
        
        requirements = intent.get("requirements", {})
        product_info = intent.get("product", {})
        budget = intent.get("budget", {})
        
        # Get must-have keywords and exact specs
        must_have_keywords = requirements.get("must_have_keywords", [])
        exact_specs = product_info.get("exact_specs", [])
        reject_if_missing = requirements.get("reject_if_missing", [])
        
        # Combine all required keywords
        required_keywords = []
        for kw in must_have_keywords + exact_specs + reject_if_missing:
            if kw:
                required_keywords.append(kw.lower())
        
        # Budget constraints
        max_budget = budget.get("max")
        min_acceptable = max_budget * 0.7 if max_budget else None  # Reject products below 70% of budget
        
        filtered = []
        for product in products:
            title_lower = product.title.lower() if product.title else ""
            
            # Check if product meets required keywords
            meets_requirements = True
            missing_keywords = []
            
            for keyword in required_keywords:
                # Check for exact match or close match
                keyword_parts = keyword.split()
                if len(keyword_parts) > 1:
                    # Multi-word keyword (like "RTX 4060") - all parts must be present
                    if not all(part.lower() in title_lower for part in keyword_parts):
                        meets_requirements = False
                        missing_keywords.append(keyword)
                else:
                    # Single word keyword
                    if keyword not in title_lower:
                        meets_requirements = False
                        missing_keywords.append(keyword)
            
            # Check budget constraints
            if product.price_value:
                if max_budget and product.price_value > max_budget:
                    logger.debug(f"Rejecting {product.title[:50]}: over budget ({product.price_value} > {max_budget})")
                    continue
                if min_acceptable and product.price_value < min_acceptable:
                    logger.debug(f"Deprioritizing {product.title[:50]}: under-utilizing budget ({product.price_value} < {min_acceptable})")
                    # Don't reject, but mark as low priority
                    product.score = -0.5 if not product.score else product.score - 0.5
            
            if meets_requirements:
                filtered.append(product)
                logger.debug(f"✓ Product meets requirements: {product.title[:50]}")
            else:
                logger.debug(f"✗ Rejecting {product.title[:50]}: missing {missing_keywords}")
        
        # If no products meet strict requirements, return top products with warning
        if not filtered and products:
            logger.warning(f"No products meet strict requirements {required_keywords}. Returning best available.")
            # Sort by how many keywords they match
            def keyword_match_score(p):
                title_lower = p.title.lower() if p.title else ""
                matches = sum(1 for kw in required_keywords if kw in title_lower)
                return matches
            
            products_sorted = sorted(products, key=keyword_match_score, reverse=True)
            return products_sorted[:5]  # Return top 5 closest matches
        
        return filtered

    def _intelligent_product_selection(
        self, 
        products: List[ExtractedProduct], 
        command: str, 
        comparison_result: Optional[Dict[str, Any]] = None,
        intent: Optional[Dict[str, Any]] = None
    ) -> Optional[ExtractedProduct]:
        """Enhanced product selection with strict requirement enforcement"""
        if not products:
            return None
        
        # First, filter products by must-have requirements
        if intent:
            products = self._filter_products_by_requirements(products, intent)
            if not products:
                logger.warning("No products meet requirements after filtering")
                return None
        
        # If we have LLM comparison, prefer its recommendation (but only if it passes filters)
        if comparison_result and comparison_result.get("winner"):
            best_match_title = comparison_result["winner"].get("title", "")
            for product in products:
                if best_match_title.lower() in product.title.lower() or product.title.lower() in best_match_title.lower():
                    logger.info(f"Selected product based on LLM comparison: {product.title}")
                    product.score = 1.0
                    return product
            
        # Fallback to intelligent scoring
        budget = self._extract_budget(command)
        max_budget = budget.get("max") if budget else None
        
        for product in products:
            score = 0.0
            
            # Rating component (40% weight)
            if product.rating:
                score += (product.rating / 5.0) * 0.4
                
            # Price component (30% weight) - intelligent budget targeting
            if product.price_value:
                budget = self._extract_budget(command)
                if budget and budget.get("max"):
                    max_budget = budget["max"]
                    if product.price_value <= max_budget:
                        # For "under X" queries, prioritize products near the budget limit (80-100% of budget)
                        price_ratio = product.price_value / max_budget
                        if price_ratio >= 0.8:  # 80-100% of budget gets highest score
                            score += 0.3  # Full points for optimal budget utilization
                        elif price_ratio >= 0.6:  # 60-80% gets good score
                            score += 0.25
                        elif price_ratio >= 0.4:  # 40-60% gets moderate score
                            score += 0.15
                        else:  # Below 40% gets minimal points (way too cheap might be low quality)
                            score += 0.05
                    else:
                        # Penalize over-budget products heavily
                        score -= 0.3
                else:
                    # No budget specified, prefer reasonable mid-range prices
                    if product.price_value > 100000:  # Very expensive
                        score += 0.1
                    elif product.price_value > 10000:  # Mid-range
                        score += 0.2
                    else:  # Budget options
                        score += 0.15
                    
            # Reviews count component (20% weight)
            if product.reviews_count:
                # Logarithmic scale for reviews count
                score += min(math.log10(product.reviews_count) / 4, 1.0) * 0.2
                
            # Specs relevance (10% weight)
            if product.specs and command:
                spec_relevance = self._calculate_spec_relevance(product.specs, command)
                score += spec_relevance * 0.1
                
            product.score = score
            
        # Sort by score and return best
        products.sort(key=lambda x: x.score or 0, reverse=True)
        return products[0]

    def _calculate_spec_relevance(self, specs: Dict[str, Any], command: str) -> float:
        """Calculate how well specs match the command"""
        relevance = 0.0
        command_lower = command.lower()
        
        for key, value in specs.items():
            if isinstance(value, str):
                value_lower = value.lower()
                # Check for keyword matches
                if any(keyword in value_lower for keyword in ["gb", "mp", "ghz", "mah"]):
                    if any(cmd_word in value_lower for cmd_word in command_lower.split()):
                        relevance += 0.2
                        
        return min(relevance, 1.0)

    def _extract_specs_from_text(self, text: str) -> Dict[str, Any]:
        """Extract basic specs from product title/description"""
        specs = {}
        
        # RAM extraction
        ram_match = re.search(r'(\d+)\s*GB\s*(RAM|Memory)', text, re.I)
        if ram_match:
            specs["ram"] = f"{ram_match.group(1)}GB"
            
        # Storage extraction
        storage_match = re.search(r'(\d+)\s*GB\s*(Storage|ROM)', text, re.I)
        if storage_match:
            specs["storage"] = f"{storage_match.group(1)}GB"
            
        # Camera extraction
        camera_match = re.search(r'(\d+)\s*MP', text, re.I)
        if camera_match:
            specs["camera"] = f"{camera_match.group(1)}MP"
            
        # Battery extraction
        battery_match = re.search(r'(\d+)\s*mAh', text, re.I)
        if battery_match:
            specs["battery"] = f"{battery_match.group(1)}mAh"
            
        return specs

    def _parse_reviews_count(self, text: str) -> Optional[int]:
        """Parse reviews count from text"""
        if not text:
            return None
            
        # Remove commas and extract number
        cleaned = re.sub(r'[^\d]', '', text)
        if cleaned:
            try:
                return int(cleaned)
            except ValueError:
                pass
                
        return None

    def _heuristic_site_selection(self, command: str) -> List[str]:
        """Fallback heuristic site selection"""
        command_lower = command.lower()
        
        if any(word in command_lower for word in ["grocery", "groceries", "food", "restock"]):
            return ["blinkit.com"]
            
        if any(word in command_lower for word in ["merch", "merchandise", "tshirt", "hoodie", "naruto", "anime"]):
            return ["thesouledstore.com", "bewakoof.com"]
            
        if "amazon" in command_lower:
            return ["amazon.in"]
            
        return ["amazon.in", "flipkart.com"]

    def _create_fallback_plan(self, command: str) -> List[Dict[str, Any]]:
        """Create a basic fallback plan"""
        search_terms = self._extract_search_terms(command)
        
        return [
            {"action": "search", "text": search_terms},
            {"action": "wait", "meta": {"timeout": 3000}},
            {"action": "extract", "meta": {"max_items": 10}}
        ]

    def _extract_search_terms(self, command: str) -> str:
        """Extract core search terms from command"""
        # Remove common words but preserve key product terms
        cleaned = re.sub(r"\b(find|show|get|best|on|amazon|flipkart)\b", "", command, flags=re.I)
        cleaned = re.sub(r"\bunder\s*\d+k?\b", "", cleaned, flags=re.I)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        
        # Ensure we have substantial search terms
        if len(cleaned) < 3:
            # Fallback to original command without site names
            cleaned = re.sub(r"\b(amazon|flipkart|blinkit|thesouledstore|bewakoof)\b", "", command, flags=re.I)
            cleaned = re.sub(r"\s+", " ", cleaned).strip()
        
        return cleaned or command

    def _extract_domain(self, url: str) -> str:
        """Extract domain from URL (e.g., 'https://www.amazon.in/dp/...' -> 'amazon.in')"""
        if not url:
            return ""
        try:
            from urllib.parse import urlparse
            parsed = urlparse(url)
            domain = parsed.netloc or parsed.path.split('/')[0]
            # Remove www. prefix
            if domain.startswith("www."):
                domain = domain[4:]
            return domain
        except Exception:
            return ""

    def _extract_budget(self, command: str) -> Optional[Dict[str, Any]]:
        """Extract budget from command"""
        m = re.search(r"under\s*(\d+)(k)?", command.lower())
        if m:
            value = float(m.group(1)) * (1000 if m.group(2) else 1)
            return {"max": value, "currency": "INR"}
        return None

    def _parse_price(self, price_raw: str) -> Optional[float]:
        """Parse price from raw text"""
        if not price_raw:
            return None
        digits = re.sub(r"[^0-9.]", "", price_raw)
        if not digits:
            return None
        try:
            return float(digits)
        except Exception:
            return None

    def _parse_rating(self, txt: str) -> Optional[float]:
        """Parse rating from text"""
        m = re.search(r"(\d+\.\d+|\d+)", txt or "")
        if m:
            try:
                return float(m.group(1))
            except Exception:
                return None
        return None

    async def _safe_inner_text(self, element, selector: str) -> Optional[str]:
        """Safely get inner text from element"""
        if not selector:
            return None
        try:
            sub = await element.query_selector(selector)
            if not sub:
                return None
            txt = await sub.inner_text()
            return txt.strip() if txt else None
        except Exception:
            return None

    def _product_to_dict(self, product: ExtractedProduct) -> Dict[str, Any]:
        """Convert product to dictionary"""
        return {
            "title": product.title,
            "price_raw": product.price_raw,
            "price_value": product.price_value,
            "rating": product.rating,
            "url": product.url,
            "score": product.score,
            "specs": product.specs,
            "reviews_count": product.reviews_count
        }

    def _record_to_dict(self, r: ActionRecord) -> Dict[str, Any]:
        """Convert action record to dictionary"""
        return {
            "step": r.step,
            "type": r.type,
            "status": r.status,
            "input": r.input,
            "observation": r.observation,
            "error": r.error,
            "llm_reasoning": r.llm_reasoning
        }
