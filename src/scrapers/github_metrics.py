"""
github_metrics.py — Fetches GitHub stars for repos.
Provides a reusable utility for enriching any record with live GitHub star counts.
"""
import re
import json
import asyncio
from typing import Optional, Dict
import aiohttp
from src.logger import get_logger

logger = get_logger("github_metrics")


class GitHubMetricsFetcher:
    """Fetches live GitHub repository metrics (stars, forks, etc.)."""

    GITHUB_API_BASE = "https://api.github.com/repos"

    def __init__(self, max_concurrent: int = 5):
        self.semaphore = asyncio.Semaphore(max_concurrent)

    @staticmethod
    def extract_owner_repo(github_url: str) -> Optional[tuple]:
        """Extract (owner, repo) from a GitHub URL."""
        if not github_url:
            return None
        match = re.search(r"github\.com/([^/]+)/([^/\?#]+)", github_url)
        if match:
            owner = match.group(1)
            repo = match.group(2).rstrip(".git")
            return owner, repo
        return None

    async def fetch_stars(self, session: aiohttp.ClientSession, github_url: str) -> Optional[int]:
        """Fetch the current star count for a GitHub repository."""
        parsed = self.extract_owner_repo(github_url)
        if not parsed:
            return None

        owner, repo = parsed
        api_url = f"{self.GITHUB_API_BASE}/{owner}/{repo}"

        async with self.semaphore:
            try:
                async with session.get(api_url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        stars = data.get("stargazers_count", 0)
                        logger.info("github_stars_fetched", repo=f"{owner}/{repo}", stars=stars)
                        return stars
                    elif resp.status == 403:
                        logger.warning("github_rate_limited", repo=f"{owner}/{repo}")
                        return None
                    else:
                        logger.warning("github_fetch_failed", repo=f"{owner}/{repo}", status=resp.status)
                        return None
            except Exception as e:
                logger.error("github_fetch_error", repo=f"{owner}/{repo}", error=str(e))
                return None

    async def enrich_records(self, session: aiohttp.ClientSession, records: list, github_url_key: str = "content.github_url") -> list:
        """Enrich a list of records with live GitHub star counts."""
        for record in records:
            # Navigate nested key
            keys = github_url_key.split(".")
            value = record
            for k in keys:
                if isinstance(value, dict):
                    value = value.get(k)
                else:
                    value = None
                    break

            if value and isinstance(value, str):
                stars = await self.fetch_stars(session, value)
                if stars is not None:
                    # Set github_stars in the content
                    if "content" in record and isinstance(record["content"], dict):
                        record["content"]["github_stars"] = stars

                await asyncio.sleep(1)  # Respect GitHub rate limits

        return records
