"""
test_llm.py — Basic tests for the LLM orchestrator and related modules.
"""
import pytest
from src.llm.chunking import clean_html_to_text, chunk_text, truncate_for_model
from src.llm.llm_orchestrator import LLMOrchestrator


class TestChunking:
    """Tests for the chunking module."""

    def test_clean_html_removes_scripts(self):
        """Test that scripts and styles are removed."""
        html = "<html><head><script>alert('x')</script><style>.a{}</style></head><body><p>Hello World</p></body></html>"
        result = clean_html_to_text(html)
        assert "alert" not in result
        assert ".a{}" not in result
        assert "Hello World" in result

    def test_clean_html_removes_nav(self):
        """Test that navigation elements are removed."""
        html = "<html><body><nav>Menu Item</nav><main><p>Content</p></main></body></html>"
        result = clean_html_to_text(html)
        assert "Menu Item" not in result
        assert "Content" in result

    def test_chunk_text_no_split_needed(self):
        """Test that short text is returned as a single chunk."""
        text = "Short text."
        chunks = chunk_text(text, model="gemini-flash")
        assert len(chunks) == 1
        assert chunks[0] == text

    def test_chunk_text_splits_long_text(self):
        """Test that long text is split into multiple chunks."""
        # Create text longer than the groq-llama limit
        text = "A" * 200_000
        chunks = chunk_text(text, model="groq-llama")
        assert len(chunks) > 1

    def test_truncate_for_model_short(self):
        """Test that short text is not truncated."""
        text = "Short text."
        result = truncate_for_model(text, model="gemini-flash")
        assert result == text

    def test_truncate_for_model_long(self):
        """Test that long text is truncated."""
        text = "A" * 200_000
        result = truncate_for_model(text, model="groq-llama")
        assert len(result) <= 100_001 + 50  # max chars + truncation message


class TestLLMOrchestrator:
    """Tests for the LLM orchestrator."""

    def test_initialization(self):
        """Test that the orchestrator initializes with stats."""
        orchestrator = LLMOrchestrator()
        stats = orchestrator.get_stats()
        assert "gemini_calls" in stats
        assert "groq_calls" in stats
        assert stats["gemini_calls"] == 0

    def test_parse_json_response_valid(self):
        """Test parsing valid JSON."""
        orchestrator = LLMOrchestrator()
        result = orchestrator._parse_json_response('{"key": "value"}')
        assert result == {"key": "value"}

    def test_parse_json_response_markdown(self):
        """Test parsing JSON inside markdown code blocks."""
        orchestrator = LLMOrchestrator()
        result = orchestrator._parse_json_response('```json\n{"key": "value"}\n```')
        assert result == {"key": "value"}

    def test_parse_json_response_invalid(self):
        """Test that invalid JSON returns None."""
        orchestrator = LLMOrchestrator()
        result = orchestrator._parse_json_response("not json at all")
        assert result is None

    def test_parse_json_response_empty(self):
        """Test that empty string returns None."""
        orchestrator = LLMOrchestrator()
        result = orchestrator._parse_json_response("")
        assert result is None
