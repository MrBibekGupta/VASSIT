"""
Dictation Manager for Microsoft Word Assistant.
Coordinates long-form speech dictation, maintains session buffers,
executes typing and heading insertion without duplicate insertions or dropped words.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

from .dictation_processor import DICTATION_PROCESSOR
from .word_controller import WordController

logger = logging.getLogger(__name__)


class DictationManager:
    """Manages active dictation state, history, and Word typing execution."""

    def __init__(self, controller: Optional[WordController] = None):
        self.controller = controller
        self.session_buffer: List[Dict[str, Any]] = []
        self.total_words_dictated: int = 0
        self.last_inserted_heading: Optional[str] = None
        self.is_active: bool = False

    def start_dictation(self):
        """Begin or resume active dictation."""
        self.is_active = True
        logger.info("DictationManager: dictation active.")

    def pause_dictation(self):
        """Temporarily pause dictation."""
        self.is_active = False
        logger.info("DictationManager: dictation paused.")

    def reset_session(self):
        """Clear dictation buffer for a new document session."""
        self.session_buffer.clear()
        self.total_words_dictated = 0
        self.last_inserted_heading = None
        self.is_active = False

    def handle_dictation_turn(self, speech_text: str, wc: WordController) -> Tuple[str, str]:
        """
        Process a spoken turn during dictation and apply it to Word.
        Returns:
            (status: "typed" | "heading" | "list" | "paragraph" | "finished", message: str)
        """
        proc = DICTATION_PROCESSOR.process_dictation_text(speech_text)
        action = proc.get("action")

        if action == "finish":
            self.is_active = False
            return "finished", "Dictation finished."

        if action == "insert_heading":
            h_text = proc["heading"]
            level = proc["level"]
            subsequent = proc.get("subsequent", "")
            wc.insert_heading(h_text, level=level)
            self.last_inserted_heading = h_text
            self.session_buffer.append({"type": "heading", "content": h_text, "level": level})

            if subsequent:
                wc.type_text(subsequent)
                wc.insert_paragraph("")
                self.session_buffer.append({"type": "content", "content": subsequent})
                words = len(subsequent.split())
                self.total_words_dictated += words

            return "heading", f"Added heading: {h_text}"

        if action == "insert_list_item":
            l_type = proc["list_type"]
            l_text = proc["text"]
            if l_type == "number":
                wc.insert_numbered_item(l_text)
            else:
                wc.insert_bullet_item(l_text)
            self.session_buffer.append({"type": "list", "list_type": l_type, "content": l_text})
            return "list", f"Added {l_type} item: {l_text}"

        if action == "new_paragraph":
            wc.ensure_document()
            try:
                wc.word.Selection.TypeParagraph()
            except Exception:
                pass
            return "paragraph", "Started new paragraph."

        if action == "new_line":
            wc.ensure_document()
            try:
                wc.word.Selection.TypeParagraph()
            except Exception:
                pass
            return "paragraph", "Started new line."

        # action == "type_content"
        processed = proc.get("processed_text", speech_text)
        wc.type_text(processed)
        words = len(processed.split())
        self.total_words_dictated += words
        self.session_buffer.append({"type": "content", "content": processed})

        return "typed", f"Dictated: {processed}"


DICTATION_MANAGER = DictationManager()
