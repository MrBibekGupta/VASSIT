"""
Dictation Processor for Microsoft Word Assistant.
Handles dynamic heading recognition, punctuation translation, list detection,
dictation completion detection, and segmentation of content vs formatting.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from .word_config import PUNCTUATION_PATTERNS

logger = logging.getLogger(__name__)

# Strict completion phrases (when the user indicates they are done dictating)
DICTATION_COMPLETION_PATTERNS = [
    r"^(?:i\s+have\s+finished|i\s+am\s+finished|i['’]m\s+finished|i\s+finished|i\s+have\s+done|i['’]m\s+done|that['’]?s\s+all|finish\s+dictation|stop\s+dictation|completed\s+writing|i\s+have\s+completed\s+writing|done\s+dictating|i\s+am\s+done\s+dictating|डकुमेन्ट\s+सकियो|टाइपिङ\s+सकियो|मैले\s+सकें)$",
    r"^(?:that\s+is\s+all(?:\s+for\s+now)?|we\s+are\s+done|i\s+am\s+done|done)$",
]


class DictationProcessor:
    """Processes spoken utterances during dictation sessions."""

    def is_dictation_finished(self, text: str) -> bool:
        """
        Check if the utterance is a genuine dictation completion command,
        avoiding false positives where 'finished' or 'done' occurs inside a sentence.
        """
        clean = text.strip().lower().rstrip(".!?")
        for pattern in DICTATION_COMPLETION_PATTERNS:
            if re.match(pattern, clean, re.I):
                return True
        return False

    def detect_heading_instruction(self, text: str) -> Optional[Dict[str, Any]]:
        """
        Detect dynamic headings from arbitrary spoken phrases.
        Examples:
        - "Project Overview. Make this the main heading."
        - "Introduction. Make that a heading."
        - "System Architecture. Make the heading bold and use Heading 1."
        - "Heading 1: Business Objectives"
        - "Add a heading called Research Methodology"
        - "Introduction. Make that a heading. This project aims to..."
        """
        clean = text.strip()

        # 1. Prefix: "Heading 1: [Text]" or "Heading: [Text]" or "Title: [Text]"
        m_prefix = re.match(r"^(?:add\s+a\s+)?(?:heading\s*(\d)?|title|main\s+heading)(?:\s+called|\s*:\s*|\s+named\s+)?\s*(.+)$", clean, re.I)
        if m_prefix:
            level_str = m_prefix.group(1)
            level = int(level_str) if level_str and level_str in ("1", "2", "3") else 1
            h_text = m_prefix.group(2).strip()
            # If there's subsequent paragraph text separated by period/sentence:
            parts = re.split(r"(?<=[.!?])\s+", h_text, maxsplit=1)
            heading_content = parts[0].rstrip(".!?")
            subsequent_text = parts[1] if len(parts) > 1 else ""
            return {
                "heading": heading_content,
                "level": level,
                "subsequent_paragraph": subsequent_text,
            }

        # 2. Suffix: "[Heading Text]. Make this/that a/the heading [optional: and use Heading X] [optional: rest of sentence]"
        m_suffix = re.search(
            r"^(.+?)[.!?,\s]+(?:make\s+(?:this|that)\s+(?:the\s+|a\s+)?(?:main\s+)?heading(?:\s*(?:1|2|3))?|format\s+as\s+heading(?:\s*(?:1|2|3))?|use\s+heading\s*(?:1|2|3)?)(.*)$",
            clean,
            re.I,
        )
        if m_suffix:
            heading_candidate = m_suffix.group(1).strip()
            remainder = m_suffix.group(2).strip()

            # Determine level
            level = 1
            if "heading 2" in clean.lower() or "heading two" in clean.lower():
                level = 2
            elif "heading 3" in clean.lower() or "heading three" in clean.lower():
                level = 3

            # Any subsequent text that was spoken after the formatting command
            subsequent = ""
            # Strip trailing commands like "and make it bold", then see if there's actual body text
            remainder_clean = re.sub(r"^(?:\s*(?:and|then)\s+)?(?:make\s+it\s+bold|make\s+the\s+heading\s+bold|use\s+heading\s*\d)?[.!?,\s]*", "", remainder, flags=re.I).strip()
            if remainder_clean and len(remainder_clean) > 5:
                subsequent = remainder_clean

            return {
                "heading": heading_candidate,
                "level": level,
                "subsequent_paragraph": subsequent,
            }

        return None

    def detect_list_instruction(self, text: str) -> Optional[Dict[str, Any]]:
        """
        Detect spoken bullet or numbered list instructions.
        Examples:
        - "Bullet: First requirement"
        - "Bullet point: Second requirement"
        - "Numbered list: First step"
        """
        clean = text.strip()
        m_bullet = re.match(r"^(?:add\s+a\s+)?(?:bullet|bullet\s+point|bulleted\s+item)(?:\s*:\s*|\s+called\s+|\s+)(.+)$", clean, re.I)
        if m_bullet:
            return {"type": "bullet", "text": m_bullet.group(1).strip()}

        m_number = re.match(r"^(?:add\s+a\s+)?(?:numbered\s+item|numbered\s+list|number\s+item)(?:\s*:\s*|\s+called\s+|\s+)(.+)$", clean, re.I)
        if m_number:
            return {"type": "number", "text": m_number.group(1).strip()}

        return None

    def process_dictation_text(self, text: str) -> Dict[str, Any]:
        """
        Analyze a spoken dictation segment and determine:
        1. Is it a completion command?
        2. Is it a heading instruction?
        3. Is it a list item?
        4. Is it a paragraph / punctuation break?
        5. Ordinary document content.
        """
        clean = text.strip()
        if not clean:
            return {"action": "empty", "text": ""}

        # 1. Completion
        if self.is_dictation_finished(clean):
            return {"action": "finish", "text": clean}

        # 2. Heading
        h_info = self.detect_heading_instruction(clean)
        if h_info:
            return {
                "action": "insert_heading",
                "heading": h_info["heading"],
                "level": h_info["level"],
                "subsequent": h_info.get("subsequent_paragraph", ""),
            }

        # 3. Lists
        list_info = self.detect_list_instruction(clean)
        if list_info:
            return {
                "action": "insert_list_item",
                "list_type": list_info["type"],
                "text": list_info["text"],
            }

        # 4. Standalone paragraph command
        clean_lower = clean.lower().rstrip(".!?")
        if clean_lower in ("new paragraph", "next paragraph"):
            return {"action": "new_paragraph", "text": ""}
        if clean_lower in ("new line", "next line"):
            return {"action": "new_line", "text": ""}

        # 5. Punctuation conversion for ordinary text
        processed_text = clean
        for pattern, replacement in PUNCTUATION_PATTERNS:
            # Only substitute if pattern matches as a clear punctuation command or boundary
            processed_text = re.sub(pattern, replacement, processed_text, flags=re.IGNORECASE)

        return {
            "action": "type_content",
            "raw_text": clean,
            "processed_text": processed_text,
        }


DICTATION_PROCESSOR = DictationProcessor()
