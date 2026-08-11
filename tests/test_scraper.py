"""
test_scraper.py — Basic tests for the scraper modules.
"""
import asyncio
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from src.scrapers.startup_scraper import StartupScraper
from src.scrapers.paper_scraper import PaperScraper
from src.scrapers.product_scraper import ProductScraper


class TestStartupScraper:
    """Tests for the StartupScraper."""

    def test_scraper_initialization(self):
        """Test that the scraper initializes correctly."""
        scraper = StartupScraper()
        assert scraper.name == "startup_scraper"
        assert scraper.max_concurrent == 5
        assert len(scraper.sources) == 3

    def test_parse_wellfound_empty_html(self):
        """Test parsing empty HTML returns empty list."""
        scraper = StartupScraper()
        results = scraper.parse_wellfound("<html><body></body></html>", "https://wellfound.com")
        assert results == []

    def test_parse_f6s_empty_html(self):
        """Test parsing empty HTML returns empty list."""
        scraper = StartupScraper()
        results = scraper.parse_f6s("<html><body></body></html>", "https://f6s.com")
        assert results == []


class TestPaperScraper:
    """Tests for the PaperScraper."""

    def test_scraper_initialization(self):
        """Test that the scraper initializes correctly."""
        scraper = PaperScraper()
        assert scraper.name == "paper_scraper"
        assert scraper.max_concurrent == 5

    def test_parse_arxiv_xml_valid(self):
        """Test parsing valid Arxiv XML."""
        scraper = PaperScraper()
        sample_xml = """<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
            <entry>
                <id>http://arxiv.org/abs/2301.00001v1</id>
                <title>Test Paper Title</title>
                <summary>This is a test abstract.</summary>
                <published>2026-01-01T00:00:00Z</published>
                <author><name>John Doe</name></author>
                <author><name>Jane Smith</name></author>
            </entry>
        </feed>"""
        results = scraper._parse_arxiv_xml(sample_xml)
        assert len(results) == 1
        assert results[0]["content"]["title"] == "Test Paper Title"
        assert len(results[0]["content"]["authors"]) == 2
        assert results[0]["recordType"] == "RESEARCH_PAPER"

    def test_parse_arxiv_xml_empty(self):
        """Test parsing empty Arxiv XML."""
        scraper = PaperScraper()
        results = scraper._parse_arxiv_xml("<feed></feed>")
        assert results == []


class TestProductScraper:
    """Tests for the ProductScraper."""

    def test_scraper_initialization(self):
        """Test that the scraper initializes correctly."""
        scraper = ProductScraper()
        assert scraper.name == "product_scraper"
        assert scraper.max_concurrent == 5
