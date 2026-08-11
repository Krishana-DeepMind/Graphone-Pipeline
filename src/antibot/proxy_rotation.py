"""
proxy_rotation.py — Proxy and header rotation strategies.
Documents the approach for scaling to 500K+ records.

NOTE: For the demo, we use FREE strategies (rotation, delays, stealth).
For production at scale, paid proxies would be needed.
"""
import random
from typing import Dict, List


# FREE strategies for anti-bot navigation
ANTI_BOT_STRATEGIES = {
    "header_rotation": {
        "description": "Rotate User-Agent, Accept-Language, and other headers per request",
        "effectiveness": "Medium — works against basic bot detection",
        "cost": "Free",
    },
    "request_delays": {
        "description": "Random delays between 1-5 seconds between requests",
        "effectiveness": "High — mimics human behavior",
        "cost": "Free (costs time)",
    },
    "stealth_browser": {
        "description": "Playwright with anti-detection patches",
        "effectiveness": "High — bypasses Cloudflare basic, Datadome",
        "cost": "Free",
    },
    "session_rotation": {
        "description": "Rotate cookies/sessions periodically",
        "effectiveness": "Medium",
        "cost": "Free",
    },
    "respect_robots_txt": {
        "description": "Check and respect robots.txt (ethical + reduces blocks)",
        "effectiveness": "Preventive",
        "cost": "Free",
    },
}


# FOR PRODUCTION SCALE (500K+) - Document these strategies:
PRODUCTION_STRATEGIES = {
    "residential_proxies": {
        "description": "Use residential proxy networks (BrightData, Oxylabs)",
        "effectiveness": "Very High — IPs look like real users",
        "cost": "$10-50/GB",
    },
    "captcha_solving": {
        "description": "Integrate 2Captcha or Anti-Captcha for CAPTCHA solving",
        "cost": "$1-3 per 1000 CAPTCHAs",
    },
    "distributed_scraping": {
        "description": "Run scrapers across multiple cloud instances",
        "cost": "Variable (cloud compute costs)",
    },
    "api_first": {
        "description": "Always prefer official APIs over scraping when available",
        "cost": "Free to affordable",
    },
}


class HeaderRotator:
    """Generates randomized but realistic HTTP headers."""
    
    USER_AGENTS = [
        # Chrome on Windows
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
        # Chrome on Mac
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        # Firefox
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:128.0) Gecko/20100101 Firefox/128.0",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:128.0) Gecko/20100101 Firefox/128.0",
        # Safari
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
        # Edge
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36 Edg/126.0.0.0",
    ]
    
    ACCEPT_LANGUAGES = [
        "en-US,en;q=0.9",
        "en-GB,en;q=0.9",
        "en-US,en;q=0.9,fr;q=0.8",
        "en-US,en;q=0.9,de;q=0.8",
    ]
    
    @classmethod
    def get_headers(cls) -> Dict[str, str]:
        """Generate a set of randomized, realistic headers."""
        return {
            "User-Agent": random.choice(cls.USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": random.choice(cls.ACCEPT_LANGUAGES),
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Cache-Control": "max-age=0",
        }
