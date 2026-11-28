"""
Base Search Provider Interface & Search Result Schema for VA Assist Information Retrieval.
Provides unified dataclass definitions and abstract provider contract.
"""

from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional
import time


@dataclass
class SearchResult:
    """Represents a normalized external search result."""
    title: str
    url: str
    snippet: str
    domain: str = ""
    publisher: str = ""
    publication_date: Optional[str] = None
    is_official: bool = False
    relevance_score: float = 1.0
    source_provider: str = "search"
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["number"] = self.metadata.get("number", 1)
        return d


class BaseSearchProvider(ABC):
    """Abstract contract for search providers."""

    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if required API keys / credentials are present."""
        pass

    @abstractmethod
    def search(self, query: str, max_results: int = 5) -> List[SearchResult]:
        """Execute search in the background without opening a browser."""
        pass
