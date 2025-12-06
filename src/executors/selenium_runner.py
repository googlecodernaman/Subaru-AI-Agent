"""
Selenium-based browser automation runner for Windows compatibility
"""
import os
import asyncio
import time
from typing import Dict, Any, Optional, List
try:
    from selenium import webdriver  # type: ignore
    from selenium.webdriver.common.by import By  # type: ignore
    from selenium.webdriver.common.keys import Keys  # type: ignore
    from selenium.webdriver.support.ui import WebDriverWait  # type: ignore
    from selenium.webdriver.support import expected_conditions as EC  # type: ignore
    from selenium.webdriver.chrome.service import Service  # type: ignore
    from selenium.webdriver.chrome.options import Options  # type: ignore
    from selenium.common.exceptions import TimeoutException, NoSuchElementException  # type: ignore
    from webdriver_manager.chrome import ChromeDriverManager  # type: ignore
except Exception:  # pragma: no cover
    webdriver = None
    By = None
    Keys = None
    WebDriverWait = None
    EC = None
    Service = None
    Options = None
    TimeoutException = Exception  # fallback
    NoSuchElementException = Exception  # fallback
    ChromeDriverManager = None
from ..utils.logging import get_logger
from ..utils.retry import retry, RetryConfig

logger = get_logger(__name__)

class SeleniumExecutionError(Exception):
    """Exception raised when Selenium execution fails"""
    pass

