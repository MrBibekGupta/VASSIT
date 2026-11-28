"""
Word Response Manager for Microsoft Word Assistant.
Formats rich metadata and UI payloads for the React frontend,
including document summary cards, saved file cards, and candidates lists.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class WordResponseManager:
    """Creates structured frontend event and extra data payloads for Word tasks."""

    def format_document_summary_payload(self, analysis: Dict[str, Any], summary_text: str) -> Dict[str, Any]:
        """Format an informative document analysis card for the frontend."""
        return {
            "wordDocumentCard": {
                "type": "document_summary",
                "title": analysis.get("title", "Document"),
                "wordCount": analysis.get("word_count", 0),
                "paragraphCount": analysis.get("paragraph_count", 0),
                "tableCount": analysis.get("table_count", 0),
                "summary": summary_text,
                "headings": [h["text"] for h in analysis.get("headings", [])[:5]],
            }
        }

    def format_saved_file_payload(self, filename: str, path: str, size_bytes: int) -> Dict[str, Any]:
        """Format a verified saved file card for the frontend."""
        return {
            "wordDocumentCard": {
                "type": "document_saved",
                "filename": filename,
                "path": path,
                "sizeBytes": size_bytes,
                "status": "verified",
            }
        }

    def format_candidates_payload(self, candidates: List[Dict[str, Any]], query: str) -> Dict[str, Any]:
        """Format a list of candidate matching documents for ambiguous selection."""
        return {
            "wordDocumentCard": {
                "type": "file_candidates",
                "query": query,
                "files": [c.get("name") for c in candidates[:5]],
            }
        }


WORD_RESPONSE_MANAGER = WordResponseManager()
