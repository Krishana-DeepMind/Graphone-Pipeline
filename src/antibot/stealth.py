"""
stealth.py — Stealth browser configuration for bypassing anti-bot protections.
Uses Playwright with stealth settings to mimic real browser behavior.
"""
import asyncio
import random
from typing import Optional
from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from src.logger import get_logger

logger = get_logger("stealth")


class StealthBrowser:
    """
    A stealth browser instance using Playwright.
    Configured to bypass common anti-bot protections:
    - Randomized viewport sizes
    - Real-looking user agents
    - WebGL fingerprint masking
    - Human-like mouse movements and scrolling
    """
    
    def __init__(self):
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
    
    async def start(self):
        """Initialize the stealth browser."""
        self.playwright = await async_playwright().start()
        
        # Use random viewport to avoid fingerprinting
        viewports = [
            {"width": 1920, "height": 1080},
            {"width": 1366, "height": 768},
            {"width": 1536, "height": 864},
            {"width": 1440, "height": 900},
            {"width": 1280, "height": 720},
        ]
        viewport = random.choice(viewports)
        
        # Launch browser with stealth settings
        self.browser = await self.playwright.chromium.launch(
            headless=True,  # Run without GUI
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-infobars",
                "--window-position=0,0",
                f"--window-size={viewport['width']},{viewport['height']}",
            ]
        )
        
        # Create a context with realistic settings
        self.context = await self.browser.new_context(
            viewport=viewport,
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            locale="en-US",
            timezone_id="America/New_York",
            permissions=["geolocation"],
            geolocation={"latitude": 40.7128, "longitude": -74.0060},
            color_scheme="light",
        )
        
        # Inject stealth scripts to mask automation
        await self.context.add_init_script("""
            // Override navigator.webdriver
            Object.defineProperty(navigator, 'webdriver', {
                get: () => false,
            });
            
            // Override chrome detection
            window.chrome = {
                runtime: {},
            };
            
            // Override permissions
            const originalQuery = window.navigator.permissions.query;
            window.navigator.permissions.query = (parameters) => (
                parameters.name === 'notifications' ?
                    Promise.resolve({ state: Notification.permission }) :
                    originalQuery(parameters)
            );
            
            // Override plugins to look real
            Object.defineProperty(navigator, 'plugins', {
                get: () => [1, 2, 3, 4, 5],
            });
            
            // Override languages
            Object.defineProperty(navigator, 'languages', {
                get: () => ['en-US', 'en'],
            });
        """)
        
        logger.info("stealth_browser_started", viewport=viewport)
    
    async def fetch_page(self, url: str, wait_for_selector: str = None) -> Optional[str]:
        """
        Fetch a page with human-like behavior.
        
        Args:
            url: The URL to navigate to
            wait_for_selector: Optional CSS selector to wait for before extracting
        
        Returns:
            Page HTML content, or None on failure
        """
        page = await self.context.new_page()
        
        try:
            # Navigate with human-like timing
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            
            # Random wait to let JS render
            await asyncio.sleep(random.uniform(2, 5))
            
            # Scroll down to trigger lazy-loaded content
            await self._human_scroll(page)
            
            # Wait for specific selector if needed
            if wait_for_selector:
                try:
                    await page.wait_for_selector(wait_for_selector, timeout=10000)
                except Exception:
                    logger.warning("selector_timeout", url=url, selector=wait_for_selector)
            
            # Get the full page HTML
            content = await page.content()
            logger.info("stealth_fetch_success", url=url)
            return content
            
        except Exception as e:
            logger.error("stealth_fetch_error", url=url, error=str(e))
            return None
        finally:
            await page.close()
    
    async def _human_scroll(self, page: Page):
        """Simulate human-like scrolling behavior."""
        for _ in range(random.randint(2, 5)):
            scroll_amount = random.randint(200, 600)
            await page.evaluate(f"window.scrollBy(0, {scroll_amount})")
            await asyncio.sleep(random.uniform(0.5, 1.5))
    
    async def stop(self):
        """Close the browser and cleanup."""
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
        logger.info("stealth_browser_stopped")
