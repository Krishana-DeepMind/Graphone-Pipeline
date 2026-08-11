"""
llm_orchestrator.py — Multi-tier LLM extraction engine.
Fallback chain: Gemini Flash → Groq Llama 3
Handles 429s (rate limits) and 413s (payload too large) gracefully.
"""
import asyncio
import json
import re
from typing import Optional, Dict, Any, List
import google.generativeai as genai
from groq import AsyncGroq

from src.config import Config
from src.llm.chunking import clean_html_to_text, truncate_for_model, chunk_text
from src.llm.rate_limiter import RateLimiterPool
from src.logger import get_logger

logger = get_logger("llm_orchestrator")


class LLMOrchestrator:
    """
    Multi-tier LLM extraction engine.
    Tries providers in order: Gemini Flash → Groq Llama 3.
    If one fails (rate limit, error), it falls back to the next.
    """
    
    def __init__(self):
        self.rate_limiters = RateLimiterPool()
        
        # Initialize Gemini
        if Config.GEMINI_API_KEY:
            genai.configure(api_key=Config.GEMINI_API_KEY)
            self.gemini_model = genai.GenerativeModel("gemini-1.5-flash")
        else:
            self.gemini_model = None
        
        # Initialize Groq
        if Config.GROQ_API_KEY:
            self.groq_client = AsyncGroq(api_key=Config.GROQ_API_KEY)
        else:
            self.groq_client = None
        
        # Provider order for fallback chain
        self.providers = [
            ("gemini", self._call_gemini),
            ("groq", self._call_groq),
        ]
        
        # Stats tracking
        self.stats = {
            "gemini_calls": 0, "gemini_successes": 0, "gemini_failures": 0,
            "groq_calls": 0, "groq_successes": 0, "groq_failures": 0,
        }
    
    async def extract(self, raw_content: str, prompt_template: str) -> Optional[Dict[str, Any]]:
        """
        Extract structured data from raw content using the LLM fallback chain.
        
        Args:
            raw_content: Raw HTML or text to process
            prompt_template: The prompt template with {raw_text} placeholder
        
        Returns:
            Parsed JSON dict, or None if all providers fail
        """
        # Step 1: Clean and prepare the content
        clean_text = clean_html_to_text(raw_content)
        
        if not clean_text.strip():
            logger.warning("empty_content_after_cleaning")
            return None
        
        # Step 2: Try each provider in the fallback chain
        last_error = None
        
        for provider_name, provider_func in self.providers:
            try:
                # Wait for rate limit
                limiter = self.rate_limiters.get(provider_name)
                if limiter:
                    await limiter.acquire()
                
                # Truncate content for this specific model
                model_key = {
                    "gemini": "gemini-flash",
                    "groq": "groq-llama"
                }.get(provider_name, "groq-llama")
                
                truncated_text = truncate_for_model(clean_text, model=model_key)
                
                # Build the full prompt
                full_prompt = prompt_template.replace("{raw_text}", truncated_text)
                
                # Call the provider
                self.stats[f"{provider_name}_calls"] += 1
                result = await provider_func(full_prompt)
                
                if result:
                    self.stats[f"{provider_name}_successes"] += 1
                    if limiter:
                        limiter.report_success()
                    logger.info("extraction_success", provider=provider_name)
                    return result
                
            except Exception as e:
                error_str = str(e).lower()
                self.stats[f"{provider_name}_failures"] += 1
                last_error = e
                
                if limiter:
                    if "429" in error_str or "rate" in error_str:
                        limiter.report_429()
                        logger.warning("provider_rate_limited", provider=provider_name)
                    elif "413" in error_str or "too large" in error_str:
                        logger.warning("payload_too_large", provider=provider_name)
                        # Try with even more aggressive truncation
                        truncated_text = truncated_text[:len(truncated_text) // 2]
                    else:
                        limiter.report_error()
                
                logger.warning(
                    "provider_failed_falling_back",
                    provider=provider_name,
                    error=str(e)[:200]
                )
                continue
        
        logger.error("all_providers_failed", last_error=str(last_error)[:200])
        return None
    
    async def _call_gemini(self, prompt: str) -> Optional[Dict]:
        """Call Google Gemini Flash API."""
        if not self.gemini_model:
            raise Exception("Gemini not configured")
        
        response = await asyncio.to_thread(
            self.gemini_model.generate_content,
            prompt,
            generation_config=genai.types.GenerationConfig(
                temperature=0.1,  # Low temperature for factual extraction
                response_mime_type="application/json",
            )
        )
        
        return self._parse_json_response(response.text)
    
    async def _call_groq(self, prompt: str) -> Optional[Dict]:
        """Call Groq Llama 3 API."""
        if not self.groq_client:
            raise Exception("Groq not configured")
        
        response = await self.groq_client.chat.completions.create(
            model="llama-3.1-70b-versatile",
            messages=[
                {"role": "system", "content": "You are a data extraction assistant. Return only valid JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=4096,
            response_format={"type": "json_object"},
        )
        
        return self._parse_json_response(response.choices[0].message.content)
    
    def _parse_json_response(self, text: str) -> Optional[Dict]:
        """Parse JSON from LLM response, handling common formatting issues."""
        if not text:
            return None
        
        # Try direct parsing
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
        
        # Try extracting JSON from markdown code blocks
        json_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass
        
        # Try finding JSON object pattern
        json_match = re.search(r"\{[\s\S]*\}", text)
        if json_match:
            try:
                return json.loads(json_match.group(0))
            except json.JSONDecodeError:
                pass
        
        logger.warning("json_parse_failed", text_preview=text[:200])
        return None
    
    def get_stats(self) -> Dict:
        """Return extraction statistics."""
        return self.stats
