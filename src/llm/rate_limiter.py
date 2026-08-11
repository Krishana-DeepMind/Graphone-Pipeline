"""
rate_limiter.py — Handles rate limiting with exponential backoff and jitter.
Prevents 429 Too Many Requests errors across all LLM providers.
"""
import asyncio
import random
import time
from typing import Dict
from src.logger import get_logger
from src.config import Config

logger = get_logger("rate_limiter")


class AdaptiveRateLimiter:
    """
    Rate limiter that adapts to provider limits.
    Uses token bucket algorithm with exponential backoff on 429s.
    """
    
    def __init__(self, name: str, rpm: int):
        self.name = name
        self.rpm = rpm
        self.interval = 60.0 / rpm  # Seconds between requests
        self.last_request_time = 0.0
        self.consecutive_429s = 0
        self.lock = asyncio.Lock()
    
    async def acquire(self):
        """Wait until we can make a request without exceeding rate limits."""
        async with self.lock:
            now = time.time()
            elapsed = now - self.last_request_time
            
            # Calculate wait time with backoff for recent 429s
            base_wait = max(0, self.interval - elapsed)
            
            if self.consecutive_429s > 0:
                # Exponential backoff: 2^n * base_interval + random jitter
                backoff = min(300, (2 ** self.consecutive_429s) * self.interval)
                jitter = random.uniform(0, backoff * 0.3)
                base_wait = backoff + jitter
                logger.warning(
                    "rate_limit_backoff",
                    provider=self.name,
                    backoff_seconds=round(base_wait, 1),
                    consecutive_429s=self.consecutive_429s
                )
            
            if base_wait > 0:
                await asyncio.sleep(base_wait)
            
            self.last_request_time = time.time()
    
    def report_success(self):
        """Report a successful request — resets backoff."""
        self.consecutive_429s = 0
    
    def report_429(self):
        """Report a 429 error — increases backoff."""
        self.consecutive_429s += 1
        logger.warning(
            "rate_limit_hit",
            provider=self.name,
            consecutive_429s=self.consecutive_429s
        )
    
    def report_error(self):
        """Report a non-429 error — slight backoff increase."""
        self.consecutive_429s = min(self.consecutive_429s + 1, 2)


class RateLimiterPool:
    """Manages rate limiters for all LLM providers."""
    
    def __init__(self):
        self.limiters: Dict[str, AdaptiveRateLimiter] = {
            "gemini": AdaptiveRateLimiter("gemini", Config.GEMINI_RPM),
            "groq": AdaptiveRateLimiter("groq", Config.GROQ_RPM),
        }
    
    def get(self, provider: str) -> AdaptiveRateLimiter:
        return self.limiters.get(provider)
