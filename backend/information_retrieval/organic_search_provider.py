"""
Headless Organic Background Search Provider for VA Assist.

Uses the isolated background-search API so concurrent background searches
cannot read another query's shared interactive browser session.
"""

from __future__ import annotations

import logging
from urllib.parse import urlparse
from typing import List

from .search_provider import BaseSearchProvider, SearchResult

logger = logging.getLogger(__name__)


class OrganicBackendSearchProvider(BaseSearchProvider):
    """Executes background web searches without opening visible Chrome."""

    def __init__(self, timeout: float = 12.0):
        super().__init__("OrganicBackgroundSearch")
        try:
            self.timeout = max(0.1, float(timeout))
        except (TypeError, ValueError):
            self.timeout = 12.0

    def is_configured(self) -> bool:
        return True

    def search(self, query: str, max_results: int = 5) -> List[SearchResult]:
        clean_query = (query or "").strip()
        if not clean_query:
            return []

        try:
            from backend.browser_modules.search_engine import search_engine

            # Returns query-local results and does not alter the interactive
            # SEARCH_SESSION used by visible-browser result selection.
            session = search_engine.search_background(
                clean_query,
                offset=0,
                timeout=self.timeout,
            ) or {}

            raw_items = session.get("results", []) or []
            provider_name = session.get("provider", "Web")

            results: List[SearchResult] = []
            for index, item in enumerate(raw_items[:max(1, int(max_results))], 1):
                raw_url = item.get("url", "") or ""
                parsed = urlparse(raw_url)
                domain = (parsed.hostname or "").lower().removeprefix("www.")

                try:
                    relevance_score = float(item.get("score", 1.0))
                except (TypeError, ValueError):
                    relevance_score = 1.0

                results.append(
                    SearchResult(
                        title=item.get("title", "") or "",
                        url=raw_url,
                        snippet=item.get("snippet", "") or "",
                        domain=domain,
                        publisher=item.get("publisher", domain) or domain,
                        # SourceVerifier assigns authority; upstream flags are not trusted.
                        is_official=False,
                        relevance_score=relevance_score,
                        source_provider=provider_name,
                        metadata={"number": index},
                    )
                )

            return results

        except Exception:
            logger.exception("[OrganicBackendSearchProvider] Search execution warning.")
            return []
