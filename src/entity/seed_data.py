"""
seed_data.py — Seed list of 50 known AI startups for entity resolution.
This module provides programmatic access to the seed entities stored in data/seed_entities.json.
"""
import json
import os
from typing import List, Dict


SEED_DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "data", "seed_entities.json")


def load_seed_entities(path: str = None) -> Dict:
    """Load the seed entities from the JSON file."""
    filepath = path or SEED_DATA_PATH
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def get_canonical_startups(path: str = None) -> List[str]:
    """Return the list of 50 canonical AI startup names."""
    data = load_seed_entities(path)
    return data.get("startups", [])


def get_aliases(path: str = None) -> Dict[str, str]:
    """Return the alias-to-canonical mapping."""
    data = load_seed_entities(path)
    return data.get("aliases", {})


# Pre-loaded constants for quick import
CANONICAL_STARTUPS = [
    "OpenAI", "Anthropic", "Google DeepMind", "Meta AI", "Mistral AI",
    "Cohere", "Stability AI", "Hugging Face", "Runway", "Scale AI",
    "Databricks", "Anyscale", "Weights & Biases", "LangChain", "Pinecone",
    "Weaviate", "Qdrant", "Chroma", "Together AI", "Perplexity AI",
    "Inflection AI", "Character AI", "Adept AI", "Aleph Alpha", "AI21 Labs",
    "Jasper AI", "Copy.ai", "Writer", "Grammarly", "DeepL",
    "Midjourney", "Leonardo AI", "DALL-E", "Suno", "ElevenLabs",
    "Synthesia", "Descript", "Notion AI", "Vercel", "Replit",
    "GitHub Copilot", "Cursor", "Tabnine", "Codeium", "Amazon CodeWhisperer",
    "Nvidia", "AMD", "Intel", "Cerebras", "Groq",
]