class SeleniumRunner:
    """Selenium-based browser automation runner"""
    
    def __init__(self):
    # Type: ignore when selenium not installed
    self.driver = None  # type: ignore
    self.is_started = False
    
    async def start(self, headed: bool = False) -> None:
        """Start the browser"""
        if webdriver is None:
            raise SeleniumExecutionError("Selenium is not installed in this environment.")
        try:
            chrome_options = Options()
            
            if not headed:
                chrome_options.add_argument("--headless")
            
            # Additional options for better compatibility
            chrome_options.add_argument("--no-sandbox")
            chrome_options.add_argument("--disable-dev-shm-usage")
            chrome_options.add_argument("--disable-gpu")
            chrome_options.add_argument("--window-size=1920,1080")
            chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36")
            
            # Use webdriver-manager to automatically manage ChromeDriver
            service = Service(ChromeDriverManager().install())
            
            self.driver = webdriver.Chrome(service=service, options=chrome_options)
            self.driver.implicitly_wait(10)
            self.is_started = True
            
            logger.info("Selenium runner started successfully")
            
        except Exception as e:
            logger.error(f"Failed to start Selenium runner: {e}")
            raise SeleniumExecutionError(f"Failed to start browser: {e}")
    
    async def stop(self) -> None:
        """Stop the browser"""
        try:
            if self.driver:
                self.driver.quit()
                self.driver = None
            self.is_started = False
            logger.info("Selenium runner stopped")
        except Exception as e:
            logger.error(f"Error stopping Selenium runner: {e}")
    
    def _ensure_started(self):
        """Ensure the browser is started"""
        if not self.is_started or not self.driver:
            raise SeleniumExecutionError("Browser not started. Call start() first.")
    
    @retry(config=RetryConfig(max_attempts=3, base_delay=1.0))
    async def open_url(self, url: str) -> Dict[str, Any]:
        """Open a URL"""
        self._ensure_started()
        
        try:
            logger.info(f"Opening URL: {url}")
            self.driver.get(url)
            
            # Wait for page to load
            WebDriverWait(self.driver, 10).until(
                lambda driver: driver.execute_script("return document.readyState") == "complete"
            )
            
            current_url = self.driver.current_url
            title = self.driver.title
            
            logger.info(f"Successfully opened URL: {current_url}")
            
            return {
                "success": True,
                "url": current_url,
                "title": title,
                "message": f"Opened {url}"
            }
            
        except Exception as e:
            logger.error(f"Failed to open URL {url}: {e}")
            raise SeleniumExecutionError(f"Failed to open URL: {e}")
    
    @retry(config=RetryConfig(max_attempts=3, base_delay=1.0))
    async def search(self, selector: str, query: str) -> Dict[str, Any]:
        """Perform a search"""
        self._ensure_started()
        
        try:
            logger.info(f"Searching for: {query} using selector: {selector}")
            
            # Find the search box
            search_box = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, selector))
            )
            
            # Clear and enter search query
            search_box.clear()
            search_box.send_keys(query)
            search_box.send_keys(Keys.RETURN)
            
            # Wait for search results
            WebDriverWait(self.driver, 10).until(
                lambda driver: "search" in driver.current_url.lower() or 
                len(driver.find_elements(By.CSS_SELECTOR, "[data-component-type='s-search-result'], .s-result-item, .product-item")) > 0
            )
            
            logger.info(f"Search completed for: {query}")
            
            return {
                "success": True,
                "query": query,
                "message": f"Searched for {query}"
            }
            
        except TimeoutException:
            logger.error(f"Timeout waiting for search element: {selector}")
            raise SeleniumExecutionError(f"Search element not found: {selector}")
        except Exception as e:
            logger.error(f"Failed to search: {e}")
            raise SeleniumExecutionError(f"Search failed: {e}")
    
    @retry(config=RetryConfig(max_attempts=3, base_delay=1.0))
    async def click(self, selector: str) -> Dict[str, Any]:
        """Click an element"""
        self._ensure_started()
        
        try:
            logger.info(f"Clicking element: {selector}")
            
            # Wait for element to be clickable
            element = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, selector))
            )
            
            # Scroll to element if needed
            self.driver.execute_script("arguments[0].scrollIntoView(true);", element)
            time.sleep(0.5)
            
            # Click the element
            element.click()
            
            # Wait a bit for the click to take effect
            time.sleep(1)
            
            logger.info(f"Successfully clicked: {selector}")
            
            return {
                "success": True,
                "selector": selector,
                "message": f"Clicked {selector}"
            }
            
        except TimeoutException:
            logger.error(f"Timeout waiting for clickable element: {selector}")
            raise SeleniumExecutionError(f"Clickable element not found: {selector}")
        except Exception as e:
            logger.error(f"Failed to click: {e}")
            raise SeleniumExecutionError(f"Click failed: {e}")
    
    async def extract(self, selector: str, extract_fields: List[str] = None) -> Dict[str, Any]:
        """Extract data from elements"""
        self._ensure_started()
        
        try:
            logger.info(f"Extracting data using selector: {selector}")
            
            if not extract_fields:
                extract_fields = ["title", "price", "rating"]
            
            extracted_data = {}
            
            # Find all matching elements
            elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
            
            if not elements:
                logger.warning(f"No elements found for selector: {selector}")
                return {
                    "success": True,
                    "data": {},
                    "message": "No elements found"
                }
            
            # Extract data from each element
            for i, element in enumerate(elements[:5]):  # Limit to first 5 elements
                element_data = {}
                
                try:
                    # Extract text content
                    text = element.text.strip()
                    if text:
                        element_data["text"] = text
                    
                    # Try to extract specific fields
                    for field in extract_fields:
                        try:
                            if field == "title":
                                # Look for title in various ways
                                title_elem = element.find_element(By.CSS_SELECTOR, "h1, h2, h3, .title, [class*='title']")
                                element_data["title"] = title_elem.text.strip()
                            elif field == "price":
                                # Look for price
                                price_elem = element.find_element(By.CSS_SELECTOR, "[class*='price'], .price, [class*='cost']")
                                element_data["price"] = price_elem.text.strip()
                            elif field == "rating":
                                # Look for rating
                                rating_elem = element.find_element(By.CSS_SELECTOR, "[class*='rating'], .rating, [class*='star']")
                                element_data["rating"] = rating_elem.text.strip()
                        except NoSuchElementException:
                            continue
                    
                    if element_data:
                        extracted_data[f"item_{i+1}"] = element_data
                        
                except Exception as e:
                    logger.warning(f"Error extracting data from element {i}: {e}")
                    continue
            
            logger.info(f"Extracted data from {len(extracted_data)} elements")
            
            return {
                "success": True,
                "data": extracted_data,
                "message": f"Extracted data from {len(extracted_data)} elements"
            }
            
        except Exception as e:
            logger.error(f"Failed to extract data: {e}")
            raise SeleniumExecutionError(f"Extraction failed: {e}")
    
    async def add_to_cart(self, selector: str) -> Dict[str, Any]:
        """Add item to cart"""
        self._ensure_started()
        
        try:
            logger.info(f"Adding to cart using selector: {selector}")
            
            # Find and click add to cart button
            add_to_cart_btn = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, selector))
            )
            
            # Scroll to button
            self.driver.execute_script("arguments[0].scrollIntoView(true);", add_to_cart_btn)
            time.sleep(0.5)
            
            # Click add to cart
            add_to_cart_btn.click()
            
            # Wait for confirmation
            time.sleep(2)
            
            logger.info("Successfully added to cart")
            
            return {
                "success": True,
                "message": "Added to cart successfully"
            }
            
        except TimeoutException:
            logger.error(f"Add to cart button not found: {selector}")
            raise SeleniumExecutionError(f"Add to cart button not found: {selector}")
        except Exception as e:
            logger.error(f"Failed to add to cart: {e}")
            raise SeleniumExecutionError(f"Add to cart failed: {e}")
    
    async def scroll(self, selector: str = None) -> Dict[str, Any]:
        """Scroll the page"""
        self._ensure_started()
        
        try:
            if selector:
                # Scroll to specific element
                element = self.driver.find_element(By.CSS_SELECTOR, selector)
                self.driver.execute_script("arguments[0].scrollIntoView(true);", element)
            else:
                # Scroll down the page
                self.driver.execute_script("window.scrollBy(0, 500);")
            
            time.sleep(1)
            
            return {
                "success": True,
                "message": "Scrolled successfully"
            }
            
        except Exception as e:
            logger.error(f"Failed to scroll: {e}")
            raise SeleniumExecutionError(f"Scroll failed: {e}")
    
    async def wait_for_element(self, selector: str, timeout: int = 10) -> Dict[str, Any]:
        """Wait for an element to appear"""
        self._ensure_started()
        
        try:
            element = WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, selector))
            )
            
            return {
                "success": True,
                "message": f"Element found: {selector}"
            }
            
        except TimeoutException:
            logger.error(f"Element not found within timeout: {selector}")
            raise SeleniumExecutionError(f"Element not found: {selector}")
    
    async def screenshot(self, path: str) -> Dict[str, Any]:
        """Take a screenshot"""
        self._ensure_started()
        
        try:
            self.driver.save_screenshot(path)
            logger.info(f"Screenshot saved: {path}")
            
            return {
                "success": True,
                "path": path,
                "message": "Screenshot saved"
            }
            
        except Exception as e:
            logger.error(f"Failed to take screenshot: {e}")
            raise SeleniumExecutionError(f"Screenshot failed: {e}")
    
    async def get_page_text(self) -> str:
        """Get all text from the page"""
        self._ensure_started()
        return self.driver.find_element(By.TAG_NAME, "body").text
    
    async def get_current_url(self) -> str:
        """Get current URL"""
        self._ensure_started()
        return self.driver.current_url
