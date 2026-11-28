"""
Google Custom Search JSON API provider for VA Assist.

This provider retrieves search results only. Source authority is assigned
centrally by SourceVerifier, not inferred from broad TLD suffixes here.
"""

from __future__ import annotations

import logging
import os
from urllib.parse import urlparse
from typing import List, Optional

import requests

from .search_provider import BaseSearchProvider, SearchResult

logger = logging.getLogger(__name__)


class GoogleCustomSearchProvider(BaseSearchProvider):
    """Executes background web queries via Google Custom Search JSON API."""

    ENDPOINT = "https://www.googleapis.com/customsearch/v1"

    def __init__(
        self,
        api_key: Optional[str] = None,
        cx: Optional[str] = None,
        timeout: float = 10.0,
    ):
        super().__init__("GoogleCustomSearch")
        self._api_key = api_key
        self._cx = cx
        self.timeout = timeout

    @property
    def api_key(self) -> str:
        if self._api_key:
            return self._api_key
        # Deliberately do not fall back to GOOGLE_API_KEY: that variable may
        # belong to another Google API, not Custom Search.
        return os.getenv("GOOGLE_SEARCH_API_KEY", "").strip()

    @property
    def cx(self) -> str:
        if self._cx:
            return self._cx
        return (
            os.getenv("GOOGLE_SEARCH_CX", "").strip()
            or os.getenv("GOOGLE_CSE_ID", "").strip()
        )

    def is_configured(self) -> bool:
        return bool(self.api_key and self.cx)

    def search(self, query: str, max_results: int = 5) -> List[SearchResult]:
        if not self.is_configured():
            logger.info(
                "[GoogleSearchProvider] Custom Search API key or CX missing; "
                "cannot query Google API directly."
            )
            return []

        clean_query = (query or "").strip()
        if not clean_query:
            return []

        limit = min(max(int(max_results), 1), 10)
        params = {
            "key": self.api_key,
            "cx": self.cx,
            "q": clean_query,
            "num": limit,
            "safe": "active",
        }

        try:
            response = requests.get(self.ENDPOINT, params=params, timeout=self.timeout)
            if response.status_code != 200:
                logger.warning(
                    "[GoogleSearchProvider] API request failed with code %s: %s",
                    response.status_code,
                    response.text[:200],
                )
                return []

            data = response.json()
            items = data.get("items", []) or []
            results: List[SearchResult] = []

            for index, item in enumerate(items[:limit], 1):
                raw_url = item.get("link", "") or ""
                parsed = urlparse(raw_url)
                domain = (parsed.hostname or "").lower().removeprefix("www.")
                pagemap = item.get("pagemap") or {}
                metatags_list = pagemap.get("metatags") or []
                metatags = metatags_list[0] if metatags_list and isinstance(metatags_list[0], dict) else {}

                publication_date = (
                    metatags.get("article:published_time")
                    or metatags.get("og:published_time")
                    or metatags.get("date")
                    or metatags.get("sailthru.date")
                )

                results.append(
                    SearchResult(
                        title=item.get("title", "") or "",
                        url=raw_url,
                        snippet=item.get("snippet", "") or "",
                        domain=domain,
                        publisher=item.get("displayLink", domain) or domain,
                        publication_date=publication_date,
                        is_official=False,
                        source_provider="Google",
                        metadata={
                            "number": index,
                            "displayLink": item.get("displayLink"),
                        },
                    )
                )

            return results

        except requests.exceptions.Timeout:
            logger.warning("[GoogleSearchProvider] Request timed out.")
            return []
        except Exception:
            logger.exception("[GoogleSearchProvider] Error during query.")
            return []
