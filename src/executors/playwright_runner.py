"""
Playwright runner for web automation
"""
import os
import re
import json
import asyncio
import platform
from pathlib import Path
from typing import Dict, Any, Optional, List
from playwright.async_api import async_playwright, Browser, Page, BrowserContext
from ..utils.logging import get_logger
from ..utils.retry import retry, RetryConfig

logger = get_logger(__name__)

def setup_windows_event_loop():
    """Setup Windows-compatible event loop for Playwright"""
    if platform.system() == "Windows":
        # Use ProactorEventLoop for Windows compatibility
        if hasattr(asyncio, 'WindowsProactorEventLoopPolicy'):
            asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
        else:
            # Fallback for older Python versions
            asyncio.set_event_loop_policy(asyncio.ProactorEventLoopPolicy())
        logger.info("Applied Windows event loop policy for Playwright compatibility")

class PlaywrightExecutionError(Exception):
    """Exception raised when Playwright execution fails"""
    pass

class PlaywrightRunner:
    """Enhanced Playwright runner with persistent login support"""
    
    def __init__(self, headless: bool = True, use_persistent_context: bool = True):
        self.headless = headless
        self.use_persistent_context = use_persistent_context
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.is_started = False
        
        # Persistent browser data directory - maintains login sessions
        self.user_data_dir = str(Path.home() / ".subaru_ai" / "browser_profile")
        os.makedirs(self.user_data_dir, exist_ok=True)
        
        # Auth state storage for per-site login states
        self.auth_state_dir = Path.home() / ".subaru_ai" / "auth_states"
        self.auth_state_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"PlaywrightRunner initialized (persistent_context={use_persistent_context})")
        logger.info(f"Browser profile directory: {self.user_data_dir}")
    
    async def start(self, headed: bool = False) -> None:
        """Start browser instance with persistent login support and anti-bot measures"""
        try:
            # Apply Windows event loop fix
            setup_windows_event_loop()
            
            self.playwright = await async_playwright().start()
            
            # Override headless based on parameter
            use_headless = not headed and self.headless
            
            # Enhanced browser args for anti-detection
            browser_args = [
                '--no-sandbox',
                '--disable-blink-features=AutomationControlled',
                '--disable-features=VizDisplayCompositor',
                '--disable-dev-shm-usage',
                '--disable-web-security',
                '--disable-features=TranslateUI',
                '--disable-ipc-flooding-protection',
                '--disable-infobars',
                '--no-first-run',
                '--disable-setuid-sandbox',
            ]
            
            if self.use_persistent_context:
                # ============================================================
                # PERSISTENT CONTEXT MODE - Maintains login sessions
                # ============================================================
                logger.info("Starting browser with persistent context (login sessions preserved)")
                
                # Try Chrome first, then Edge, then bundled Chromium
                for channel in ["chrome", "msedge", None]:
                    try:
                        launch_args = {
                            "user_data_dir": self.user_data_dir,
                            "headless": use_headless,
                            "viewport": {"width": 1920, "height": 1080},
                            "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                            "locale": "en-IN",
                            "timezone_id": "Asia/Kolkata",
                            "ignore_https_errors": True,
                            "java_script_enabled": True,
                            "accept_downloads": True,
                            "args": browser_args,
                            "permissions": ["geolocation"],
                            "extra_http_headers": {
                                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                                'Accept-Language': 'en-US,en;q=0.5',
                                'DNT': '1',
                                'Upgrade-Insecure-Requests': '1',
                            }
                        }
                        
                        if channel:
                            launch_args["channel"] = channel
                        
                        self.context = await self.playwright.chromium.launch_persistent_context(**launch_args)
                        self.browser = None  # Persistent context doesn't have separate browser
                        
                        browser_name = channel or "bundled Chromium"
                        logger.info(f"Started persistent browser with {browser_name}")
                        break
                        
                    except Exception as e:
                        logger.debug(f"Failed to launch with channel {channel}: {e}")
                        continue
                
                if not self.context:
                    raise PlaywrightExecutionError("Failed to launch any browser with persistent context")
                
                # Get or create page
                pages = self.context.pages
                if pages:
                    self.page = pages[0]
                else:
                    self.page = await self.context.new_page()
                    
            else:
                # ============================================================
                # REGULAR CONTEXT MODE - Fresh session each time
                # ============================================================
                logger.info("Starting browser with fresh context (no persistent logins)")
                
                # Try Chrome first with enhanced settings
                for channel in ["chrome", "msedge", None]:
                    try:
                        launch_args = {
                            "headless": use_headless,
                            "args": browser_args
                        }
                        if channel:
                            launch_args["channel"] = channel
                            
                        self.browser = await self.playwright.chromium.launch(**launch_args)
                        logger.info(f"Started browser with {channel or 'bundled Chromium'}")
                        break
                        
                    except Exception as e:
                        logger.debug(f"Failed to launch with channel {channel}: {e}")
                        continue
                
                if not self.browser:
                    raise PlaywrightExecutionError("Failed to launch any browser")
                
                # Create context with realistic headers and settings
                self.context = await self.browser.new_context(
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    viewport={"width": 1920, "height": 1080},
                    locale="en-IN",
                    timezone_id="Asia/Kolkata",
                    permissions=["geolocation"],
                    extra_http_headers={
                        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                        'Accept-Language': 'en-US,en;q=0.5',
                        'DNT': '1',
                        'Upgrade-Insecure-Requests': '1',
                    }
                )
                
                # Create new page
                self.page = await self.context.new_page()
            
            # Inject stealth JavaScript to hide automation
            await self._inject_stealth_scripts()
            
            self.is_started = True
            logger.info(f"Playwright runner started successfully (persistent={self.use_persistent_context})")
            
        except Exception as e:
            logger.error(f"Failed to start Playwright runner: {e}")
            raise PlaywrightExecutionError(f"Failed to start browser: {e}")
    
    async def stop(self) -> None:
        """Stop browser and cleanup resources"""
        try:
            if self.page:
                await self.page.close()
            if self.context:
                await self.context.close()
            if self.browser:
                await self.browser.close()
            if self.playwright:
                await self.playwright.stop()
            
            self.is_started = False
            logger.info("Playwright runner stopped")
            
        except Exception as e:
            logger.error(f"Error stopping Playwright runner: {e}")
    
    async def _inject_stealth_scripts(self):
        """Inject scripts to avoid bot detection"""
        await self.page.add_init_script("""
            // Override navigator.webdriver
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
            
            // Override plugins
            Object.defineProperty(navigator, 'plugins', {
                get: () => [1, 2, 3, 4, 5]
            });
            
            // Override languages
            Object.defineProperty(navigator, 'languages', {
                get: () => ['en-IN', 'en-US', 'en']
            });
            
            // Override permissions
            Object.defineProperty(navigator, 'permissions', {
                get: () => ({
                    query: async () => ({ state: 'granted' }),
                }),
            });
            
            // Override Chrome runtime
            window.chrome = {
                runtime: {}
            };
            
            // Add realistic touch support
            Object.defineProperty(navigator, 'maxTouchPoints', {
                get: () => 1
            });
        """)
        logger.debug("Injected stealth scripts")
    
    # ============================================================
    # LOGIN SESSION MANAGEMENT
    # ============================================================
    
    async def is_logged_in(self, site: str) -> bool:
        """
        Check if user is logged in to a site.
        
        Args:
            site: Domain name or URL of the site
            
        Returns:
            True if user appears to be logged in
        """
        site_indicators = {
            "amazon.in": {
                "logged_in_selectors": ["#nav-link-accountList-nav-line-1"],
                "logged_out_text": ["sign in", "hello, sign in", "hello. sign in"]
            },
            "amazon.com": {
                "logged_in_selectors": ["#nav-link-accountList-nav-line-1"],
                "logged_out_text": ["sign in", "hello, sign in"]
            },
            "flipkart.com": {
                "logged_in_selectors": ["a[href*='/account']", "div._2Xsm9K"],
                "logged_out_text": ["login", "sign up"]
            },
            "myntra.com": {
                "logged_in_selectors": ["a[href*='/profile']", ".desktop-userIconsContainer"],
                "logged_out_text": ["login"]
            },
            "ajio.com": {
                "logged_in_selectors": ["a[href*='/my-account']"],
                "logged_out_text": ["sign in"]
            },
            "thesouledstore.com": {
                "logged_in_selectors": ["a[href*='/account']", ".user-name", ".account-icon"],
                "logged_out_text": ["login", "sign in"]
            },
            "bewakoof.com": {
                "logged_in_selectors": ["a[href*='/account']", ".user-icon", ".profile-icon"],
                "logged_out_text": ["login", "sign in"]
            },
        }
        
        try:
            domain = self._extract_domain(site)
            config = site_indicators.get(domain, {
                "logged_in_selectors": ["a[href*='/account']", ".user-name", ".profile"],
                "logged_out_text": ["login", "sign in", "sign up"]
            })
            
            for selector in config.get("logged_in_selectors", []):
                try:
                    element = await self.page.query_selector(selector)
                    if element:
                        # Check if it shows a name (logged in) vs "Sign in"
                        text = await element.text_content()
                        if text:
                            text_lower = text.lower().strip()
                            # Check if any logged out text is present
                            is_logged_out = any(
                                logout_text in text_lower 
                                for logout_text in config.get("logged_out_text", [])
                            )
                            if not is_logged_out and len(text_lower) > 2:
                                logger.info(f"✅ Logged in to {domain} (detected: '{text[:30]}...')")
                                return True
                except Exception as e:
                    logger.debug(f"Selector {selector} check failed: {e}")
                    continue
            
            logger.info(f"❌ Not logged in to {domain}")
            return False
            
        except Exception as e:
            logger.warning(f"⚠️ Error checking login status for {site}: {e}")
            return False
    
    async def save_auth_state(self, site: str) -> bool:
        """
        Save authentication state for a site.
        
        Args:
            site: Domain name or URL of the site
            
        Returns:
            True if saved successfully
        """
        try:
            state = await self.context.storage_state()
            domain = self._extract_domain(site)
            state_file = self.auth_state_dir / f"{domain}_auth.json"
            
            with open(state_file, "w") as f:
                json.dump(state, f, indent=2)
            
            logger.info(f"✅ Saved auth state for {domain} to {state_file}")
            return True
            
        except Exception as e:
            logger.error(f"⚠️ Failed to save auth state for {site}: {e}")
            return False
    
    async def load_auth_state(self, site: str) -> bool:
        """
        Load saved authentication state for a site.
        
        Note: This only works with non-persistent context mode.
        With persistent context, the auth state is automatically maintained.
        
        Args:
            site: Domain name or URL of the site
            
        Returns:
            True if loaded successfully
        """
        if self.use_persistent_context:
            logger.info("Using persistent context - auth state is automatically maintained")
            return True
            
        try:
            domain = self._extract_domain(site)
            state_file = self.auth_state_dir / f"{domain}_auth.json"
            
            if not state_file.exists():
                logger.info(f"No saved auth state for {domain}")
                return False
            
            # Load the state and apply to context
            with open(state_file, "r") as f:
                state = json.load(f)
            
            # Add cookies to context
            if "cookies" in state:
                await self.context.add_cookies(state["cookies"])
                logger.info(f"✅ Loaded auth state for {domain}")
                return True
                
            return False
            
        except Exception as e:
            logger.error(f"⚠️ Failed to load auth state for {site}: {e}")
            return False
    
    def has_saved_auth(self, site: str) -> bool:
        """
        Check if we have saved authentication for a site.
        
        Args:
            site: Domain name or URL of the site
            
        Returns:
            True if saved auth exists
        """
        domain = self._extract_domain(site)
        state_file = self.auth_state_dir / f"{domain}_auth.json"
        return state_file.exists()
    
    def _extract_domain(self, url_or_site: str) -> str:
        """Extract domain from URL or site name"""
        if url_or_site.startswith("http"):
            match = re.search(r"https?://([^/]+)", url_or_site)
            if match:
                domain = match.group(1)
                # Remove www.
                domain = re.sub(r"^www\.", "", domain)
                return domain
        return url_or_site.replace("www.", "")
    
    async def manual_login_flow(self, site: str, timeout: int = 120) -> bool:
        """
        Open a site for manual login, wait for user to complete, then save state.
        
        Args:
            site: Domain name or URL of the site
            timeout: Maximum seconds to wait for login
            
        Returns:
            True if login was successful
        """
        try:
            # Determine URL to open
            url = site if site.startswith("http") else f"https://www.{site}"
            
            logger.info(f"🔐 Opening {url} for manual login...")
            logger.info(f"⏰ You have {timeout} seconds to complete login")
            
            await self.open_url(url)
            
            # Wait for login to complete
            start_time = asyncio.get_event_loop().time()
            while (asyncio.get_event_loop().time() - start_time) < timeout:
                if await self.is_logged_in(site):
                    logger.info(f"✅ Login detected! Saving auth state...")
                    await self.save_auth_state(site)
                    return True
                await asyncio.sleep(2)
            
            logger.warning(f"⚠️ Login timeout after {timeout} seconds")
            return False
            
        except Exception as e:
            logger.error(f"❌ Manual login flow failed: {e}")
            return False

    def _ensure_started(self):
        """Ensure browser is started"""
        if not self.is_started or not self.page:
            raise PlaywrightExecutionError("Browser not started. Call start() first.")
    
    @retry(config=RetryConfig(max_attempts=3, base_delay=2.0))
    async def open_url(self, url: str) -> Dict[str, Any]:
        """Navigate to URL with enhanced reliability"""
        self._ensure_started()
        
        try:
            logger.info(f"Navigating to: {url}")
            
            # Add random delay to seem more human-like
            await asyncio.sleep(0.5 + (asyncio.get_running_loop().time() % 1.0))
            
            # Navigate with extended timeout and network idle
            response = await self.page.goto(
                url, 
                timeout=30000,  # Reduced timeout for testing
                wait_until="domcontentloaded"  # Less strict wait condition
            )
            
            # Additional wait for dynamic content
            await asyncio.sleep(2)
            
            # Check if page loaded successfully
            if response and response.status >= 400:
                logger.warning(f"HTTP error {response.status} for {url}")
                return {
                    "success": False,
                    "url": url,
                    "error": f"HTTP {response.status}",
                    "status": response.status
                }
            
            # Verify page is actually loaded
            try:
                await self.page.wait_for_load_state("domcontentloaded", timeout=10000)
                page_title = await self.page.title()
                logger.info(f"Successfully loaded page: {page_title}")
            except Exception as e:
                logger.warning(f"Page load verification failed: {e}")
            
            return {
                "success": True,
                "url": url,
                "status": response.status if response else None,
                "final_url": self.page.url,
                "title": await self.page.title()
            }
            
        except Exception as e:
            logger.error(f"Failed to navigate to {url}: {e}")
            
            # Try to get more information about the failure
            error_details = str(e)
            if "timeout" in error_details.lower():
                error_details = "Navigation timeout - site may be slow or blocking automated access"
            elif "net::" in error_details.lower():
                error_details = "Network error - check internet connection"
                
            return {
                "success": False,
                "url": url,
                "error": error_details
            }
    
    @retry(config=RetryConfig(max_attempts=3, base_delay=2.0))
    async def search(self, selector: str, query: str) -> Dict[str, Any]:
        """Perform search with enhanced reliability and human-like behavior"""
        self._ensure_started()
        
        try:
            logger.info(f"Searching for: {query}")
            
            # Build candidate selectors (provided selector first)
            candidate_selectors = []
            if selector:
                candidate_selectors.append(selector)
                
            # Enhanced e-commerce search field patterns
            candidate_selectors.extend([
                "input#twotabsearchtextbox",  # Amazon
                "input[name='field-keywords']",  # Amazon alternate
                "input[data-testid='search-input']",  # Amazon new
                "input[title='Search for products, brands and more']",  # Flipkart
                "input[name='q'][aria-label*='Search']",  # Flipkart alternate
                "input[aria-label*='Search']",
                "input[type='search']",
                "input[placeholder*='Search']",
                "input[name='q']",
                "input[name='search']",
                "input[title*='Search']",
                "form input[type='text']:first-of-type",
                "#search-input",
                ".search-input",
                "[data-cy='search-input']",
                ".search-box input",
                "#searchbox input"
            ])

            used_selector = None
            last_error = None
            
            # Add human-like delay before searching
            await asyncio.sleep(1 + (asyncio.get_running_loop().time() % 0.5))
            
            # Try each selector until one works
            for i, sel in enumerate(candidate_selectors):
                try:
                    logger.debug(f"Trying search selector {i+1}/{len(candidate_selectors)}: {sel}")
                    
                    # Wait for element to be present and visible
                    element = await self.page.wait_for_selector(
                        sel, 
                        timeout=8000,
                        state="visible"
                    )
                    
                    if element:
                        # Clear any existing text
                        await element.click()
                        await asyncio.sleep(0.2)
                        
                        # Select all and delete to clear
                        await self.page.keyboard.press("Control+a")
                        await asyncio.sleep(0.1)
                        await self.page.keyboard.press("Delete")
                        await asyncio.sleep(0.3)
                        
                        # Type query with human-like speed
                        await element.type(query, delay=50)  # 50ms between keystrokes
                        await asyncio.sleep(0.5)
                        
                        used_selector = sel
                        logger.info(f"Successfully typed query using selector: {sel}")
                        break
                        
                except Exception as e:
                    last_error = str(e)
                    logger.debug(f"Selector {sel} failed: {e}")
                    continue
            
            if not used_selector:
                return {
                    "success": False,
                    "query": query,
                    "error": f"No search input found. Last error: {last_error}",
                    "selectors_tried": len(candidate_selectors)
                }
            
            # Now find and click search button
            search_button_selectors = [
                "input[type='submit'][value*='Search']",
                "button[type='submit']:has-text('Search')",
                "input[value='Go']",
                "#nav-search-submit-button",  # Amazon
                "button._2iLD__",  # Flipkart
                "button[aria-label*='Search']",
                "button:has-text('Search')",
                "[data-testid='search-button']",
                ".search-btn",
                ".search-button"
            ]
            
            search_submitted = False
            
            for sel in search_button_selectors:
                try:
                    button = await self.page.query_selector(sel)
                    if button:
                        await button.click()
                        search_submitted = True
                        logger.info(f"Clicked search button using selector: {sel}")
                        break
                except Exception as e:
                    logger.debug(f"Search button selector {sel} failed: {e}")
                    continue
            
            # If no button found, try pressing Enter
            if not search_submitted:
                try:
                    await self.page.keyboard.press("Enter")
                    search_submitted = True
                    logger.info("Submitted search using Enter key")
                except Exception as e:
                    logger.warning(f"Enter key submission failed: {e}")
            
            if search_submitted:
                # Wait for search results to load
                await asyncio.sleep(3)
                await self.page.wait_for_load_state("networkidle", timeout=15000)
                
                return {
                    "success": True,
                    "query": query,
                    "search_selector": used_selector,
                    "final_url": self.page.url
                }
            else:
                return {
                    "success": False,
                    "query": query,
                    "error": "Could not submit search - no button found and Enter failed"
                }
                
        except Exception as e:
            logger.error(f"Search failed: {e}")
            return {
                "success": False,
                "query": query,
                "error": str(e)
            }
            logger.info(f"Attempting search with query: '{query}' using {len(candidate_selectors)} selectors")
            
            for i, sel in enumerate(candidate_selectors):
                try:
                    logger.debug(f"Trying selector {i+1}/{len(candidate_selectors)}: {sel}")
                    await self.page.wait_for_selector(sel, timeout=3000)
                    await self.page.fill(sel, "")  # Clear first
                    await self.page.fill(sel, query)
                    used_selector = sel
                    logger.info(f"Successfully filled search box using selector: {sel}")
                    break
                except Exception as e:
                    logger.debug(f"Selector {sel} failed: {str(e)[:100]}")
                    last_error = e
                    continue

            if not used_selector:
                # Try placeholder/role based API as a last resort
                try:
                    logger.info("Trying placeholder-based search...")
                    locator = self.page.get_by_placeholder("Search")
                    await locator.first.fill(query)
                    used_selector = "<placeholder:Search>"
                    logger.info("Successfully used placeholder-based search")
                except Exception:
                    try:
                        logger.info("Trying role-based search...")
                        role_box = self.page.get_by_role("textbox")
                        await role_box.first.fill(query)
                        used_selector = "<role:textbox>"
                        logger.info("Successfully used role-based search")
                    except Exception:
                        logger.error("All search methods failed")
                        raise last_error or Exception("Search box not found with any method")
            
            await self.page.wait_for_timeout(500)
            
            # Find and click search button (try common selectors)
            search_button_selectors = [
                "input[type='submit']",
                "button[type='submit']", 
                "button:has-text('Search')",
                "input[value*='Search']",
                "[aria-label*='Search']",
                "#nav-search-submit-button",  # Amazon specific
                "button[data-testid='search-submit']",
                ".search-button",
                "[data-cy='search-button']"
            ]
            
            clicked = False
            for btn_selector in search_button_selectors:
                try:
                    if await self.page.query_selector(btn_selector):
                        await self.page.click(btn_selector, timeout=2000)
                        clicked = True
                        logger.info(f"Clicked search button: {btn_selector}")
                        break
                except Exception:
                    continue
            
            if not clicked:
                # Try pressing Enter
                logger.info("No search button found, pressing Enter")
                await self.page.press(used_selector or "input", "Enter")
            
            # Wait for results to load with extended timeout
            await self.page.wait_for_timeout(3000)
            
            return {
                "success": True,
                "query": query,
                "selector": used_selector or selector
            }
            
        except Exception as e:
            logger.error(f"Search failed: {e}")
            return {
                "success": False,
                "query": query,
                "selector": selector,
                "error": str(e)
            }

    async def search_site(self, domain: str, query: str) -> Dict[str, Any]:
        """Site-specific search with enhanced reliability"""
        self._ensure_started()
        
        logger.info(f"Performing site-specific search on {domain} for: {query}")
        
        try:
            # Wait for page to be ready (reduced timeout)
            await self.page.wait_for_load_state("domcontentloaded", timeout=5000)
            await asyncio.sleep(1)
            
            # Site-specific search logic
            if domain == "amazon.in":
                return await self._search_amazon(query)
            elif domain == "flipkart.com":
                return await self._search_flipkart(query)
            elif domain == "blinkit.com":
                return await self._search_blinkit(query)
            elif domain in ["thesouledstore.com", "bewakoof.com"]:
                return await self._search_fashion_site(domain, query)
            else:
                # Generic search fallback
                return await self._search_generic(query)
                
        except Exception as e:
            logger.error(f"Site-specific search failed for {domain}: {e}")
            return {
                "success": False,
                "domain": domain,
                "query": query,
                "error": str(e)
            }
    
    async def _search_amazon(self, query: str) -> Dict[str, Any]:
        """Amazon-specific search with captcha and bot detection handling"""
        try:
            # Check for captcha or bot detection first
            captcha_selectors = [
                "img[alt*='captcha']", 
                "[data-testid='captcha']",
                "form:has-text('Enter the characters')"
            ]
            
            for sel in captcha_selectors:
                if await self.page.query_selector(sel):
                    logger.warning("Amazon captcha detected - manual intervention may be needed")
                    return {
                        "success": False,
                        "query": query,
                        "error": "Captcha detected - Amazon is blocking automated access"
                    }
            
            # Amazon search selectors in order of preference
            search_selectors = [
                "input#twotabsearchtextbox",
                "input[data-testid='search-input']",
                "input[name='field-keywords']",
                "input[aria-label*='Search Amazon']"
            ]
            
            for selector in search_selectors:
                try:
                    element = await self.page.wait_for_selector(selector, timeout=5000, state="visible")
                    if element:
                        # Clear and type with human-like behavior
                        await element.click()
                        await asyncio.sleep(0.3)
                        await element.fill("")
                        await asyncio.sleep(0.2)
                        await element.type(query, delay=80)
                        
                        # Submit search
                        submit_button = await self.page.query_selector("#nav-search-submit-button")
                        if submit_button:
                            await submit_button.click()
                        else:
                            await element.press("Enter")
                        
                        # Wait for results
                        await asyncio.sleep(3)
                        await self.page.wait_for_load_state("domcontentloaded", timeout=10000)
                        
                        # Verify we're on search results page
                        current_url = self.page.url
                        if "/s?" in current_url or "field-keywords" in current_url:
                            logger.info(f"Amazon search successful: {current_url}")
                            return {
                                "success": True,
                                "query": query,
                                "selector": selector,
                                "results_url": current_url
                            }
                        
                except Exception as e:
                    logger.debug(f"Amazon search selector {selector} failed: {e}")
                    continue
            
            return {
                "success": False,
                "query": query,
                "error": "Amazon search failed - no working selectors found"
            }
            
        except Exception as e:
            logger.error(f"Amazon search error: {e}")
            return {
                "success": False,
                "query": query,
                "error": str(e)
            }
    
    async def _search_flipkart(self, query: str) -> Dict[str, Any]:
        """Flipkart-specific search"""
        try:
            search_selectors = [
                "input[name='q']",
                "input[title='Search for products, brands and more']",
                "input[placeholder*='Search']"
            ]
            
            for selector in search_selectors:
                try:
                    element = await self.page.wait_for_selector(selector, timeout=5000, state="visible")
                    if element:
                        await element.click()
                        await asyncio.sleep(0.2)
                        await element.fill("")
                        await element.type(query, delay=70)
                        
                        # Look for search button
                        search_button = await self.page.query_selector("button[type='submit'], button._2iLD__")
                        if search_button:
                            await search_button.click()
                        else:
                            await element.press("Enter")
                        
                        await asyncio.sleep(3)
                        await self.page.wait_for_load_state("networkidle", timeout=15000)
                        
                        current_url = self.page.url
                        if "/search?q=" in current_url:
                            logger.info(f"Flipkart search successful: {current_url}")
                            return {
                                "success": True,
                                "query": query,
                                "selector": selector,
                                "results_url": current_url
                            }
                        
                except Exception as e:
                    logger.debug(f"Flipkart search selector {selector} failed: {e}")
                    continue
                    
            return {
                "success": False,
                "query": query,
                "error": "Flipkart search failed"
            }
            
        except Exception as e:
            return {
                "success": False,
                "query": query,
                "error": str(e)
            }
    
    async def _search_blinkit(self, query: str) -> Dict[str, Any]:
        """Blinkit-specific search"""
        try:
            search_input = await self.page.wait_for_selector("input[placeholder*='Search']", timeout=8000)
            if search_input:
                await search_input.click()
                await search_input.fill(query)
                await search_input.press("Enter")
                await asyncio.sleep(3)
                
                return {
                    "success": True,
                    "query": query,
                    "results_url": self.page.url
                }
        except Exception as e:
            pass
            
        return await self._search_generic(query)
    
    async def _search_thesouledstore(self, query: str) -> Dict[str, Any]:
        """TheSouledStore-specific search"""
        try:
            # Wait for page to load
            await asyncio.sleep(2)
            
            # TheSouledStore search selectors in order of preference
            search_selectors = [
                "input[name='q']",
                "input[placeholder*='Search']",
                "#search-input",
                ".search-box input",
                "input[type='search']",
                ".header-search input",
                "[data-testid='search-input']"
            ]
            
            for selector in search_selectors:
                try:
                    logger.debug(f"Trying TheSouledStore selector: {selector}")
                    element = await self.page.wait_for_selector(selector, timeout=3000)
                    if element:
                        await element.click()
                        await element.fill("")  # Clear first
                        await element.type(query, delay=50)  # Type with delay
                        await element.press("Enter")
                        await asyncio.sleep(3)
                        
                        logger.info(f"TheSouledStore search successful with selector: {selector}")
                        return {
                            "success": True,
                            "query": query,
                            "selector": selector,
                            "results_url": self.page.url
                        }
                except Exception as e:
                    logger.debug(f"TheSouledStore search selector {selector} failed: {e}")
                    continue
                    
            return {
                "success": False,
                "query": query,
                "error": "TheSouledStore search failed"
            }
            
        except Exception as e:
            return {
                "success": False,
                "query": query,
                "error": str(e)
            }

    async def _search_bewakoof(self, query: str) -> Dict[str, Any]:
        """Bewakoof-specific search"""
        try:
            # Wait for page to load
            await asyncio.sleep(2)
            
            # Bewakoof search selectors in order of preference
            search_selectors = [
                "input[name='q']",
                "input[placeholder*='Search']",
                "#search-input",
                ".search-input input",
                "input[type='search']",
                ".search-bar input",
                "[data-testid='search-box']"
            ]
            
            for selector in search_selectors:
                try:
                    logger.debug(f"Trying Bewakoof selector: {selector}")
                    element = await self.page.wait_for_selector(selector, timeout=3000)
                    if element:
                        await element.click()
                        await element.fill("")  # Clear first
                        await element.type(query, delay=50)  # Type with delay
                        await element.press("Enter")
                        await asyncio.sleep(3)
                        
                        logger.info(f"Bewakoof search successful with selector: {selector}")
                        return {
                            "success": True,
                            "query": query,
                            "selector": selector,
                            "results_url": self.page.url
                        }
                except Exception as e:
                    logger.debug(f"Bewakoof search selector {selector} failed: {e}")
                    continue
                    
            return {
                "success": False,
                "query": query,
                "error": "Bewakoof search failed"
            }
            
        except Exception as e:
            return {
                "success": False,
                "query": query,
                "error": str(e)
            }

    async def _search_fashion_site(self, domain: str, query: str) -> Dict[str, Any]:
        """Search for fashion sites like TheSouledStore, Bewakoof"""
        domain_lower = domain.lower()
        
        if "thesouledstore" in domain_lower:
            return await self._search_thesouledstore(query)
        elif "bewakoof" in domain_lower:
            return await self._search_bewakoof(query)
        else:
            # Generic fashion site search
            try:
                common_selectors = [
                    "input[name='q']",
                    "input[type='search']",
                    "input[placeholder*='Search']",
                    "#search-input",
                    ".search-input input"
                ]
                
                for selector in common_selectors:
                    try:
                        element = await self.page.wait_for_selector(selector, timeout=5000)
                        if element:
                            await element.fill(query)
                            await element.press("Enter")
                            await asyncio.sleep(3)
                            
                            return {
                                "success": True,
                                "query": query,
                                "selector": selector
                            }
                    except Exception:
                        continue
                        
            except Exception as e:
                logger.error(f"Fashion site search failed: {e}")
            
            return await self._search_generic(query)
    
    async def _search_generic(self, query: str) -> Dict[str, Any]:
        """Generic search fallback"""
        return await self.search("", query)
        """Domain-specific search helper that applies site-tuned selectors before generic fallback."""
        domain_l = (domain or "").lower()
        
        # Log the search attempt
        logger.info(f"Searching on {domain} for: '{query}'")
        
        if "amazon" in domain_l:
            return await self.search("input#twotabsearchtextbox", query)
        if "flipkart" in domain_l:
            # Flipkart often shows login modal; try dismiss then search
            try:
                await self.page.wait_for_timeout(1000)  # Wait for page to settle
                # Try to close any popups/modals
                close_selectors = [
                    "button:has-text('✕')", 
                    "button._2KpZ6l._2doB4z",
                    "[data-testid='popup-close']",
                    ".close-btn"
                ]
                for close_sel in close_selectors:
                    try:
                        if await self.page.query_selector(close_sel):
                            await self.page.click(close_sel)
                            await self.page.wait_for_timeout(500)
                            break
                    except Exception:
                        continue
            except Exception:
                pass
            return await self.search("input[title='Search for products, brands and more'], input[name='q'], input[placeholder*='Search']", query)
        if "blinkit" in domain_l:
            return await self.search("input[placeholder*='Search'], input[name='search']", query)
        if "thesouledstore" in domain_l or "bewakoof" in domain_l or "bewkoof" in domain_l:
            return await self.search("input[type='search'], input[placeholder*='Search'], input[name='q']", query)
        
        # Default fallback
        return await self.search("input[type='search'], input[aria-label*='Search'], input[placeholder*='Search']", query)
    
    @retry(config=RetryConfig(max_attempts=3, base_delay=1.0))
    async def click(self, selector: str) -> Dict[str, Any]:
        """Click element by selector"""
        self._ensure_started()
        
        try:
            logger.info(f"Clicking element: {selector}")
            
            # Wait for element to be visible
            await self.page.wait_for_selector(selector, timeout=10000)
            
            # Scroll element into view
            await self.page.locator(selector).scroll_into_view_if_needed()
            
            # Click element
            await self.page.click(selector)
            
            # Wait for page to settle
            await self.page.wait_for_timeout(1000)
            
            return {
                "success": True,
                "selector": selector
            }
            
        except Exception as e:
            logger.error(f"Click failed: {e}")
            return {
                "success": False,
                "selector": selector,
                "error": str(e)
            }
    
    async def extract(self, selector: str, extract_fields: List[str] = None) -> Dict[str, Any]:
        """Extract data from elements"""
        self._ensure_started()
        
        try:
            logger.info(f"Extracting data from: {selector}")
            
            if extract_fields is None:
                extract_fields = ["title", "price", "rating"]
            
            extracted_data = {}
            
            # Extract text content
            elements = await self.page.query_selector_all(selector)
            
            if not elements:
                return {
                    "success": False,
                    "selector": selector,
                    "error": "No elements found"
                }
            
            # Extract data from first few elements
            for i, element in enumerate(elements[:5]):  # Limit to first 5 results
                element_data = {}
                
                # Extract title
                if "title" in extract_fields:
                    title_selectors = ["h1", "h2", "h3", "[data-testid*='title']", ".title", ".product-title"]
                    for title_sel in title_selectors:
                        try:
                            title_elem = await element.query_selector(title_sel)
                            if title_elem:
                                element_data["title"] = await title_elem.inner_text()
                                break
                        except:
                            continue
                
                # Extract price
                if "price" in extract_fields:
                    price_selectors = [".price", ".cost", "[data-testid*='price']", ".amount", ".value"]
                    for price_sel in price_selectors:
                        try:
                            price_elem = await element.query_selector(price_sel)
                            if price_elem:
                                element_data["price"] = await price_elem.inner_text()
                                break
                        except:
                            continue
                
                # Extract rating
                if "rating" in extract_fields:
                    rating_selectors = [".rating", ".stars", "[data-testid*='rating']", ".score"]
                    for rating_sel in rating_selectors:
                        try:
                            rating_elem = await element.query_selector(rating_sel)
                            if rating_elem:
                                element_data["rating"] = await rating_elem.inner_text()
                                break
                        except:
                            continue
                
                if element_data:
                    extracted_data[f"item_{i+1}"] = element_data
            
            return {
                "success": True,
                "selector": selector,
                "data": extracted_data
            }
            
        except Exception as e:
            logger.error(f"Extraction failed: {e}")
            return {
                "success": False,
                "selector": selector,
                "error": str(e)
            }
    
    async def add_to_cart(self, selector: str) -> Dict[str, Any]:
        """Add item to cart"""
        self._ensure_started()
        
        try:
            logger.info(f"Adding to cart: {selector}")
            
            # Wait for add to cart button
            await self.page.wait_for_selector(selector, timeout=10000)
            
            # Click add to cart button
            await self.page.click(selector)
            
            # Wait for confirmation
            await self.page.wait_for_timeout(2000)
            
            # Check for success indicators
            success_indicators = [
                "Added to cart",
                "Added to Cart",
                "Item added",
                "Successfully added"
            ]
            
            page_text = await self.page.inner_text("body")
            success = any(indicator in page_text for indicator in success_indicators)
            
            return {
                "success": success,
                "selector": selector,
                "message": "Added to cart" if success else "Add to cart may have failed"
            }
            
        except Exception as e:
            logger.error(f"Add to cart failed: {e}")
            return {
                "success": False,
                "selector": selector,
                "error": str(e)
            }
    
    async def scroll(self, selector: str = None) -> Dict[str, Any]:
        """Scroll page or to specific element"""
        self._ensure_started()
        
        try:
            if selector:
                # Scroll to specific element
                await self.page.locator(selector).scroll_into_view_if_needed()
            else:
                # Scroll down the page
                await self.page.evaluate("window.scrollBy(0, window.innerHeight)")
            
            await self.page.wait_for_timeout(1000)
            
            return {
                "success": True,
                "selector": selector or "page"
            }
            
        except Exception as e:
            logger.error(f"Scroll failed: {e}")
            return {
                "success": False,
                "selector": selector or "page",
                "error": str(e)
            }
    
    async def wait_for_element(self, selector: str, timeout: int = 10000) -> Dict[str, Any]:
        """Wait for element to appear"""
        self._ensure_started()
        
        try:
            await self.page.wait_for_selector(selector, timeout=timeout)
            return {
                "success": True,
                "selector": selector
            }
            
        except Exception as e:
            logger.error(f"Wait for element failed: {e}")
            return {
                "success": False,
                "selector": selector,
                "error": str(e)
            }
    
    async def screenshot(self, path: str) -> Dict[str, Any]:
        """Take screenshot"""
        self._ensure_started()
        
        try:
            await self.page.screenshot(path=path, full_page=True)
            return {
                "success": True,
                "path": path
            }
            
        except Exception as e:
            logger.error(f"Screenshot failed: {e}")
            return {
                "success": False,
                "path": path,
                "error": str(e)
            }
    
    async def get_page_text(self) -> str:
        """Get all text content from the page"""
        self._ensure_started()
        
        try:
            return await self.page.inner_text("body")
        except Exception as e:
            logger.error(f"Failed to get page text: {e}")
            return ""
    
    async def get_current_url(self) -> str:
        """Get current page URL"""
        self._ensure_started()
        
        try:
            return self.page.url
        except Exception as e:
            logger.error(f"Failed to get current URL: {e}")
            return ""
