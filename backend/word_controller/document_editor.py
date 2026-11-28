"""
Document Editor for Microsoft Word Assistant.
Performs targeted edits on specific paragraphs, headings, and sections,
preserving untouched parts of the document without rewriting everything.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from .word_controller import WordController

logger = logging.getLogger(__name__)


class DocumentEditor:
    """Executes safe, localized modifications on Word documents."""

    def resolve_paragraph_target(self, target_phrase: str, total_paragraphs: int) -> Optional[int]:
        """
        Convert spoken ordinal phrases ("first", "second", "last", "paragraph 3")
        to 1-based paragraph index.
        """
        p = target_phrase.lower().strip()
        if total_paragraphs <= 0:
            return None

        if "last" in p or "final" in p:
            return total_paragraphs

        ordinal_map = {
            "first": 1, "1st": 1, "one": 1, "1": 1,
            "second": 2, "2nd": 2, "two": 2, "2": 2,
            "third": 3, "3rd": 3, "three": 3, "3": 3,
            "fourth": 4, "4th": 4, "four": 4, "4": 4,
            "fifth": 5, "5th": 5, "five": 5, "5": 5,
        }

        m = re.search(r"\b(first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th|\d+)\b", p)
        if m:
            matched = m.group(1)
            idx = ordinal_map.get(matched, int(matched) if matched.isdigit() else None)
            if idx and 1 <= idx <= total_paragraphs:
                return idx

        return None

    def edit_target_paragraph(self, target_idx: int, new_text: str, wc: WordController) -> Tuple[bool, str]:
        """Replace text of target paragraph at 1-based index."""
        ok = wc.replace_paragraph(target_idx, new_text)
        if ok:
            return True, f"Updated paragraph {target_idx} successfully."
        return False, f"Could not locate paragraph {target_idx} in the active document."

    def delete_last_paragraph(self, wc: WordController) -> Tuple[bool, str]:
        """Remove the final paragraph."""
        wc.ensure_document()
        try:
            count = wc.document.Paragraphs.Count
            if count > 0:
                p = wc.document.Paragraphs(count)
                p.Range.Delete()
                return True, "Removed the final paragraph."
            return False, "The document is already empty."
        except Exception as e:
            logger.error(f"Failed to delete last paragraph: {e}")
            return False, f"Error deleting paragraph: {e}"

    def replace_text_content(self, old_text: str, new_text: str, wc: WordController) -> Tuple[bool, str]:
        """Find and replace all occurrences of old_text with new_text."""
        if not old_text:
            return False, "No target text specified for replacement."
        wc.ensure_document()
        repl_count = wc.replace_text(old_text, new_text)
        if repl_count > 0:
            return True, f"Replaced '{old_text}' with '{new_text}'."
        return False, f"Could not find '{old_text}' in document."


DOCUMENT_EDITOR = DocumentEditor()
