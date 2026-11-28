"""
Intelligent Query Cache with Dynamic Time-To-Live (TTL) for Background Information Retrieval.
"""

from __future__ import annotations
import time
import re
from typing import Dict, List, Optional
from .search_provider import SearchResult


class SearchCache:
    """Stores recent search queries with category-aware expiration."""

    # Breaking or fast-moving queries expire quickly (5 minutes)
    SHORT_TTL = 300.0
    # General queries can be retained longer (12 hours)
    STANDARD_TTL = 43200.0

    def __init__(self, short_ttl: float = SHORT_TTL, standard_ttl: float = STANDARD_TTL):
        self.short_ttl = short_ttl
        self.standard_ttl = standard_ttl
        self._cache: Dict[str, Dict[str, Any]] = {}

    def _normalize_key(self, query: str) -> str:
        q = re.sub(r"[^\w\s]", "", (query or "").lower())
        return " ".join(q.split())

    def _determine_ttl(self, query: str) -> float:
        lower = query.lower()
        fast_keywords = ("today", "now", "current", "latest", "weather", "breaking", "price", "rate", "gold", "aaja", "hijo")
        if any(w in lower for w in fast_keywords):
            return self.short_ttl
        return self.standard_ttl

    def get(self, query: str) -> Optional[List[SearchResult]]:
        key = self._normalize_key(query)
        entry = self._cache.get(key)
        if not entry:
            return None

        if time.time() - entry["timestamp"] > entry["ttl"]:
            del self._cache[key]
            return None

        return entry["results"]

    def set(self, query: str, results: List[SearchResult]):
        if not results:
            return
        key = self._normalize_key(query)
        ttl = self._determine_ttl(query)
        self._cache[key] = {
            "query": query,
            "results": results,
            "timestamp": time.time(),
            "ttl": ttl,
        }

    def clear(self):
        self._cache.clear()
