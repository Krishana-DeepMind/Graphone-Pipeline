"""
base_scraper.py — Abstract base class for all scrapers.
Provides common functionality: async HTTP, retries, rate limiting, logging.
"""
import asyncio
import aiohttp
import random
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from aiolimiter import AsyncLimiter
from src.logger import get_logger
from src.config import Config


class BaseScraper(ABC):
    """Base class for all scrapers. Handles HTTP, retries, concurrency."""
    
    def __init__(self, name: str, max_concurrent: int = None):
        self.name = name
        self.logger = get_logger(f"scraper.{name}")
        self.max_concurrent = max_concurrent or Config.MAX_CONCURRENT_REQUESTS
        self.semaphore = asyncio.Semaphore(self.max_concurrent)
        self.rate_limiter = AsyncLimiter(max_rate=10, time_period=1)  # 10 req/sec
        self.results: List[Dict[str, Any]] = []
        self.errors: List[Dict[str, Any]] = []
        
        # Rotate User-Agents to avoid detection
        self.user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:128.0) Gecko/20100101 Firefox/128.0",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Safari/605.1.15",
        ]
    
    def _get_headers(self, accept_type: str = "html") -> Dict[str, str]:
        """Generate randomized headers to avoid bot detection."""
        accept_header = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
        if accept_type == "json":
            accept_header = "application/json, text/plain, */*"
        elif accept_type == "xml":
            accept_header = "application/rss+xml, application/rdf+xml;q=0.8, application/atom+xml;q=0.6, application/xml;q=0.4, text/xml;q=0.4"
            
        return {
            "User-Agent": random.choice(self.user_agents),
            "Accept": accept_header,
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Cache-Control": "max-age=0",
        }
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type((aiohttp.ClientError, asyncio.TimeoutError)),
    )
    async def fetch_url(self, session: aiohttp.ClientSession, url: str, accept_type: str = "html", override_headers: Dict[str, str] = None) -> Optional[str]:
        """Fetch a URL with retries, rate limiting, and error handling."""
        async with self.semaphore:
            async with self.rate_limiter:
                try:
                    # Add random delay to mimic human behavior
                    await asyncio.sleep(random.uniform(0.5, 2.0))
                    
                    timeout = aiohttp.ClientTimeout(total=Config.REQUEST_TIMEOUT)
                    headers = override_headers if override_headers is not None else self._get_headers(accept_type)
                    async with session.get(url, headers=headers, timeout=timeout) as response:
                        if response.status == 200:
                            self.logger.info("fetch_success", url=url, status=200)
                            return await response.text()
                        elif response.status == 429:
                            # Rate limited — wait and retry
                            retry_after = int(response.headers.get("Retry-After", 60))
                            self.logger.warning("rate_limited", url=url, retry_after=retry_after)
                            await asyncio.sleep(retry_after)
                            raise aiohttp.ClientError(f"Rate limited: {url}")
                        elif response.status == 403:
                            self.logger.warning("access_denied", url=url, status=403)
                            self.errors.append({"url": url, "error": "403 Forbidden"})
                            return None
                        else:
                            self.logger.warning("unexpected_status", url=url, status=response.status)
                            self.errors.append({"url": url, "error": f"HTTP {response.status}"})
                            return None
                except Exception as e:
                    self.logger.error("fetch_error", url=url, error=str(e))
                    raise
    
    @abstractmethod
    async def scrape(self) -> List[Dict[str, Any]]:
        """Main scrape method. Must be implemented by each scraper."""
        pass
    
    @abstractmethod
    def parse(self, html: str, url: str) -> List[Dict[str, Any]]:
        """Parse HTML into structured records. Must be implemented by each scraper."""
        pass
    
    async def run(self) -> List[Dict[str, Any]]:
        """Run the scraper with a shared session."""
        self.logger.info("scraper_starting", scraper=self.name)
        
        connector = aiohttp.TCPConnector(limit=self.max_concurrent)
        async with aiohttp.ClientSession(connector=connector) as session:
            self.session = session
            results = await self.scrape()
        
        self.logger.info(
            "scraper_complete",
            scraper=self.name,
            total_results=len(results),
            total_errors=len(self.errors)
        )
        return results
