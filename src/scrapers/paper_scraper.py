"""
paper_scraper.py — Scrapes AI research papers from Arxiv and PapersWithCode.
Also fetches live GitHub stars for associated repositories.
"""
import asyncio
import json
import re
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
from bs4 import BeautifulSoup
from src.scrapers.base_scraper import BaseScraper
from src.logger import get_logger


class PaperScraper(BaseScraper):
    """Scrapes AI research papers and correlates them with GitHub metrics."""
    
    def __init__(self):
        super().__init__(name="paper_scraper", max_concurrent=5)
        self.logger = get_logger("scraper.papers")
    
    async def scrape(self) -> List[Dict[str, Any]]:
        """Scrape papers from Arxiv API and PapersWithCode."""
        all_results = []
        
        tasks = [
            self._scrape_arxiv_api(),
        ]
        
        source_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for result in source_results:
            if isinstance(result, Exception):
                self.logger.error("paper_source_failed", error=str(result))
            elif isinstance(result, list):
                all_results.extend(result)
        
        # Now fetch GitHub stars for all papers that have repos
        all_results = await self._enrich_with_github_stars(all_results)
        
        return all_results
    
    async def _scrape_arxiv_api(self) -> List[Dict[str, Any]]:
        """
        Scrape Arxiv papers using the FREE Arxiv API.
        The API returns XML with paper metadata.
        
        API Docs: https://info.arxiv.org/help/api/index.html
        Rate limit: ~1 request per 3 seconds
        """
        results = []
        base_url = "http://export.arxiv.org/api/query"
        
        # Search for AI/ML papers across multiple subcategories
        categories = [
            "cs.AI",   # Artificial Intelligence
            "cs.LG",   # Machine Learning
            "cs.CL",   # Computation and Language (NLP)
            "cs.CV",   # Computer Vision
            "cs.NE",   # Neural and Evolutionary Computing
        ]
        
        for category in categories:
            for start in range(0, 250, 100):  # ~250 papers per category = 1250 total
                query = f"cat:{category}"
                url = (
                    f"{base_url}?"
                    f"search_query={query}&"
                    f"start={start}&"
                    f"max_results=100&"
                    f"sortBy=submittedDate&"
                    f"sortOrder=descending"
                )
                
                xml_text = await self.fetch_url(self.session, url)
                
                if xml_text is None:
                    continue
                
                parsed = self._parse_arxiv_xml(xml_text)
                results.extend(parsed)
                
                self.logger.info("arxiv_progress", category=category, start=start, total=len(results))
                
                # Arxiv asks for delay between requests, 5s to be safe
                await asyncio.sleep(5)
        
        return results
    
    def _parse_arxiv_xml(self, xml_text: str) -> List[Dict[str, Any]]:
        """Parse Arxiv API XML response into structured records."""
        soup = BeautifulSoup(xml_text, "lxml-xml")  # Use XML parser
        entries = soup.find_all("entry")
        results = []
        
        for entry in entries:
            try:
                title = entry.find("title").get_text(strip=True) if entry.find("title") else ""
                
                # Get all authors
                authors = []
                for author in entry.find_all("author"):
                    name = author.find("name")
                    if name:
                        authors.append(name.get_text(strip=True))
                
                # Get the arxiv URL
                paper_url = ""
                for link in entry.find_all("link"):
                    if link.get("title") == "pdf":
                        paper_url = link.get("href", "")
                        break
                if not paper_url:
                    id_elem = entry.find("id")
                    paper_url = id_elem.get_text(strip=True) if id_elem else ""
                
                # Get published date
                published = entry.find("published")
                published_date = published.get_text(strip=True) if published else ""
                
                # Get summary/abstract
                summary = entry.find("summary")
                abstract = summary.get_text(strip=True) if summary else ""
                
                # Extract GitHub URL if present in abstract
                github_url = None
                github_match = re.search(r"(https?://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)", abstract)
                if github_match:
                    github_url = github_match.group(1).rstrip('.')
                
                record = {
                    "schemaVersion": "1.0",
                    "recordType": "RESEARCH_PAPER",
                    "source": {
                        "name": "Arxiv",
                        "url": paper_url
                    },
                    "content": {
                        "title": title,
                        "authors": authors,
                        "paper_url": paper_url,
                        "github_url": github_url,     # Enriched from abstract
                        "github_stars": None,   # Will be fetched later
                        "published_date": published_date,
                        "abstract": abstract[:500],  # Truncate long abstracts
                    },
                    "collectedAt": datetime.now(timezone.utc).isoformat()
                }
                results.append(record)
            except Exception as e:
                self.logger.warning("arxiv_parse_error", error=str(e))
                continue
        
        return results
    

    async def _enrich_with_github_stars(self, papers: List[Dict]) -> List[Dict]:
        """
        Fetch current GitHub stars for papers that have GitHub URLs.
        Uses the FREE GitHub API (unauthenticated: 60 req/hour).
        
        Tip: Create a GitHub Personal Access Token for 5,000 req/hour.
        """
        for paper in papers:
            github_url = paper.get("content", {}).get("github_url")
            
            if not github_url or paper.get("content", {}).get("github_stars") is not None:
                continue
            
            try:
                # Extract owner/repo from GitHub URL
                match = re.search(r"github\.com/([^/]+)/([^/]+)", github_url)
                if not match:
                    continue
                
                owner, repo = match.groups()
                repo = repo.rstrip(".git")
                
                api_url = f"https://api.github.com/repos/{owner}/{repo}"
                json_text = await self.fetch_url(self.session, api_url)
                
                if json_text:
                    data = json.loads(json_text)
                    paper["content"]["github_stars"] = data.get("stargazers_count", 0)
                    self.logger.info("github_stars_fetched", repo=f"{owner}/{repo}", stars=data.get("stargazers_count", 0))
                
                await asyncio.sleep(1)  # GitHub rate limit
            except Exception as e:
                self.logger.warning("github_stars_error", url=github_url, error=str(e))
                continue
        
        return papers
    
    def parse(self, html: str, url: str) -> List[Dict[str, Any]]:
        """Not used directly — parsing is done in source-specific methods."""
        return []
