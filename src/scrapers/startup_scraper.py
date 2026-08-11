"""
startup_scraper.py — Scrapes AI startup data from multiple free sources.
Targets: 1,000+ unique startup records.
"""
import asyncio
import json
from datetime import datetime, timezone
from typing import List, Dict, Any
from bs4 import BeautifulSoup
from src.scrapers.base_scraper import BaseScraper
from src.logger import get_logger


class StartupScraper(BaseScraper):
    """Scrapes AI startup data from free public directories."""
    
    def __init__(self):
        super().__init__(name="startup_scraper", max_concurrent=5)
        self.logger = get_logger("scraper.startup")
        
        self.sources = {
            "f6s": {
                "base_url": "https://www.f6s.com/companies/ai/co",
                "paginated": True,
                "page_param": "page",
                "max_pages": 50,
            },
            "ycombinator": {
                "base_url": "https://www.ycombinator.com/companies",
                "paginated": True,
            },
        }
    
    async def scrape(self) -> List[Dict[str, Any]]:
        """Scrape startups from all configured sources concurrently."""
        all_results = []
        
        # Run all source scrapers concurrently
        tasks = [
            self._scrape_yc_api(),
            self._scrape_f6s(),
        ]
        
        source_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for result in source_results:
            if isinstance(result, Exception):
                self.logger.error("source_failed", error=str(result))
            elif isinstance(result, list):
                all_results.extend(result)
        
        self.logger.info("startup_scrape_complete", total=len(all_results))
        return all_results
    

    
    async def _scrape_yc_api(self) -> List[Dict[str, Any]]:
        """Scrape Y Combinator companies via their public API."""
        results = []
        tags = ["Artificial+Intelligence", "Machine+Learning", "Deep+Learning", "NLP", "Generative+AI"]
        
        for tag in tags:
            for page in range(1, 20):
                url = f"https://api.ycombinator.com/v0.1/companies?tags={tag}&page={page}"
                
                try:
                    html = await self.fetch_url(self.session, url, accept_type="json")
                    if html is None:
                        break
                    
                    data = json.loads(html)
                    companies = data.get("companies", [])
                    
                    if not companies:
                        break
                    
                    for company in companies:
                        record = {
                            "schemaVersion": "1.0",
                            "recordType": "STARTUP",
                            "source": {
                                "name": "Y Combinator",
                                "url": f"https://www.ycombinator.com/companies/{company.get('slug', '')}"
                            },
                            "content": {
                                "entityName": company.get("name", ""),
                                "data": {
                                    "description": company.get("oneLiner", ""),
                                    "location": ", ".join(company.get("locations", [])),
                                    "website": company.get("website", ""),
                                    "founded": company.get("batch", ""),
                                    "employeeCount": company.get("teamSize", None),
                                    "status": company.get("status", ""),
                                }
                            },
                            "collectedAt": datetime.now(timezone.utc).isoformat()
                        }
                        results.append(record)
                    
                    self.logger.info("yc_progress", tag=tag, page=page, total_so_far=len(results))
                except Exception as e:
                    self.logger.error("yc_error", tag=tag, page=page, error=str(e))
                    continue
                await asyncio.sleep(1)
        
        # Deduplicate
        seen = set()
        unique_results = []
        for r in results:
            name = r["content"]["entityName"]
            if name not in seen:
                seen.add(name)
                unique_results.append(r)
                
        return unique_results
    
    async def _scrape_f6s(self) -> List[Dict[str, Any]]:
        """Scrape startups from F6S directory."""
        results = []
        
        for page in range(1, self.sources["f6s"]["max_pages"] + 1):
            url = f"{self.sources['f6s']['base_url']}?page={page}"
            html = await self.fetch_url(self.session, url)
            
            if html is None:
                break
            
            parsed = self.parse_f6s(html, url)
            if not parsed:
                break
            
            results.extend(parsed)
            self.logger.info("f6s_progress", page=page, total_so_far=len(results))
            
            if len(results) >= 500:
                break
        
        return results
    
    def parse(self, html: str, url: str) -> List[Dict[str, Any]]:
        """Generic parse — dispatches to source-specific parsers."""
        if "f6s" in url:
            return self.parse_f6s(html, url)
        return []
    
    def parse_f6s(self, html: str, url: str) -> List[Dict[str, Any]]:
        """Parse F6S company listings."""
        soup = BeautifulSoup(html, "lxml")
        results = []
        
        company_cards = soup.select("div.company-item, div.result, a.entity-link")
        
        for card in company_cards:
            try:
                name = card.select_one("strong, h3, .name")
                description = card.select_one("p, .description, .headline")
                location = card.select_one(".location, .city")
                
                if name:
                    record = {
                        "schemaVersion": "1.0",
                        "recordType": "STARTUP",
                        "source": {
                            "name": "F6S",
                            "url": url
                        },
                        "content": {
                            "entityName": name.get_text(strip=True),
                            "data": {
                                "description": description.get_text(strip=True) if description else "",
                                "location": location.get_text(strip=True) if location else "",
                            }
                        },
                        "collectedAt": datetime.now(timezone.utc).isoformat()
                    }
                    results.append(record)
            except Exception as e:
                self.logger.warning("f6s_parse_error", error=str(e))
                continue
        
        return results
