"""
Dynamic Action Executor - LLM-driven element discovery and action execution

This module enables truly dynamic interaction with any e-commerce site by using
LLM to discover, understand, and interact with page elements without hardcoded selectors.
"""

import asyncio
import json
import re
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from ..utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class PageElement:
    """Represents a discovered page element"""
    element_type: str  # filter, sort, button, input, link
    name: str
    selector: str
    action: str  # click, fill, select
    value: Optional[str] = None
    confidence: float = 1.0


@dataclass
class ActionResult:
    """Result of an action execution"""
    success: bool
    action_type: str
    element: Optional[PageElement] = None
    message: str = ""
    before_state: Dict[str, Any] = field(default_factory=dict)
    after_state: Dict[str, Any] = field(default_factory=dict)


class DynamicActionExecutor:
    """
    Dynamically discovers and interacts with page elements using LLM guidance.
    No hardcoded selectors - adapts to any e-commerce site structure.
    """
    
    def __init__(self, llm_client, playwright_runner):
        self.llm = llm_client
        self.runner = playwright_runner
        self.discovered_elements: Dict[str, List[PageElement]] = {}
        self.action_history: List[ActionResult] = []
    
    async def discover_page_elements(self, page_type: str = "search_results") -> Dict[str, List[PageElement]]:
        """
        Dynamically discover interactive elements on the current page.
        Uses LLM to understand page structure and identify actionable elements.
        """
        if not self.runner.page:
            return {}
        
        try:
            # Get page content for analysis
            html_content = await self.runner.page.content()
            current_url = self.runner.page.url
            
            # Truncate HTML for LLM
            truncated_html = html_content[:12000] if len(html_content) > 12000 else html_content
            
            if not self.llm:
                return self._fallback_element_discovery(truncated_html)
            
            prompt = f"""
            Analyze this e-commerce page HTML and discover ALL interactive elements.
            
            Page URL: {current_url}
            Page Type: {page_type}
            
            HTML Content:
            {truncated_html}
            
            DISCOVER these element types:
            
            1. FILTERS (CRITICAL):
               - Look for SPECIFIC filters mentioned in user intent (e.g., "Hoodie", "Winter", "Cotton")
               - Price range filters (min/max inputs, sliders, price brackets)
               - Brand filters (checkboxes, dropdowns)
               - Category filters (links, checkboxes)
               - Rating filters (star-based, dropdown)
               - Feature filters (color, size, specifications)
            
            2. SORT OPTIONS:
               - Sort dropdowns or buttons
               - Sort by price, popularity, rating, newest
            
            3. CART ACTIONS:
               - "Add to Cart" buttons
               - "Buy Now" buttons
               - Quantity selectors
            
            4. WISHLIST ACTIONS:
               - "Add to Wishlist" buttons/icons
               - "Save for Later" buttons
               - Heart icons
            
            5. NAVIGATION:
               - Pagination (next, previous, page numbers)
               - Load more buttons
               - View more links
            
            For each element, provide:
            - The most RELIABLE CSS selector (prefer data-attributes, IDs, unique classes)
            - Alternative selectors as backup
            - The action to perform (click, fill, select)
            
            Return JSON:
            {{
                "filters": {{
                    "category": [
                        {{
                            "name": "Hoodies",
                            "selector": "span:has-text('Hoodies')",
                            "alt_selectors": ["input[value='Hoodies']", "a:has-text('Hoodies')"],
                            "action": "click"
                        }}
                    ],
                    "price": [
                        {{
                            "name": "Price Min",
                            "selector": "input#min-price",
                            "alt_selectors": ["input[name='min']", ".price-min input"],
                            "action": "fill",
                            "input_type": "number"
                        }},
                        {{
                            "name": "Price Max",
                            "selector": "input#max-price",
                            "alt_selectors": ["input[name='max']", ".price-max input"],
                            "action": "fill",
                            "input_type": "number"
                        }},
                        {{
                            "name": "Apply Price",
                            "selector": "button.apply-price",
                            "alt_selectors": ["button:has-text('Go')", ".price-filter button"],
                            "action": "click"
                        }}
                    ],
                    "brand": [
                        {{
                            "name": "Brand Filter - Samsung",
                            "selector": "input[value='Samsung']",
                            "alt_selectors": ["label:has-text('Samsung') input"],
                            "action": "click"
                        }}
                    ],
                    "rating": [
                        {{
                            "name": "4 Stars & Up",
                            "selector": "a[href*='rating=4']",
                            "alt_selectors": ["div:has-text('4★ & above')"],
                            "action": "click"
                        }}
                    ]
                }},
                "sort": [
                    {{
                        "name": "Sort Dropdown",
                        "selector": "select#sort-by",
                        "alt_selectors": ["select[name='sort']", ".sort-dropdown"],
                        "action": "select",
                        "options": [
                            {{"label": "Price Low to High", "value": "price_asc"}},
                            {{"label": "Price High to Low", "value": "price_desc"}},
                            {{"label": "Customer Rating", "value": "rating"}}
                        ]
                    }}
                ],
                "cart": [
                    {{
                        "name": "Add to Cart",
                        "selector": "#add-to-cart-button",
                        "alt_selectors": ["button:has-text('Add to Cart')", ".add-to-cart"],
                        "action": "click"
                    }}
                ],
                "wishlist": [
                    {{
                        "name": "Add to Wishlist",
                        "selector": "button[aria-label*='wishlist']",
                        "alt_selectors": ["button:has-text('Wishlist')", ".heart-icon"],
                        "action": "click"
                    }}
                ],
                "pagination": [
                    {{
                        "name": "Next Page",
                        "selector": "a.next-page",
                        "alt_selectors": ["a:has-text('Next')", "li.next a"],
                        "action": "click"
                    }}
                ]
            }}
            
            IMPORTANT:
            - Use the EXACT selectors you see in the HTML
            - Prefer data-testid, data-*, id attributes for reliability
            - Include text-based selectors as alternatives (:has-text, :text)
            - Return empty arrays [] for categories with no elements found
            """
            
            response = await self._call_llm_async(prompt)
            elements = json.loads(response)
            
            # Convert to PageElement objects
            self.discovered_elements = self._parse_discovered_elements(elements)
            
            logger.info(f"Discovered elements: {sum(len(v) for v in self.discovered_elements.values())} total")
            for category, items in self.discovered_elements.items():
                if items:
                    logger.info(f"  - {category}: {len(items)} elements")
            
            return self.discovered_elements
            
        except Exception as e:
            logger.warning(f"Element discovery failed: {e}")
            return self._fallback_element_discovery(html_content)
    
    def _parse_discovered_elements(self, raw_elements: Dict) -> Dict[str, List[PageElement]]:
        """Parse raw LLM response into PageElement objects"""
        result = {}
        
        for category, items in raw_elements.items():
            result[category] = []
            
            if isinstance(items, list):
                for item in items:
                    if isinstance(item, dict):
                        element = PageElement(
                            element_type=category,
                            name=item.get("name", "Unknown"),
                            selector=item.get("selector", ""),
                            action=item.get("action", "click"),
                            value=item.get("value")
                        )
                        # Store alternative selectors
                        element.alt_selectors = item.get("alt_selectors", [])
                        element.options = item.get("options", [])
                        result[category].append(element)
            elif isinstance(items, dict):
                # Nested structure like filters.price, filters.brand
                for sub_category, sub_items in items.items():
                    if isinstance(sub_items, list):
                        for item in sub_items:
                            if isinstance(item, dict):
                                element = PageElement(
                                    element_type=f"{category}.{sub_category}",
                                    name=item.get("name", "Unknown"),
                                    selector=item.get("selector", ""),
                                    action=item.get("action", "click"),
                                    value=item.get("value")
                                )
                                element.alt_selectors = item.get("alt_selectors", [])
                                element.options = item.get("options", [])
                                
                                # Organize into appropriate category
                                key = f"{category}"
                                if key not in result:
                                    result[key] = []
                                result[key].append(element)
        
        return result
    
    async def apply_filter(
        self, 
        filter_type: str, 
        value: Any,
        intent: Dict[str, Any] = None
    ) -> ActionResult:
        """
        Apply a filter dynamically based on discovered elements.
        
        Args:
            filter_type: Type of filter (price, brand, rating, etc.)
            value: Value to apply (e.g., {"min": 50000, "max": 100000} for price)
            intent: User intent for smart filtering
        """
        if not self.runner.page:
            return ActionResult(success=False, action_type="filter", message="No page available")
        
        try:
            # Re-discover elements if needed
            if not self.discovered_elements:
                await self.discover_page_elements()
            
            # Find relevant filter elements
            filter_elements = self.discovered_elements.get("filters", [])
            
            if filter_type == "price" and isinstance(value, dict):
                return await self._apply_price_filter(filter_elements, value)
            elif filter_type == "brand" and isinstance(value, str):
                return await self._apply_brand_filter(filter_elements, value)
            elif filter_type == "rating" and isinstance(value, (int, float)):
                return await self._apply_rating_filter(filter_elements, value)
            elif filter_type == "category" and isinstance(value, str):
                return await self._apply_category_filter(filter_elements, value)
            else:
                # Generic filter application using LLM
                return await self._apply_generic_filter(filter_type, value, intent)
                
        except Exception as e:
            logger.error(f"Filter application failed: {e}")
            return ActionResult(success=False, action_type="filter", message=str(e))
    
    async def _apply_price_filter(self, elements: List[PageElement], value: Dict) -> ActionResult:
        """Apply price filter with min/max values"""
        try:
            min_price = value.get("min")
            max_price = value.get("max")
            
            # Find price input elements
            min_element = None
            max_element = None
            apply_button = None
            
            for el in elements:
                name_lower = el.name.lower()
                if "min" in name_lower or "from" in name_lower:
                    min_element = el
                elif "max" in name_lower or "to" in name_lower:
                    max_element = el
                elif "apply" in name_lower or "go" in name_lower:
                    apply_button = el
            
            # Apply min price
            if min_element and min_price:
                success = await self._try_action(min_element, str(int(min_price)))
                if not success:
                    logger.warning(f"Failed to set min price using {min_element.selector}")
            
            # Apply max price
            if max_element and max_price:
                success = await self._try_action(max_element, str(int(max_price)))
                if not success:
                    logger.warning(f"Failed to set max price using {max_element.selector}")
            
            # Click apply button
            if apply_button:
                await asyncio.sleep(0.5)
                await self._try_action(apply_button)
                await asyncio.sleep(2)  # Wait for results to load
            
            return ActionResult(
                success=True,
                action_type="price_filter",
                message=f"Applied price filter: {min_price} - {max_price}"
            )
            
        except Exception as e:
            return ActionResult(success=False, action_type="price_filter", message=str(e))
    
    async def _apply_brand_filter(self, elements: List[PageElement], brand: str) -> ActionResult:
        """Apply brand filter by clicking brand checkbox/link"""
        try:
            brand_lower = brand.lower()
            
            for el in elements:
                if brand_lower in el.name.lower():
                    success = await self._try_action(el)
                    if success:
                        await asyncio.sleep(2)
                        return ActionResult(
                            success=True,
                            action_type="brand_filter",
                            element=el,
                            message=f"Applied brand filter: {brand}"
                        )
            
            # If no pre-discovered element, try dynamic discovery
            brand_selector = f"input[value*='{brand}' i], label:has-text('{brand}'), a:has-text('{brand}')"
            try:
                element = await self.runner.page.wait_for_selector(brand_selector, timeout=3000)
                if element:
                    await element.click()
                    await asyncio.sleep(2)
                    return ActionResult(
                        success=True,
                        action_type="brand_filter",
                        message=f"Applied brand filter (dynamic): {brand}"
                    )
            except:
                pass
            
            return ActionResult(success=False, action_type="brand_filter", message=f"Brand filter not found: {brand}")
            
        except Exception as e:
            return ActionResult(success=False, action_type="brand_filter", message=str(e))
    
    async def _apply_rating_filter(self, elements: List[PageElement], min_rating: float) -> ActionResult:
        """Apply rating filter"""
        try:
            rating_int = int(min_rating)
            
            for el in elements:
                if f"{rating_int}" in el.name or f"{rating_int}★" in el.name:
                    success = await self._try_action(el)
                    if success:
                        await asyncio.sleep(2)
                        return ActionResult(
                            success=True,
                            action_type="rating_filter",
                            element=el,
                            message=f"Applied rating filter: {rating_int}+ stars"
                        )
            
            # Dynamic discovery for rating filter
            rating_selectors = [
                f"a[href*='rating={rating_int}']",
                f"div:has-text('{rating_int}★')",
                f"span:has-text('{rating_int} & above')"
            ]
            
            for selector in rating_selectors:
                try:
                    element = await self.runner.page.wait_for_selector(selector, timeout=2000)
                    if element:
                        await element.click()
                        await asyncio.sleep(2)
                        return ActionResult(
                            success=True,
                            action_type="rating_filter",
                            message=f"Applied rating filter (dynamic): {rating_int}+ stars"
                        )
                except:
                    continue
            
            return ActionResult(success=False, action_type="rating_filter", message=f"Rating filter not found: {rating_int}+")
            
        except Exception as e:
            return ActionResult(success=False, action_type="rating_filter", message=str(e))
    
    async def _apply_category_filter(self, elements: List[PageElement], category: str) -> ActionResult:
        """
        Apply category/type filter by clicking checkbox/link.
        Used for clothing types like "Hoodies", "T-shirts", etc.
        """
        try:
            category_lower = category.lower()
            
            # First try discovered elements
            for el in elements:
                if category_lower in el.name.lower():
                    success = await self._try_action(el)
                    if success:
                        await asyncio.sleep(2)
                        return ActionResult(
                            success=True,
                            action_type="category_filter",
                            element=el,
                            message=f"Applied category filter: {category}"
                        )
            
            # Dynamic discovery - comprehensive selectors for category filters
            category_selectors = [
                # Checkbox inputs
                f"input[type='checkbox'][value*='{category}' i]",
                f"input[type='checkbox'][id*='{category}' i]",
                f"input[type='checkbox'][name*='{category}' i]",
                # Labels that contain the category name
                f"label:has-text('{category}')",
                f"label span:has-text('{category}')",
                # Links
                f"a:has-text('{category}')",
                # Spans that might be clickable
                f"span:has-text('{category}')",
                # Divs with filter items
                f"div[data-filter] >> text='{category}'",
                # Amazon-specific
                f"li:has-text('{category}') a",
                f"li:has-text('{category}') input",
                f"span.a-checkbox label:has-text('{category}')",
            ]
            
            for selector in category_selectors:
                try:
                    element = await self.runner.page.wait_for_selector(selector, timeout=2000)
                    if element:
                        await element.click()
                        await asyncio.sleep(2)
                        return ActionResult(
                            success=True,
                            action_type="category_filter",
                            message=f"Applied category filter (dynamic): {category}"
                        )
                except:
                    continue
            
            return ActionResult(
                success=False, 
                action_type="category_filter", 
                message=f"Category filter not found: {category}"
            )
            
        except Exception as e:
            return ActionResult(success=False, action_type="category_filter", message=str(e))
    
    async def _apply_generic_filter(
        self, 
        filter_type: str, 
        value: Any, 
        intent: Dict[str, Any]
    ) -> ActionResult:
        """Use LLM to apply a generic filter based on page state"""
        if not self.llm:
            return ActionResult(success=False, action_type=filter_type, message="No LLM available")
        
        try:
            html_content = await self.runner.page.content()
            truncated_html = html_content[:8000]
            
            prompt = f"""
            I need to apply a "{filter_type}" filter with value "{value}" on this page.
            
            HTML: {truncated_html}
            
            User Intent: {json.dumps(intent) if intent else "Not specified"}
            
            Find the EXACT CSS selector to apply this filter and specify the action.
            
            Return JSON:
            {{
                "found": true/false,
                "selector": "CSS selector",
                "action": "click" or "fill" or "select",
                "value_to_enter": "value if action is fill/select",
                "additional_steps": [
                    {{"selector": "...", "action": "click"}}
                ]
            }}
            """
            
            response = await self._call_llm_async(prompt)
            action_data = json.loads(response)
            
            if not action_data.get("found"):
                return ActionResult(success=False, action_type=filter_type, message="Filter not found by LLM")
            
            # Execute the action
            selector = action_data["selector"]
            action = action_data["action"]
            
            element = await self.runner.page.wait_for_selector(selector, timeout=5000)
            if not element:
                return ActionResult(success=False, action_type=filter_type, message=f"Element not found: {selector}")
            
            if action == "click":
                await element.click()
            elif action == "fill":
                await element.fill(str(action_data.get("value_to_enter", value)))
            elif action == "select":
                await element.select_option(value=str(action_data.get("value_to_enter", value)))
            
            # Execute additional steps
            for step in action_data.get("additional_steps", []):
                step_el = await self.runner.page.wait_for_selector(step["selector"], timeout=3000)
                if step_el:
                    await step_el.click()
                    await asyncio.sleep(1)
            
            await asyncio.sleep(2)
            return ActionResult(success=True, action_type=filter_type, message=f"Applied {filter_type} filter")
            
        except Exception as e:
            return ActionResult(success=False, action_type=filter_type, message=str(e))
    
    async def apply_sort(self, sort_by: str) -> ActionResult:
        """
        Apply sorting to search results.
        
        Args:
            sort_by: Sort option (price_low_high, price_high_low, rating, popularity, newest)
        """
        if not self.runner.page:
            return ActionResult(success=False, action_type="sort", message="No page available")
        
        try:
            # Re-discover if needed
            if not self.discovered_elements:
                await self.discover_page_elements()
            
            sort_elements = self.discovered_elements.get("sort", [])
            
            # Map common sort names
            sort_map = {
                "price_low_high": ["price: low to high", "price low", "low to high", "price (low)"],
                "price_high_low": ["price: high to low", "price high", "high to low", "price (high)"],
                "rating": ["customer rating", "avg. customer review", "rating", "top rated"],
                "popularity": ["popularity", "featured", "best selling", "most popular"],
                "newest": ["newest", "new arrivals", "newest first", "latest"]
            }
            
            target_texts = sort_map.get(sort_by, [sort_by])
            
            # Try to find and click sort option
            for el in sort_elements:
                el_name_lower = el.name.lower()
                
                if any(text in el_name_lower for text in target_texts):
                    success = await self._try_action(el)
                    if success:
                        await asyncio.sleep(2)
                        return ActionResult(
                            success=True,
                            action_type="sort",
                            element=el,
                            message=f"Applied sort: {sort_by}"
                        )
                
                # For dropdown selects, try options
                if hasattr(el, 'options') and el.options:
                    for option in el.options:
                        option_label = option.get("label", "").lower()
                        if any(text in option_label for text in target_texts):
                            # First click dropdown to open
                            await self._try_action(el)
                            await asyncio.sleep(0.5)
                            
                            # Then select option
                            option_value = option.get("value")
                            if option_value:
                                try:
                                    await self.runner.page.select_option(el.selector, value=option_value)
                                    await asyncio.sleep(2)
                                    return ActionResult(
                                        success=True,
                                        action_type="sort",
                                        message=f"Applied sort (dropdown): {sort_by}"
                                    )
                                except:
                                    pass
            
            # Dynamic fallback - search for sort controls
            sort_selectors = [
                f"select[name*='sort'] option:has-text('{target_texts[0]}')",
                f"a:has-text('{target_texts[0]}')",
                f"button:has-text('{target_texts[0]}')"
            ]
            
            for selector in sort_selectors:
                try:
                    element = await self.runner.page.wait_for_selector(selector, timeout=3000)
                    if element:
                        await element.click()
                        await asyncio.sleep(2)
                        return ActionResult(
                            success=True,
                            action_type="sort",
                            message=f"Applied sort (dynamic): {sort_by}"
                        )
                except:
                    continue
            
            return ActionResult(success=False, action_type="sort", message=f"Sort option not found: {sort_by}")
            
        except Exception as e:
            return ActionResult(success=False, action_type="sort", message=str(e))
    
    async def add_to_cart(self, product_url: Optional[str] = None) -> ActionResult:
        """
        Add current or specified product to cart.
        Detects if login is required and communicates that.
        """
        if not self.runner.page:
            return ActionResult(success=False, action_type="add_to_cart", message="No page available")
        
        try:
            # Navigate to product if URL provided
            if product_url:
                await self.runner.open_url(product_url)
                await asyncio.sleep(3)
            
            # Check if we landed on a login/signin page
            current_url = self.runner.page.url
            page_content = await self.runner.page.content()
            
            if "signin" in current_url.lower() or "login" in current_url.lower():
                return ActionResult(
                    success=False, 
                    action_type="add_to_cart", 
                    message="Sign in required - please login first"
                )
            
            # Check for error pages
            if "looking for something" in page_content.lower() or "page not found" in page_content.lower():
                return ActionResult(
                    success=False, 
                    action_type="add_to_cart", 
                    message="Product page not found - URL may be invalid"
                )
            
            # Discover elements on product page
            await self.discover_page_elements(page_type="product_detail")
            
            cart_elements = self.discovered_elements.get("cart", [])
            
            # Try discovered cart buttons
            for el in cart_elements:
                if "add" in el.name.lower() or "cart" in el.name.lower():
                    success = await self._try_action(el)
                    if success:
                        await asyncio.sleep(2)
                        
                        # Check if we got redirected to login
                        new_url = self.runner.page.url
                        if "signin" in new_url.lower() or "login" in new_url.lower():
                            return ActionResult(
                                success=False, 
                                action_type="add_to_cart", 
                                message="Sign in required - login prompted after clicking add to cart"
                            )
                        
                        return ActionResult(
                            success=True,
                            action_type="add_to_cart",
                            element=el,
                            message="Added to cart successfully"
                        )
            
            # Dynamic cart button discovery
            cart_selectors = [
                "#add-to-cart-button",
                "#add-to-cart",
                "button:has-text('Add to Cart')",
                "button:has-text('Add to Basket')",
                "input[value='Add to Cart']",
                "button[data-testid='add-to-cart']",
                ".add-to-cart",
                "button[name='add-to-cart']",
                "[aria-label*='Add to cart']",
                "[aria-label*='Add to Cart']"
            ]
            
            for selector in cart_selectors:
                try:
                    element = await self.runner.page.wait_for_selector(selector, timeout=3000)
                    if element:
                        await element.click()
                        await asyncio.sleep(2)
                        
                        # Check if we got redirected to login
                        new_url = self.runner.page.url
                        if "signin" in new_url.lower() or "login" in new_url.lower():
                            return ActionResult(
                                success=False, 
                                action_type="add_to_cart", 
                                message="Sign in required - login prompted after clicking add to cart"
                            )
                        
                        return ActionResult(
                            success=True,
                            action_type="add_to_cart",
                            message=f"Added to cart using: {selector}"
                        )
                except:
                    continue
            
            return ActionResult(success=False, action_type="add_to_cart", message="Add to cart button not found")
            
        except Exception as e:
            return ActionResult(success=False, action_type="add_to_cart", message=str(e))
    
    async def add_to_wishlist(self, product_url: Optional[str] = None) -> ActionResult:
        """
        Add current or specified product to wishlist.
        IMPORTANT: Must be on product detail page, not search results.
        """
        if not self.runner.page:
            return ActionResult(success=False, action_type="add_to_wishlist", message="No page available")
        
        try:
            # Navigate to product if URL provided
            if product_url:
                logger.info(f"Navigating to product page for wishlist: {product_url}")
                await self.runner.open_url(product_url)
                await asyncio.sleep(3)
                
                # Wait for product page to fully load
                try:
                    await self.runner.page.wait_for_load_state("networkidle", timeout=10000)
                except:
                    pass
            
            current_url = self.runner.page.url
            logger.info(f"On page: {current_url}")
            
            # Determine site-specific wishlist selectors
            domain = self._extract_domain_from_url(current_url)
            
            # Amazon-specific wishlist selectors (IMPORTANT: different from other sites)
            if "amazon" in domain:
                amazon_wishlist_selectors = [
                    # Primary Amazon wishlist button on product page
                    "#add-to-wishlist-button",
                    "#add-to-wishlist-button-submit",
                    "input[name='submit.add-to-registry.wishlist']",
                    "#wishListMainButton",
                    # "Add to List" button (Amazon's newer UI)
                    "#add-to-wishlist-button-group button",
                    "span#wishListMainButton",
                    # Dropdown trigger for "Add to List"
                    "#add-to-wishlist-button-group",
                    # Heart icon
                    "[data-feature-id='wishListMainButton']",
                    "a[title*='Add to List']",
                    "a[title*='Add to Wish List']",
                    # Alternative selectors
                    "input[aria-labelledby*='wishlist']",
                    "#addToWishlist",
                    "span:has-text('Add to Wish List')",
                    "span:has-text('Add to List')",
                ]
                
                for selector in amazon_wishlist_selectors:
                    try:
                        logger.debug(f"Trying Amazon wishlist selector: {selector}")
                        element = await self.runner.page.wait_for_selector(selector, timeout=2000)
                        if element:
                            # Check if visible
                            is_visible = await element.is_visible()
                            if is_visible:
                                await element.click()
                                await asyncio.sleep(2)
                                
                                # Check for success indicators
                                page_text = await self.runner.page.inner_text("body")
                                if any(ind in page_text.lower() for ind in ["added to", "list", "wishlist", "saved"]):
                                    logger.info(f"✅ Added to Amazon wishlist using: {selector}")
                                    return ActionResult(
                                        success=True,
                                        action_type="add_to_wishlist",
                                        message=f"Added to wishlist using: {selector}"
                                    )
                    except Exception as e:
                        logger.debug(f"Amazon selector {selector} failed: {e}")
                        continue
                
                # If button not found, try to scroll down to find it
                logger.info("Scrolling to find wishlist button...")
                await self.runner.page.evaluate("window.scrollBy(0, 300)")
                await asyncio.sleep(1)
                
                for selector in amazon_wishlist_selectors[:5]:
                    try:
                        element = await self.runner.page.query_selector(selector)
                        if element:
                            await element.scroll_into_view_if_needed()
                            await element.click()
                            await asyncio.sleep(2)
                            return ActionResult(
                                success=True,
                                action_type="add_to_wishlist",
                                message=f"Added to wishlist after scroll using: {selector}"
                            )
                    except:
                        continue
            
            # Discover elements on product page (for non-Amazon sites)
            await self.discover_page_elements(page_type="product_detail")
            
            wishlist_elements = self.discovered_elements.get("wishlist", [])
            
            # Try discovered wishlist buttons
            for el in wishlist_elements:
                success = await self._try_action(el)
                if success:
                    await asyncio.sleep(2)
                    return ActionResult(
                        success=True,
                        action_type="add_to_wishlist",
                        element=el,
                        message="Added to wishlist successfully"
                    )
            
            # Generic wishlist discovery
            wishlist_selectors = [
                "#add-to-wishlist-button",
                "button:has-text('Add to Wishlist')",
                "button:has-text('Wishlist')",
                "button[aria-label*='wishlist']",
                "button[aria-label*='Wishlist']",
                "[data-testid='wishlist']",
                ".wishlist-button",
                ".heart-icon",
                "a:has-text('Save for later')",
                "button:has-text('Save')",
                ".save-for-later",
            ]
            
            for selector in wishlist_selectors:
                try:
                    element = await self.runner.page.wait_for_selector(selector, timeout=2000)
                    if element:
                        await element.click()
                        await asyncio.sleep(2)
                        return ActionResult(
                            success=True,
                            action_type="add_to_wishlist",
                            message=f"Added to wishlist using: {selector}"
                        )
                except:
                    continue
            
            return ActionResult(success=False, action_type="add_to_wishlist", message="Wishlist button not found on product page")
            
        except Exception as e:
            logger.error(f"Add to wishlist error: {e}")
            return ActionResult(success=False, action_type="add_to_wishlist", message=str(e))
    
    def _extract_domain_from_url(self, url: str) -> str:
        """Extract domain from URL"""
        import re
        match = re.search(r"https?://(?:www\.)?([^/]+)", url)
        return match.group(1) if match else ""
    
    async def get_recommended_actions(self, intent: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Get LLM-recommended actions based on current page state and user intent.
        """
        if not self.llm or not self.runner.page:
            return []
        
        try:
            html_content = await self.runner.page.content()
            current_url = self.runner.page.url
            
            prompt = f"""
            Based on the current page state and user intent, what actions should be taken?
            
            Current URL: {current_url}
            User Intent: {json.dumps(intent)}
            Actions Already Taken: {[r.action_type for r in self.action_history]}
            
            Page HTML (truncated): {html_content[:5000]}
            
            Recommend next actions to best fulfill user's needs:
            
            1. Should any filters be applied? (price, brand, rating)
            2. Should results be sorted? (by price, rating, popularity)
            3. Are there enough products to compare?
            4. Should we navigate to a product page for more details?
            5. Should we add to cart or wishlist?
            
            Return JSON:
            {{
                "recommended_actions": [
                    {{
                        "action": "apply_filter|apply_sort|extract|navigate|add_to_cart|add_to_wishlist",
                        "parameters": {{}},
                        "priority": 1-5,
                        "reasoning": "Why this action"
                    }}
                ],
                "current_state_analysis": "Brief analysis of current page state",
                "goal_progress": 0-100
            }}
            """
            
            response = await self._call_llm_async(prompt)
            return json.loads(response).get("recommended_actions", [])
            
        except Exception as e:
            logger.warning(f"Failed to get recommended actions: {e}")
            return []
    
    async def _try_action(self, element: PageElement, value: str = None) -> bool:
        """Try to perform action on element, with fallback to alternative selectors"""
        selectors = [element.selector] + getattr(element, 'alt_selectors', [])
        
        for selector in selectors:
            try:
                el = await self.runner.page.wait_for_selector(selector, timeout=3000)
                if not el:
                    continue
                
                if element.action == "click":
                    await el.click()
                    return True
                elif element.action == "fill":
                    await el.fill(value or element.value or "")
                    return True
                elif element.action == "select":
                    await el.select_option(value=value or element.value)
                    return True
                    
            except Exception as e:
                logger.debug(f"Action failed for selector {selector}: {e}")
                continue
        
        return False
    
    async def _call_llm_async(self, prompt: str) -> str:
        """Call LLM asynchronously"""
        if hasattr(self.llm, 'generate_async'):
            return await self.llm.generate_async(prompt)
        elif hasattr(self.llm, 'generate_response'):
            return self.llm.generate_response(prompt)
        else:
            raise ValueError("LLM client has no generate method")
    
    def _fallback_element_discovery(self, html_content: str) -> Dict[str, List[PageElement]]:
        """Fallback element discovery using regex patterns"""
        elements = {
            "filters": [],
            "sort": [],
            "cart": [],
            "wishlist": [],
            "pagination": []
        }
        
        # Common patterns for e-commerce sites
        if 'id="add-to-cart' in html_content.lower():
            elements["cart"].append(PageElement(
                element_type="cart",
                name="Add to Cart",
                selector="#add-to-cart-button",
                action="click"
            ))
        
        if 'sort' in html_content.lower():
            elements["sort"].append(PageElement(
                element_type="sort",
                name="Sort Dropdown",
                selector="select[name*='sort']",
                action="select"
            ))
        
        return elements
