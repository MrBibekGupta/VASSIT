"""
Response Formatter & Citation Attacher for VA Assist Conversational AI.
Formats conversational replies, attaches source citations when background search
evidence is present, and produces structured result cards for the frontend chatbot.
"""

from __future__ import annotations
import re
from typing import List, Dict, Any, Optional
from backend.information_retrieval.search_provider import SearchResult


class ResponseFormatter:
    """Formats and styles conversational outputs."""

    @staticmethod
    def clean_for_speech(text: str) -> str:
        """Strip markdown markers and URLs so TTS sounds completely natural."""
        cleaned = re.sub(r"https?://\S+", "", text)
        cleaned = re.sub(r"[\*#_`~\[\]]", "", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return cleaned

    @staticmethod
    def format_sources_footnote(results: List[SearchResult]) -> str:
        """Create a clean markdown footnote listing source citations."""
        if not results:
            return ""

        lines = ["\n\n**Sources & References:**"]
        for r in results[:4]:
            source_type = r.metadata.get("source_type")
            type_label = f" ({source_type})" if source_type and source_type != "Secondary Source" else (" (Official)" if r.is_official else "")
            lines.append(f"- [{r.title}]({r.url}){type_label} — *{r.domain}*")

        return "\n".join(lines)

    @staticmethod
    def to_frontend_search_results(results: List[SearchResult]) -> List[Dict[str, Any]]:
        """Map internal SearchResults to the frontend's SearchResultItem schema."""
        frontend_items: List[Dict[str, Any]] = []
        for idx, r in enumerate(results, 1):
            frontend_items.append({
                "number": idx,
                "title": r.title,
                "publisher": r.publisher or r.domain,
                "domain": r.domain,
                "snippet": r.snippet,
                "url": r.url,
                "is_official": r.is_official,
            })
        return frontend_items


RESPONSE_FORMATTER = ResponseFormatter()
