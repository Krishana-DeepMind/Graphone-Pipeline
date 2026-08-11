"""
news_scraper.py — Scrapes AI news from 5 sources.
CRITICAL: All news must be from the last 24 hours.
"""
import asyncio
import re
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any
from bs4 import BeautifulSoup
from dateutil import parser as date_parser
from src.scrapers.base_scraper import BaseScraper
from src.logger import get_logger
from src.config import Config


class NewsScraper(BaseScraper):
    """Scrapes fresh AI news (last 24 hours) from 5 sources."""
    
    def __init__(self):
        super().__init__(name="news_scraper", max_concurrent=5)
        self.logger = get_logger("scraper.news")
        self.freshness_cutoff = datetime.now(timezone.utc) - timedelta(hours=Config.FRESHNESS_HOURS)
        
        # RSS feeds are the most reliable way to get structured news data
        self.rss_sources = {
            "TechCrunch AI": "https://techcrunch.com/category/artificial-intelligence/feed/",
            "VentureBeat AI": "https://venturebeat.com/category/ai/feed/",
            "The Verge AI": "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
            "Ars Technica AI": "https://feeds.arstechnica.com/arstechnica/technology-lab",
            "Google News AI": "https://news.google.com/rss/search?q=artificial+intelligence&hl=en-US&gl=US&ceid=US:en",
        }
        
        self.html_sources = {
            "MIT Tech Review AI": "https://www.technologyreview.com/topic/artificial-intelligence/",
        }
    
    async def scrape(self) -> List[Dict[str, Any]]:
        """Scrape all news sources for 24-hour fresh content."""
        all_results = []
        
        # Scrape RSS feeds
        rss_tasks = [
            self._scrape_rss(name, url) 
            for name, url in self.rss_sources.items()
        ]
        
        # Scrape HTML sources
        html_tasks = [
            self._scrape_html_source(name, url)
            for name, url in self.html_sources.items()
        ]
        
        all_tasks = rss_tasks + html_tasks
        results = await asyncio.gather(*all_tasks, return_exceptions=True)
        
        for result in results:
            if isinstance(result, Exception):
                self.logger.error("news_source_error", error=str(result))
            elif isinstance(result, list):
                all_results.extend(result)
        
        # Filter: ONLY keep items from last 24 hours
        fresh_results = self._filter_fresh(all_results)
        self.logger.info("news_complete", total=len(all_results), fresh=len(fresh_results))
        
        return fresh_results
    
    async def _scrape_rss(self, source_name: str, rss_url: str) -> List[Dict[str, Any]]:
        """Parse an RSS/Atom feed for news articles."""
        results = []
        xml_text = await self.fetch_url(self.session, rss_url, accept_type="xml")
        
        if xml_text is None:
            return results
        
        soup = BeautifulSoup(xml_text, "lxml-xml")
        
        # Handle both RSS <item> and Atom <entry> formats
        items = soup.find_all("item") or soup.find_all("entry")
        
        for item in items:
            try:
                title = item.find("title")
                link = item.find("link")
                pub_date = item.find("pubDate") or item.find("published") or item.find("updated")
                description = item.find("description") or item.find("summary") or item.find("content")
                
                # Parse the publication date
                published_date = None
                if pub_date:
                    try:
                        published_date = date_parser.parse(pub_date.get_text(strip=True))
                        if published_date.tzinfo is None:
                            published_date = published_date.replace(tzinfo=timezone.utc)
                    except Exception:
                        published_date = None
                
                # Get the link URL (RSS vs Atom format difference)
                article_url = ""
                if link:
                    article_url = link.get("href", "") or link.get_text(strip=True)
                
                record = {
                    "schemaVersion": "1.0",
                    "recordType": "NEWS",
                    "source": {
                        "name": source_name,
                        "url": article_url
                    },
                    "content": {
                        "title": title.get_text(strip=True) if title else "",
                        "publishedDate": published_date.isoformat() if published_date else "",
                        "fullText": self._clean_html(description.get_text(strip=True) if description else ""),
                        "url": article_url,
                    },
                    "collectedAt": datetime.now(timezone.utc).isoformat(),
                    "_parsed_date": published_date,  # Internal field for filtering
                }
                results.append(record)
            except Exception as e:
                self.logger.warning("rss_parse_error", source=source_name, error=str(e))
                continue
        
        self.logger.info("rss_scraped", source=source_name, count=len(results))
        return results
    
    async def _scrape_html_source(self, source_name: str, url: str) -> List[Dict[str, Any]]:
        """Scrape news from an HTML page (for sources without RSS)."""
        results = []
        html = await self.fetch_url(self.session, url)
        
        if html is None:
            return results
        
        soup = BeautifulSoup(html, "lxml")
        articles = soup.select("article, .article-card, .story, [data-testid='article']")
        
        for article in articles:
            try:
                title = article.select_one("h2, h3, .headline")
                link = article.select_one("a[href]")
                date_elem = article.select_one("time, .date, .timestamp")
                summary = article.select_one("p, .summary, .excerpt")
                
                # Parse date
                published_date = None
                if date_elem:
                    date_str = date_elem.get("datetime", "") or date_elem.get_text(strip=True)
                    published_date = self._normalize_date(date_str)
                
                article_url = link.get("href", "") if link else ""
                if article_url and not article_url.startswith("http"):
                    article_url = url.rstrip("/") + article_url
                
                if title:
                    record = {
                        "schemaVersion": "1.0",
                        "recordType": "NEWS",
                        "source": {
                            "name": source_name,
                            "url": article_url
                        },
                        "content": {
                            "title": title.get_text(strip=True),
                            "publishedDate": published_date.isoformat() if published_date else "",
                            "fullText": summary.get_text(strip=True) if summary else "",
                            "url": article_url,
                        },
                        "collectedAt": datetime.now(timezone.utc).isoformat(),
                        "_parsed_date": published_date,
                    }
                    results.append(record)
            except Exception as e:
                self.logger.warning("html_news_parse_error", error=str(e))
                continue
        
        return results
    
    def _normalize_date(self, date_string: str) -> datetime:
        """
        Normalize various date formats including relative dates.
        Handles: "2 hours ago", "yesterday", "Aug 10, 2026", ISO formats, etc.
        """
        if not date_string:
            return None
        
        date_string = date_string.strip().lower()
        now = datetime.now(timezone.utc)
        
        # Handle relative dates like "2 hours ago", "3 minutes ago"
        relative_patterns = [
            (r"(\d+)\s*minute[s]?\s*ago", lambda m: now - timedelta(minutes=int(m.group(1)))),
            (r"(\d+)\s*hour[s]?\s*ago", lambda m: now - timedelta(hours=int(m.group(1)))),
            (r"(\d+)\s*day[s]?\s*ago", lambda m: now - timedelta(days=int(m.group(1)))),
            (r"yesterday", lambda m: now - timedelta(days=1)),
            (r"just now|moments ago", lambda m: now),
        ]
        
        for pattern, resolver in relative_patterns:
            match = re.search(pattern, date_string)
            if match:
                return resolver(match)
        
        # Try standard date parsing
        try:
            parsed = date_parser.parse(date_string, fuzzy=True)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed
        except Exception:
            return None
    
    def _filter_fresh(self, records: List[Dict]) -> List[Dict]:
        """Filter to only include records from the last 24 hours."""
        fresh = []
        for record in records:
            parsed_date = record.pop("_parsed_date", None)
            if parsed_date and parsed_date >= self.freshness_cutoff:
                fresh.append(record)
            elif parsed_date is None:
                # If we couldn't parse the date, include it with a warning
                self.logger.warning("unknown_date", title=record.get("content", {}).get("title", ""))
                fresh.append(record)
        return fresh
    
    def _clean_html(self, text: str) -> str:
        """Remove HTML tags from text."""
        return re.sub(r"<[^>]+>", "", text).strip()
    
    def parse(self, html: str, url: str) -> List[Dict[str, Any]]:
        return []
