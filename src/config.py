"""
config.py — Central configuration for the pipeline.
Loads environment variables and defines all constants.
"""
import os
from dotenv import load_dotenv

load_dotenv()  # This reads the .env file

class Config:
    """All configuration values in one place."""
    
    # LLM API Keys
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    GROQ_API_KEY = os.getenv("GROQ_API_KEY")
    
    # Scraping Configuration
    MAX_CONCURRENT_REQUESTS = int(os.getenv("MAX_CONCURRENT_REQUESTS", "10"))
    REQUEST_TIMEOUT = 30  # seconds
    MAX_RETRIES = 3
    
    # Rate Limiting (requests per minute)
    GEMINI_RPM = 15
    GROQ_RPM = 30
    
    # Freshness
    FRESHNESS_HOURS = 24  # Only accept content from last 24 hours
    
    # Output
    OUTPUT_DIR = "output"
    
    # Logging
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
