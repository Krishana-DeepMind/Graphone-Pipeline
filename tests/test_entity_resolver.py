"""
test_entity_resolver.py — Basic tests for the entity resolution engine.
"""
import pytest
from src.entity.resolver import EntityResolver


class TestEntityResolver:
    """Tests for the EntityResolver."""

    @pytest.fixture
    def resolver(self):
        """Create a resolver instance for testing."""
        return EntityResolver(seed_data_path="data/seed_entities.json")

    def test_exact_match(self, resolver):
        """Test that an exact canonical name is resolved with confidence 1.0."""
        canonical, confidence = resolver.resolve("OpenAI", source="test")
        assert canonical == "OpenAI"
        assert confidence == 1.0

    def test_alias_match(self, resolver):
        """Test that a known alias is resolved correctly."""
        canonical, confidence = resolver.resolve("OpenAI, Inc.", source="test")
        assert canonical == "OpenAI"
        assert confidence == 0.95

    def test_alias_match_case(self, resolver):
        """Test that a lowercase alias is resolved."""
        canonical, confidence = resolver.resolve("openai", source="test")
        assert canonical == "OpenAI"
        assert confidence == 0.95

    def test_normalization_match(self, resolver):
        """Test that normalization (stripping suffixes) works."""
        canonical, confidence = resolver.resolve("NVIDIA Corporation", source="test")
        assert canonical == "Nvidia"
        assert confidence >= 0.9

    def test_fuzzy_match(self, resolver):
        """Test that fuzzy matching picks up close variants."""
        canonical, confidence = resolver.resolve("Hugging Faces", source="test")
        # Should fuzzy-match to "Hugging Face"
        assert canonical == "Hugging Face"
        assert confidence >= 0.7

    def test_unresolved(self, resolver):
        """Test that a completely unknown name returns itself with 0.0 confidence."""
        canonical, confidence = resolver.resolve("TotallyUnknownStartup12345", source="test")
        assert canonical == "TotallyUnknownStartup12345"
        # Should have low confidence (either 0.0 or a fuzzy low match)
        assert confidence < 0.85

    def test_empty_input(self, resolver):
        """Test that empty input returns empty with 0.0."""
        canonical, confidence = resolver.resolve("", source="test")
        assert canonical == ""
        assert confidence == 0.0

    def test_mapping_log(self, resolver):
        """Test that resolutions are logged."""
        resolver.resolve("OpenAI", source="test_source")
        resolver.resolve("DeepMind", source="test_source_2")
        log = resolver.get_mapping_log()
        assert len(log) >= 2
        assert log[0]["rawName"] == "OpenAI"
        assert log[0]["source"] == "test_source"

    def test_stats_tracking(self, resolver):
        """Test that stats are tracked correctly."""
        resolver.resolve("OpenAI", source="test")          # exact
        resolver.resolve("OpenAI, Inc.", source="test")     # alias
        resolver.resolve("RandomCompanyXYZ", source="test") # unresolved or fuzzy
        stats = resolver.get_stats()
        assert stats["exact_matches"] >= 1
        assert stats["alias_matches"] >= 1

    def test_add_canonical(self, resolver):
        """Test dynamically adding a canonical name."""
        resolver.add_canonical("NewStartup")
        canonical, confidence = resolver.resolve("NewStartup", source="test")
        assert canonical == "NewStartup"
        assert confidence == 1.0

    def test_add_alias(self, resolver):
        """Test dynamically adding an alias."""
        resolver.add_alias("GPT Company", "OpenAI")
        canonical, confidence = resolver.resolve("GPT Company", source="test")
        assert canonical == "OpenAI"
        assert confidence == 0.95
