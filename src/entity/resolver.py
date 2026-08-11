"""
resolver.py — Deterministic entity resolution engine.
Maps messy, variant entity names to canonical forms.
Uses: exact match → alias lookup → fuzzy matching → LLM fallback.
"""
import json
import re
from typing import Optional, Dict, List, Tuple
from rapidfuzz import fuzz, process
from src.logger import get_logger

logger = get_logger("entity_resolver")


class EntityResolver:
    """
    Multi-strategy entity resolution engine.
    
    Resolution chain:
    1. Exact match against canonical list
    2. Alias lookup (known variants)
    3. Fuzzy matching (for typos, abbreviations)
    4. Normalization heuristics (strip suffixes like Inc., Ltd., etc.)
    """
    
    def __init__(self, seed_data_path: str = "data/seed_entities.json"):
        with open(seed_data_path, "r") as f:
            seed = json.load(f)
        
        self.canonical_names: List[str] = seed.get("startups", [])
        self.aliases: Dict[str, str] = seed.get("aliases", {})
        
        # Build a normalized lookup for faster matching
        self.normalized_lookup = {}
        for name in self.canonical_names:
            self.normalized_lookup[self._normalize(name)] = name
        for alias, canonical in self.aliases.items():
            self.normalized_lookup[self._normalize(alias)] = canonical
        
        # Track all resolutions for the mapping log
        self.mapping_log: List[Dict] = []
        
        # Stats
        self.stats = {
            "exact_matches": 0,
            "alias_matches": 0,
            "fuzzy_matches": 0,
            "normalization_matches": 0,
            "unresolved": 0,
        }
    
    def resolve(self, raw_name: str, source: str = "") -> Tuple[str, float]:
        """
        Resolve a raw entity name to its canonical form.
        
        Args:
            raw_name: The raw extracted entity name
            source: Where this name came from (for logging)
        
        Returns:
            Tuple of (canonical_name, confidence_score)
        """
        if not raw_name or not raw_name.strip():
            return raw_name, 0.0
        
        raw_name = raw_name.strip()
        
        # Strategy 1: Exact match
        if raw_name in self.canonical_names:
            self._log_mapping(raw_name, raw_name, 1.0, source, "exact")
            self.stats["exact_matches"] += 1
            return raw_name, 1.0
        
        # Strategy 2: Alias lookup
        if raw_name in self.aliases:
            canonical = self.aliases[raw_name]
            self._log_mapping(raw_name, canonical, 0.95, source, "alias")
            self.stats["alias_matches"] += 1
            return canonical, 0.95
        
        # Strategy 3: Normalized lookup (case-insensitive, strip suffixes)
        normalized = self._normalize(raw_name)
        if normalized in self.normalized_lookup:
            canonical = self.normalized_lookup[normalized]
            self._log_mapping(raw_name, canonical, 0.9, source, "normalization")
            self.stats["normalization_matches"] += 1
            return canonical, 0.9
        
        # Strategy 4: Fuzzy matching
        best_match, score, _ = process.extractOne(
            raw_name,
            self.canonical_names,
            scorer=fuzz.token_sort_ratio,
        )
        
        if score >= 85:  # High confidence threshold
            self._log_mapping(raw_name, best_match, score / 100, source, "fuzzy")
            self.stats["fuzzy_matches"] += 1
            return best_match, score / 100
        elif score >= 70:
            # Lower confidence — still map but flag it
            self._log_mapping(raw_name, best_match, score / 100, source, "fuzzy_low")
            self.stats["fuzzy_matches"] += 1
            return best_match, score / 100
        
        # Strategy 5: No match — return original
        self._log_mapping(raw_name, raw_name, 0.0, source, "unresolved")
        self.stats["unresolved"] += 1
        return raw_name, 0.0
    
    def _normalize(self, name: str) -> str:
        """Normalize a name for comparison."""
        name = name.lower().strip()
        
        # Remove common suffixes
        suffixes = [
            ", inc.", " inc.", " inc", ", llc", " llc",
            ", ltd.", " ltd.", " ltd", ", corp.", " corp.",
            " corporation", " company", " co.", " co",
            " pbc", " technologies", " technology", " tech",
            " platform", " platforms", " ai", ".ai",
        ]
        for suffix in suffixes:
            if name.endswith(suffix):
                name = name[:-len(suffix)]
        
        # Remove special characters
        name = re.sub(r"[^\w\s]", "", name)
        
        # Remove extra spaces
        name = re.sub(r"\s+", " ", name).strip()
        
        return name
    
    def _log_mapping(self, raw: str, canonical: str, confidence: float, source: str, method: str):
        """Log a resolution mapping."""
        self.mapping_log.append({
            "rawName": raw,
            "canonicalName": canonical,
            "confidence": round(confidence, 3),
            "source": source,
            "method": method,
        })
        
        if method == "unresolved":
            logger.info("entity_unresolved", raw=raw, source=source)
        else:
            logger.debug("entity_resolved", raw=raw, canonical=canonical, confidence=confidence, method=method)
    
    def get_mapping_log(self) -> List[Dict]:
        """Return the full mapping log for the deliverable."""
        return self.mapping_log
    
    def get_stats(self) -> Dict:
        """Return resolution statistics."""
        return self.stats
    
    def add_canonical(self, name: str):
        """Dynamically add a new canonical name."""
        if name not in self.canonical_names:
            self.canonical_names.append(name)
            self.normalized_lookup[self._normalize(name)] = name
    
    def add_alias(self, alias: str, canonical: str):
        """Dynamically add a new alias mapping."""
        self.aliases[alias] = canonical
        self.normalized_lookup[self._normalize(alias)] = canonical
