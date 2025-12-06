"""
Real DOM Manipulator for intelligent product extraction and filtering
"""
import asyncio
import re
from typing import Dict, Any, List, Optional
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import TimeoutException, NoSuchElementException

class RealDOMManipulator:
    """Real DOM manipulation for intelligent product extraction"""
    
    def __init__(self, driver):
        self.driver = driver
        self.wait = WebDriverWait(driver, 10)
        self.actions = ActionChains(driver)
    
    async def perform_intelligent_search(self, query: str, strategy: Dict[str, Any]) -> bool:
        """Perform intelligent search with proper filtering"""
        try:
            # Find search box
            search_box = self.wait.until(
                EC.presence_of_element_located((By.ID, "twotabsearchtextbox"))
            )
            
            # Clear and enter search query
            search_box.clear()
            search_box.send_keys(query)
            search_box.send_keys(Keys.RETURN)
            
            # Wait for results
            await asyncio.sleep(2)
            
            # Apply filters if needed
            if strategy.get("price_filters", {}).get("max_price"):
                await self._apply_price_filter(strategy["price_filters"])
            
            if strategy.get("rating_filters", {}).get("min_rating"):
                await self._apply_rating_filter(strategy["rating_filters"])
            
            if strategy.get("brand_preferences"):
                await self._apply_brand_filter(strategy["brand_preferences"])
            
            # Apply sorting
            if strategy.get("sorting_strategy"):
                await self._apply_sorting(strategy["sorting_strategy"])
            
            return True
            
        except Exception as e:
            print(f"Search failed: {e}")
            return False
    
    async def _apply_price_filter(self, price_filters: Dict[str, Any]):
        """Apply real price filtering"""
        try:
            max_price = price_filters.get("max_price")
            if not max_price:
                return
            
            # Click on price filter
            price_filter = self.driver.find_element(By.XPATH, "//span[contains(text(), 'Price')]")
            price_filter.click()
            
            # Find max price input
            max_price_input = self.driver.find_element(By.ID, "high-price")
            max_price_input.clear()
            max_price_input.send_keys(str(max_price))
            
            # Apply filter
            apply_button = self.driver.find_element(By.XPATH, "//input[@value='Go']")
            apply_button.click()
            
            await asyncio.sleep(2)
            
        except Exception as e:
            print(f"Price filter failed: {e}")
    
    async def _apply_rating_filter(self, rating_filters: Dict[str, Any]):
        """Apply real rating filtering"""
        try:
            min_rating = rating_filters.get("min_rating")
            if not min_rating:
                return
            
            # Click on rating filter
            rating_filter = self.driver.find_element(By.XPATH, f"//span[contains(text(), '{min_rating} Stars & Up')]")
            rating_filter.click()
            
            await asyncio.sleep(2)
            
        except Exception as e:
            print(f"Rating filter failed: {e}")
    
    async def _apply_brand_filter(self, brand_preferences: List[str]):
        """Apply brand filtering"""
        try:
            if not brand_preferences:
                return
            
            # Click on brand filter
            brand_filter = self.driver.find_element(By.XPATH, "//span[contains(text(), 'Brand')]")
            brand_filter.click()
            
            # Select preferred brands
            for brand in brand_preferences:
                try:
                    brand_checkbox = self.driver.find_element(
                        By.XPATH, f"//span[contains(text(), '{brand}')]/preceding-sibling::input[@type='checkbox']"
                    )
                    if not brand_checkbox.is_selected():
                        brand_checkbox.click()
                except:
                    continue
            
            await asyncio.sleep(2)
            
        except Exception as e:
            print(f"Brand filter failed: {e}")
    
    async def _apply_sorting(self, sorting_strategy: str):
        """Apply intelligent sorting"""
        try:
            # Click on sort dropdown
            sort_dropdown = self.driver.find_element(By.ID, "s-result-sort-select")
            sort_dropdown.click()
            
            # Select sorting option
            if sorting_strategy == "price_low_to_high":
                option = self.driver.find_element(By.XPATH, "//option[@value='price-asc-rank']")
            elif sorting_strategy == "price_high_to_low":
                option = self.driver.find_element(By.XPATH, "//option[@value='price-desc-rank']")
            elif sorting_strategy == "rating":
                option = self.driver.find_element(By.XPATH, "//option[@value='review-rank']")
            else:
                option = self.driver.find_element(By.XPATH, "//option[@value='relevanceblender']")
            
            option.click()
            await asyncio.sleep(2)
            
        except Exception as e:
            print(f"Sorting failed: {e}")
    
    async def extract_products_intelligently(self, max_products: int = 10) -> List[Dict[str, Any]]:
        """Extract products with real data extraction"""
        products = []
        
        try:
            # Wait for results to load - try multiple selectors
            selectors_to_try = [
                "[data-component-type='s-search-result']",
                ".s-result-item",
                "[data-asin]",
                ".s-search-result"
            ]
            
            results_found = False
            for selector in selectors_to_try:
                try:
                    self.wait.until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, selector))
                    )
                    results_found = True
                    break
                except TimeoutException:
                    continue
            
            if not results_found:
                print("No search results found with any selector")
                return []
            
            # Get all product elements
            product_elements = []
            for selector in selectors_to_try:
                elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                if elements:
                    product_elements = elements
                    print(f"Found {len(elements)} products with selector: {selector}")
                    break
            
            if not product_elements:
                print("No product elements found")
                return []
            
            for i, element in enumerate(product_elements[:max_products]):
                try:
                    product_data = await self._extract_single_product(element)
                    if product_data and product_data.get("title"):
                        products.append(product_data)
                        print(f"Extracted product {i+1}: {product_data.get('title', 'No title')[:50]}...")
                except Exception as e:
                    print(f"Failed to extract product {i}: {e}")
                    continue
            
            print(f"Successfully extracted {len(products)} products")
            return products
            
        except Exception as e:
            print(f"Product extraction failed: {e}")
            return []
    
    async def _extract_single_product(self, element) -> Optional[Dict[str, Any]]:
        """Extract data from a single product element"""
        try:
            product_data = {}
            
            # Extract title - try multiple selectors
            title_selectors = [
                "h2 a span",
                "h2 span",
                ".s-size-mini .s-color-base",
                "[data-cy='title-recipe']",
                ".a-size-medium",
                "h2"
            ]
            
            title = None
            for selector in title_selectors:
                try:
                    title_element = element.find_element(By.CSS_SELECTOR, selector)
                    title = title_element.text.strip()
                    if title and len(title) > 5:  # Valid title
                        break
                except:
                    continue
            
            if not title:
                return None  # Skip products without titles
            
            product_data["title"] = title
            
            # Extract price - try multiple selectors
            price_selectors = [
                ".a-price-whole",
                ".a-price .a-offscreen",
                ".a-price-range",
                "[data-cy='price-recipe']",
                ".a-price-symbol + span"
            ]
            
            price = "Price not available"
            for selector in price_selectors:
                try:
                    price_element = element.find_element(By.CSS_SELECTOR, selector)
                    price_text = price_element.text.strip()
                    if price_text and "₹" in price_text:
                        price = price_text
                        break
                except:
                    continue
            
            product_data["price"] = price
            
            # Extract rating - try multiple selectors
            rating_selectors = [
                ".a-icon-alt",
                "[data-cy='review-recipe']",
                ".a-icon-star-small",
                ".a-icon-star"
            ]
            
            rating = None
            for selector in rating_selectors:
                try:
                    rating_element = element.find_element(By.CSS_SELECTOR, selector)
                    rating_text = rating_element.get_attribute("innerHTML") or rating_element.text
                    rating_match = re.search(r'(\d+\.?\d*)', rating_text)
                    if rating_match:
                        rating = float(rating_match.group(1))
                        break
                except:
                    continue
            
            product_data["rating"] = rating
            
            # Extract URL
            try:
                link_element = element.find_element(By.CSS_SELECTOR, "h2 a, a[href*='/dp/']")
                product_data["url"] = link_element.get_attribute("href")
            except:
                product_data["url"] = None
            
            # Extract image
            try:
                img_element = element.find_element(By.CSS_SELECTOR, "img")
                product_data["image_url"] = img_element.get_attribute("src")
            except:
                product_data["image_url"] = None
            
            # Extract availability
            try:
                availability_element = element.find_element(By.CSS_SELECTOR, ".a-color-success, .a-color-base")
                product_data["availability"] = availability_element.text.strip()
            except:
                product_data["availability"] = "Unknown"
            
            # Extract seller
            try:
                seller_element = element.find_element(By.CSS_SELECTOR, ".a-size-small .a-color-secondary, .a-size-small")
                product_data["seller"] = seller_element.text.strip()
            except:
                product_data["seller"] = "Unknown"
            
            return product_data
            
        except Exception as e:
            print(f"Single product extraction failed: {e}")
            return None
    
    async def perform_login(self, email: str, password: str) -> bool:
        """Actually perform login"""
        try:
            # Click on sign in
            sign_in_link = self.wait.until(
                EC.element_to_be_clickable((By.ID, "nav-link-accountList"))
            )
            sign_in_link.click()
            
            # Enter email
            email_input = self.wait.until(
                EC.presence_of_element_located((By.ID, "ap_email"))
            )
            email_input.clear()
            email_input.send_keys(email)
            
            # Click continue
            continue_button = self.driver.find_element(By.ID, "continue")
            continue_button.click()
            
            # Enter password
            password_input = self.wait.until(
                EC.presence_of_element_located((By.ID, "ap_password"))
            )
            password_input.clear()
            password_input.send_keys(password)
            
            # Click sign in
            sign_in_button = self.driver.find_element(By.ID, "signInSubmit")
            sign_in_button.click()
            
            # Wait for login to complete
            self.wait.until(
                EC.presence_of_element_located((By.ID, "nav-link-accountList"))
            )
            
            return True
            
        except Exception as e:
            print(f"Login failed: {e}")
            return False
    
    async def add_to_wishlist(self, product_url: str) -> bool:
        """Actually add product to wishlist"""
        try:
            # Navigate to product page
            self.driver.get(product_url)
            
            # Wait for page to load
            self.wait.until(
                EC.presence_of_element_located((By.ID, "add-to-wishlist-button"))
            )
            
            # Click add to wishlist
            wishlist_button = self.driver.find_element(By.ID, "add-to-wishlist-button")
            wishlist_button.click()
            
            # Wait for confirmation
            await asyncio.sleep(2)
            
            return True
            
        except Exception as e:
            print(f"Wishlist addition failed: {e}")
            return False
    
    def parse_price(self, price_text: str) -> Optional[float]:
        """Parse price from text"""
        try:
            # Remove currency symbols and extract number
            price_clean = re.sub(r'[^\d.,]', '', price_text)
            price_clean = price_clean.replace(',', '')
            
            if price_clean:
                return float(price_clean)
        except:
            pass
        return None
    
    def meets_price_criteria(self, price: float, max_price: Optional[float], min_price: Optional[float]) -> bool:
        """Check if price meets criteria"""
        if max_price and price > max_price:
            return False
        if min_price and price < min_price:
            return False
        return True
    
    def meets_rating_criteria(self, rating: Optional[float], min_rating: Optional[float]) -> bool:
        """Check if rating meets criteria"""
        if not min_rating:
            return True
        if not rating:
            return False
        return rating >= min_rating
