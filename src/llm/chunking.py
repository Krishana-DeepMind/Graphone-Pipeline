"""
chunking.py — Intelligent content chunking for LLM extraction.
Ensures payloads never exceed model context windows.
Retains semantically dense content while truncating noise.
"""
import re
from typing import List
from bs4 import BeautifulSoup


# Context window limits (in characters, roughly 4 chars per token)
MODEL_LIMITS = {
    "gemini-flash": 1_000_000 * 4,  # 1M tokens
    "groq-llama": 128_000 * 4,      # 128K tokens
}

# Safe limit: leave room for prompt + response
SAFE_CONTENT_CHARS = {
    "gemini-flash": 800_000,
    "groq-llama": 100_000,
}


def clean_html_to_text(html: str) -> str:
    """
    Convert raw HTML to clean, semantically dense text.
    Removes scripts, styles, navigation, ads, and other noise.
    """
    soup = BeautifulSoup(html, "lxml")
    
    # Remove noise elements
    for tag in soup.select("script, style, nav, footer, header, aside, .ad, .advertisement, .sidebar, .menu, .cookie-banner, noscript, iframe"):
        tag.decompose()
    
    # Get text with some structure preserved
    text = soup.get_text(separator="\n", strip=True)
    
    # Clean up excessive whitespace
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    
    return text.strip()


def chunk_text(text: str, model: str = "gemini-flash", overlap: int = 200) -> List[str]:
    """
    Split text into chunks that fit within the model's context window.
    Uses semantic boundaries (paragraphs, sentences) for clean splits.
    
    Args:
        text: The text to chunk
        model: Which model we're sending to (determines max size)
        overlap: Number of characters to overlap between chunks
    
    Returns:
        List of text chunks, each within the model's limit
    """
    max_chars = SAFE_CONTENT_CHARS.get(model, 100_000)
    
    if len(text) <= max_chars:
        return [text]  # No chunking needed
    
    chunks = []
    current_pos = 0
    
    while current_pos < len(text):
        end_pos = current_pos + max_chars
        
        if end_pos >= len(text):
            chunks.append(text[current_pos:])
            break
        
        # Try to find a good split point (paragraph break, then sentence, then word)
        split_pos = end_pos
        
        # Look for paragraph break
        para_break = text.rfind("\n\n", current_pos + max_chars // 2, end_pos)
        if para_break != -1:
            split_pos = para_break
        else:
            # Look for sentence break
            sentence_break = text.rfind(". ", current_pos + max_chars // 2, end_pos)
            if sentence_break != -1:
                split_pos = sentence_break + 1
            else:
                # Look for word break
                word_break = text.rfind(" ", current_pos + max_chars // 2, end_pos)
                if word_break != -1:
                    split_pos = word_break
        
        chunks.append(text[current_pos:split_pos])
        current_pos = split_pos - overlap  # Overlap for context continuity
    
    return chunks


def truncate_for_model(text: str, model: str = "gemini-flash") -> str:
    """
    Truncate text to fit within a single model call.
    Prioritizes the beginning of the content (usually most informative).
    """
    max_chars = SAFE_CONTENT_CHARS.get(model, 100_000)
    
    if len(text) <= max_chars:
        return text
    
    # Truncate at a sentence boundary
    truncated = text[:max_chars]
    last_period = truncated.rfind(". ")
    if last_period > max_chars * 0.8:
        truncated = truncated[:last_period + 1]
    
    return truncated + "\n\n[Content truncated for processing]"
