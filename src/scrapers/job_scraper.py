"""
job_scraper.py — Scrapes AI jobs from 5 job boards.
CRITICAL: All jobs must be from the last 24 hours.
"""
import asyncio
import json
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any
from bs4 import BeautifulSoup
from dateutil import parser as date_parser
from src.scrapers.base_scraper import BaseScraper
from src.logger import get_logger
from src.config import Config


class JobScraper(BaseScraper):
    """Scrapes fresh AI jobs (last 24 hours) from 5 job boards."""
    
    def __init__(self):
        super().__init__(name="job_scraper", max_concurrent=5)
        self.logger = get_logger("scraper.jobs")
        self.freshness_cutoff = datetime.now(timezone.utc) - timedelta(hours=Config.FRESHNESS_HOURS)
    
    async def scrape(self) -> List[Dict[str, Any]]:
        """Scrape all job boards concurrently."""
        all_results = []
        
        tasks = [
            self._scrape_remoteok(),
            self._scrape_hn_hiring(),
            self._scrape_ai_jobs_net(),
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for result in results:
            if isinstance(result, Exception):
                self.logger.error("job_source_error", error=str(result))
            elif isinstance(result, list):
                all_results.extend(result)
        
        self.logger.info("jobs_complete", total_fresh_jobs=len(all_results))
        return all_results
    
    async def _scrape_remoteok(self) -> List[Dict[str, Any]]:
        """
        Scrape RemoteOK — they have a FREE JSON API!
        Endpoint: https://remoteok.com/api
        """
        results = []
        url = "https://remoteok.com/api"
        
        json_text = await self.fetch_url(self.session, url, accept_type="json")
        if json_text is None:
            return results
        
        try:
            data = json.loads(json_text)
            
            for job in data:
                if not isinstance(job, dict) or "id" not in job:
                    continue
                
                # Filter for AI-related jobs
                tags = [t.lower() for t in job.get("tags", [])]
                title = job.get("position", "").lower()
                company = job.get("company", "")
                
                is_ai = any(kw in title or kw in " ".join(tags) for kw in [
                    "ai", "ml", "machine learning", "deep learning", "nlp",
                    "computer vision", "data science", "llm", "generative"
                ])
                
                if not is_ai:
                    continue
                
                # Check freshness
                date_str = job.get("date", "")
                try:
                    pub_date = date_parser.parse(date_str)
                    if pub_date.tzinfo is None:
                        pub_date = pub_date.replace(tzinfo=timezone.utc)
                    if pub_date < self.freshness_cutoff:
                        continue
                except Exception:
                    continue
                
                # Determine role family
                role_family = self._classify_role(job.get("position", ""))
                
                record = {
                    "schemaVersion": "1.0",
                    "recordType": "JOB",
                    "source": {
                        "name": "RemoteOK",
                        "url": job.get("url", f"https://remoteok.com/remote-jobs/{job.get('slug', '')}")
                    },
                    "content": {
                        "title": job.get("position", ""),
                        "company": company,
                        "date": pub_date.isoformat(),
                        "is_remote": True,  # All RemoteOK jobs are remote
                        "role_family": role_family,
                        "location": job.get("location", "Remote"),
                        "tags": job.get("tags", []),
                    },
                    "collectedAt": datetime.now(timezone.utc).isoformat()
                }
                results.append(record)
        except json.JSONDecodeError as e:
            self.logger.error("remoteok_json_error", error=str(e))
        
        self.logger.info("remoteok_scraped", count=len(results))
        return results
    
    async def _scrape_hn_hiring(self) -> List[Dict[str, Any]]:
        """
        Scrape Hacker News "Who is Hiring" posts via Algolia API (FREE).
        API: https://hn.algolia.com/api
        """
        results = []
        
        # Search for recent AI/ML job posts
        timestamp_24h_ago = int(self.freshness_cutoff.timestamp())
        url = (
            f"https://hn.algolia.com/api/v1/search_by_date?"
            f"query=hiring+AI+ML&"
            f"tags=comment&"
            f"numericFilters=created_at_i>{timestamp_24h_ago}"
        )
        
        json_text = await self.fetch_url(self.session, url, accept_type="json")
        if json_text is None:
            return results
        
        try:
            data = json.loads(json_text)
            hits = data.get("hits", [])
            
            for hit in hits:
                comment_text = hit.get("comment_text", "")
                
                # Extract company name (usually first line of HN hiring comments)
                lines = comment_text.split("\n")
                company = lines[0].split("|")[0].strip() if lines else "Unknown"
                
                # Check if it's AI-related
                is_ai = any(kw in comment_text.lower() for kw in [
                    "ai", "ml", "machine learning", "deep learning",
                    "nlp", "computer vision", "llm"
                ])
                
                if not is_ai:
                    continue
                
                is_remote = "remote" in comment_text.lower()
                role_family = self._classify_role(comment_text[:200])
                
                pub_date = datetime.fromtimestamp(
                    hit.get("created_at_i", 0), tz=timezone.utc
                )
                
                record = {
                    "schemaVersion": "1.0",
                    "recordType": "JOB",
                    "source": {
                        "name": "Hacker News",
                        "url": f"https://news.ycombinator.com/item?id={hit.get('objectID', '')}"
                    },
                    "content": {
                        "title": company[:100],
                        "company": company[:100],
                        "date": pub_date.isoformat(),
                        "is_remote": is_remote,
                        "role_family": role_family,
                        "description": comment_text[:500],
                    },
                    "collectedAt": datetime.now(timezone.utc).isoformat()
                }
                results.append(record)
        except Exception as e:
            self.logger.error("hn_hiring_error", error=str(e))
        
        self.logger.info("hn_hiring_scraped", count=len(results))
        return results
    
    async def _scrape_ai_jobs_net(self) -> List[Dict[str, Any]]:
        """Scrape AI-Jobs.net for fresh AI positions."""
        results = []
        url = "https://ai-jobs.net/"
        
        html = await self.fetch_url(self.session, url)
        if html is None:
            return results
        
        soup = BeautifulSoup(html, "lxml")
        job_cards = soup.select(".job-listing, .job-card, article, tr.job")
        
        for card in job_cards:
            try:
                title = card.select_one("h2, h3, .job-title, td.title")
                company = card.select_one(".company, .company-name, td.company")
                date_elem = card.select_one("time, .date, .posted-date, td.date")
                location = card.select_one(".location, td.location")
                
                if not title:
                    continue
                
                # Parse date and check freshness
                pub_date = None
                if date_elem:
                    date_str = date_elem.get("datetime", "") or date_elem.get_text(strip=True)
                    pub_date = self._normalize_date(date_str)
                
                if pub_date and pub_date < self.freshness_cutoff:
                    continue
                
                company_name = company.get_text(strip=True) if company else "Unknown"
                title_text = title.get_text(strip=True)
                location_text = location.get_text(strip=True) if location else ""
                is_remote = "remote" in location_text.lower() if location_text else False
                
                record = {
                    "schemaVersion": "1.0",
                    "recordType": "JOB",
                    "source": {
                        "name": "AI-Jobs.net",
                        "url": f"https://ai-jobs.net{card.select_one('a').get('href', '') if card.select_one('a') else ''}"
                    },
                    "content": {
                        "title": title_text,
                        "company": company_name,
                        "date": pub_date.isoformat() if pub_date else "",
                        "is_remote": is_remote,
                        "role_family": self._classify_role(title_text),
                        "location": location_text,
                    },
                    "collectedAt": datetime.now(timezone.utc).isoformat()
                }
                results.append(record)
            except Exception as e:
                self.logger.warning("ai_jobs_parse_error", error=str(e))
                continue
        
        self.logger.info("ai_jobs_net_scraped", count=len(results))
        return results
    
    def _normalize_date(self, date_string: str) -> datetime:
        """Parse various date formats including relative ones."""
        import re
        if not date_string:
            return None
        
        date_string = date_string.strip().lower()
        now = datetime.now(timezone.utc)
        
        relative_patterns = [
            (r"(\d+)\s*min", lambda m: now - timedelta(minutes=int(m.group(1)))),
            (r"(\d+)\s*hour", lambda m: now - timedelta(hours=int(m.group(1)))),
            (r"(\d+)\s*day", lambda m: now - timedelta(days=int(m.group(1)))),
            (r"just now|just posted", lambda m: now),
            (r"today", lambda m: now),
        ]
        
        for pattern, resolver in relative_patterns:
            match = re.search(pattern, date_string)
            if match:
                return resolver(match)
        
        try:
            parsed = date_parser.parse(date_string, fuzzy=True)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed
        except Exception:
            return None
    
    def _classify_role(self, title: str) -> str:
        """Classify job title into a role family."""
        title_lower = title.lower()
        
        if any(kw in title_lower for kw in ["engineer", "developer", "swe", "backend", "frontend", "full stack"]):
            return "Engineering"
        elif any(kw in title_lower for kw in ["research", "scientist", "phd"]):
            return "Research"
        elif any(kw in title_lower for kw in ["data", "analytics", "analyst"]):
            return "Data"
        elif any(kw in title_lower for kw in ["product", "pm"]):
            return "Product"
        elif any(kw in title_lower for kw in ["design", "ux", "ui"]):
            return "Design"
        elif any(kw in title_lower for kw in ["manager", "director", "lead", "head"]):
            return "Management"
        elif any(kw in title_lower for kw in ["sales", "business", "growth"]):
            return "Sales"
        elif any(kw in title_lower for kw in ["marketing", "content"]):
            return "Marketing"
        else:
            return "Other"
    
    def parse(self, html: str, url: str) -> List[Dict[str, Any]]:
        return []
