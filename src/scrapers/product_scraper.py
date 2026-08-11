"""
product_scraper.py — Scrapes AI product data from free directories and GitHub curated lists.
Targets: 1,000+ unique product records.
"""
import asyncio
import re
from datetime import datetime, timezone
from typing import List, Dict, Any
from src.scrapers.base_scraper import BaseScraper
from src.logger import get_logger


class ProductScraper(BaseScraper):
    """Scrapes AI product data from reliable curated GitHub lists."""
    
    def __init__(self):
        super().__init__(name="product_scraper", max_concurrent=5)
        self.logger = get_logger("scraper.products")
    
    async def scrape(self) -> List[Dict[str, Any]]:
        """Scrape products from all sources."""
        all_results = []
        
        # We will use reliable static curated lists from GitHub to get 1000+ products
        tasks = [
            self._scrape_github_list(
                "AI Collection", 
                "https://raw.githubusercontent.com/ai-collection/ai-collection/main/README.md"
            ),
            self._scrape_github_list(
                "Awesome GenAI", 
                "https://raw.githubusercontent.com/steven2358/awesome-generative-ai/main/README.md"
            )
        ]
        
        source_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for result in source_results:
            if isinstance(result, Exception):
                self.logger.error("product_source_failed", error=str(result))
            elif isinstance(result, list):
                all_results.extend(result)
        
        # Deduplicate by URL
        seen_urls = set()
        unique_results = []
        for r in all_results:
            url = r["source"]["url"]
            if url not in seen_urls:
                seen_urls.add(url)
                unique_results.append(r)
                
        self.logger.info("product_scrape_complete", total=len(unique_results))
        return unique_results
    
    async def _scrape_github_list(self, source_name: str, url: str) -> List[Dict[str, Any]]:
        """Scrape AI tools from a GitHub markdown list."""
        results = []
        html = await self.fetch_url(self.session, url)
        
        if html is None:
            return results
        
        # Regex to match Markdown list items: - [Tool Name](URL) - Description
        # Or sometimes: * [Tool Name](URL) - Description
        # Or: - [Tool Name](URL) : Description
        pattern = r"^\s*[-*]\s+\[([^\]]+)\]\((http[^)]+)\)\s*[-:–—]\s*(.*)$"
        
        for line in html.split('\n'):
            match = re.match(pattern, line)
            if match:
                name, link, desc = match.groups()
                
                # Skip if it's clearly not a product
                if "github.com" in link and "awesome" in link.lower():
                    continue
                    
                # Clean up description (remove trailing dots, HTML tags)
                desc = re.sub(r'<[^>]+>', '', desc).strip()
                
                record = {
                    "schemaVersion": "1.0",
                    "recordType": "PRODUCT",
                    "source": {
                        "name": source_name,
                        "url": link
                    },
                    "content": {
                        "startupName": "",  # Entity resolution will try to fill this
                        "productName": name.strip(),
                        "description": desc,
                        "pricingModel": "FREE",  # Defaulting, since lists rarely have pricing
                    },
                    "collectedAt": datetime.now(timezone.utc).isoformat()
                }
                results.append(record)
                
        self.logger.info(f"{source_name}_parsed", total=len(results))
        return results
    
    def parse(self, html: str, url: str) -> List[Dict[str, Any]]:
        return []
