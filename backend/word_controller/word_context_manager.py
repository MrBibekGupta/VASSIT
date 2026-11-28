"""
Word Context Manager for Microsoft Word Assistant.
Tracks active document metadata, current paragraph, last inserted heading,
topic, turn count, and resolves contextual references like 'this paragraph'.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class WordContextManager:
    """Maintains document and conversation context for the active Word session."""

    def __init__(self):
        self.active_file_path: Optional[str] = None
        self.document_title: Optional[str] = None
        self.document_topic: Optional[str] = None
        self.is_new_document: bool = True
        self.last_inserted_heading: Optional[str] = None
        self.last_dictated_phrase: Optional[str] = None
        self.current_paragraph_index: int = 1
        self.total_paragraphs: int = 0
        self.total_words: int = 0
        self.pending_question: Optional[str] = None

    def reset(self):
        """Reset context for a fresh session."""
        self.active_file_path = None
        self.document_title = None
        self.document_topic = None
        self.is_new_document = True
        self.last_inserted_heading = None
        self.last_dictated_phrase = None
        self.current_paragraph_index = 1
        self.total_paragraphs = 0
        self.total_words = 0
        self.pending_question = None

    def update_from_analysis(self, analysis: Dict[str, Any]):
        """Update context from document analysis dict."""
        self.document_title = analysis.get("title", self.document_title)
        self.total_paragraphs = analysis.get("paragraph_count", 0)
        self.total_words = analysis.get("word_count", 0)
        self.current_paragraph_index = max(1, self.total_paragraphs)

    def set_topic(self, topic: str):
        """Set user-provided document topic."""
        self.document_topic = topic.strip() if topic else None

    def record_dictation_turn(self, phrase: str, is_heading: bool = False):
        """Record the latest spoken content."""
        self.last_dictated_phrase = phrase
        if is_heading:
            self.last_inserted_heading = phrase

    def to_dict(self) -> Dict[str, Any]:
        """Serialize context for task preservation and frontend inspection."""
        return {
            "active_file_path": self.active_file_path,
            "document_title": self.document_title,
            "document_topic": self.document_topic,
            "is_new_document": self.is_new_document,
            "last_inserted_heading": self.last_inserted_heading,
            "last_dictated_phrase": self.last_dictated_phrase,
            "current_paragraph_index": self.current_paragraph_index,
            "total_paragraphs": self.total_paragraphs,
            "total_words": self.total_words,
            "pending_question": self.pending_question,
        }

    def restore_from_dict(self, data: Dict[str, Any]):
        """Restore context from preserved task state."""
        self.active_file_path = data.get("active_file_path")
        self.document_title = data.get("document_title")
        self.document_topic = data.get("document_topic")
        self.is_new_document = data.get("is_new_document", True)
        self.last_inserted_heading = data.get("last_inserted_heading")
        self.last_dictated_phrase = data.get("last_dictated_phrase")
        self.current_paragraph_index = data.get("current_paragraph_index", 1)
        self.total_paragraphs = data.get("total_paragraphs", 0)
        self.total_words = data.get("total_words", 0)
        self.pending_question = data.get("pending_question")


WORD_CONTEXT_MANAGER = WordContextManager()
