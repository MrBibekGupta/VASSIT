"""
Information Retrieval package for VA Assist.
"""

from .search_provider import SearchResult, BaseSearchProvider
from .google_search_provider import GoogleCustomSearchProvider
GoogleSearchProvider = GoogleCustomSearchProvider
from .organic_search_provider import OrganicBackendSearchProvider
from .search_cache import SearchCache
from .source_verifier import SourceVerifier
from .search_orchestrator import SEARCH_ORCHESTRATOR, SearchOrchestrator

__all__ = [
    "SearchResult",
    "BaseSearchProvider",
    "GoogleCustomSearchProvider",
    "OrganicBackendSearchProvider",
    "SearchCache",
    "SourceVerifier",
    "SEARCH_ORCHESTRATOR",
    "SearchOrchestrator",
]
