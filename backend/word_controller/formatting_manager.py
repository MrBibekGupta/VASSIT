"""
Formatting Manager for Microsoft Word Assistant.
Applies styles, alignments, font sizing, lists, and character formatting
to active selections or target ranges in Microsoft Word.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, Optional

from .word_controller import WordController

logger = logging.getLogger(__name__)


class FormattingManager:
    """Manages document styles, paragraph formatting, and font attributes."""

    def apply_spoken_formatting(self, instruction: str, wc: WordController) -> str:
        """
        Interpret natural language formatting requests and apply them via Word COM.
        """
        wc.ensure_document()
        sel = wc.word.Selection
        clean = instruction.lower().strip()

        # 1. Bold
        if "bold" in clean:
            sel.Font.Bold = not sel.Font.Bold
            state = "bold" if sel.Font.Bold else "regular"
            return f"Formatting changed to {state}."

        # 2. Italic
        if "italic" in clean:
            sel.Font.Italic = not sel.Font.Italic
            state = "italic" if sel.Font.Italic else "regular"
            return f"Formatting changed to {state}."

        # 3. Underline
        if "underline" in clean:
            sel.Font.Underline = 1 if not sel.Font.Underline else 0
            state = "underlined" if sel.Font.Underline else "normal"
            return f"Formatting changed to {state}."

        # 4. Heading styles
        if "heading 1" in clean or "heading one" in clean:
            try:
                sel.Style = "Heading 1"
            except Exception:
                sel.Font.Size = 16
                sel.Font.Bold = True
            return "Applied Heading 1 style."

        if "heading 2" in clean or "heading two" in clean:
            try:
                sel.Style = "Heading 2"
            except Exception:
                sel.Font.Size = 14
                sel.Font.Bold = True
            return "Applied Heading 2 style."

        if "heading 3" in clean or "heading three" in clean:
            try:
                sel.Style = "Heading 3"
            except Exception:
                sel.Font.Size = 12
                sel.Font.Bold = True
            return "Applied Heading 3 style."

        if "title" in clean:
            try:
                sel.Style = "Title"
            except Exception:
                sel.Font.Size = 20
                sel.Font.Bold = True
            return "Applied Title style."

        # 5. Lists
        if "bullet" in clean:
            try:
                sel.Range.ListFormat.ApplyBulletDefault()
                return "Applied bullet list."
            except Exception as e:
                logger.error(f"Bullet format error: {e}")
                return "Could not apply bullet points."

        if "numbered list" in clean or "numbering" in clean or "numbered" in clean:
            try:
                sel.Range.ListFormat.ApplyNumberDefault()
                return "Applied numbered list."
            except Exception as e:
                logger.error(f"Numbering format error: {e}")
                return "Could not apply numbered list."

        # 6. Alignment
        if "center" in clean:
            try:
                sel.ParagraphFormat.Alignment = 1  # wdAlignParagraphCenter
                return "Aligned text to center."
            except Exception:
                pass
        if "left align" in clean or "align left" in clean:
            try:
                sel.ParagraphFormat.Alignment = 0  # wdAlignParagraphLeft
                return "Aligned text to left."
            except Exception:
                pass
        if "right align" in clean or "align right" in clean:
            try:
                sel.ParagraphFormat.Alignment = 2  # wdAlignParagraphRight
                return "Aligned text to right."
            except Exception:
                pass
        if "justify" in clean:
            try:
                sel.ParagraphFormat.Alignment = 3  # wdAlignParagraphJustify
                return "Justified text alignment."
            except Exception:
                pass

        # 7. Font size
        if "increase font" in clean or "larger font" in clean or "bigger font" in clean:
            try:
                sel.Font.Size += 2
                return f"Increased font size to {sel.Font.Size}."
            except Exception:
                pass
        if "decrease font" in clean or "smaller font" in clean:
            try:
                sel.Font.Size = max(8, sel.Font.Size - 2)
                return f"Decreased font size to {sel.Font.Size}."
            except Exception:
                pass

        # 8. Reset / Normal
        if "normal" in clean or "clear formatting" in clean:
            try:
                sel.ClearFormatting()
                sel.Style = "Normal"
                sel.Font.Bold = False
                sel.Font.Italic = False
                sel.Font.Underline = 0
                return "Returned to normal paragraph formatting."
            except Exception:
                pass

        return wc.apply_formatting(instruction)


FORMATTING_MANAGER = FormattingManager()
