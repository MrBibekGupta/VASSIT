"""
Grammar and Spelling Corrector for Microsoft Word Assistant.
Corrects grammar, spelling, punctuation, capitalization, and syntax errors
strictly while preserving the original meaning and without inventing facts.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Common grammatical and spelling corrections dictionary
COMMON_CORRECTIONS = [
    # Subject-verb agreement & common contractions
    (r"\bi\s+is\b", "I am"),
    (r"\bthey\s+is\b", "they are"),
    (r"\bwe\s+is\b", "we are"),
    (r"\byou\s+is\b", "you are"),
    (r"\bhe\s+are\b", "he is"),
    (r"\bshe\s+are\b", "she is"),
    (r"\bit\s+are\b", "it is"),
    (r"\bdont\b", "don't"),
    (r"\bcant\b", "can't"),
    (r"\bwont\b", "won't"),
    (r"\bdidnt\b", "didn't"),
    (r"\bdoesnt\b", "doesn't"),
    (r"\bisnt\b", "isn't"),
    (r"\barent\b", "aren't"),
    (r"\bwasnt\b", "wasn't"),
    (r"\bwerent\b", "weren't"),
    (r"\bwouldnt\b", "wouldn't"),
    (r"\bcouldnt\b", "couldn't"),
    (r"\bshouldnt\b", "shouldn't"),
    # Common misspellings in tech and academic writing
    (r"\bteh\b", "the"),
    (r"\brecieve\b", "receive"),
    (r"\bacquire\b", "acquire"),
    (r"\bseperate\b", "separate"),
    (r"\buntill\b", "until"),
    (r"\boccured\b", "occurred"),
    (r"\bdevelopement\b", "development"),
    (r"\benviroment\b", "environment"),
    (r"\bgoverment\b", "government"),
    (r"\bdefinately\b", "definitely"),
    (r"\bacheive\b", "achieve"),
    (r"\bthier\b", "their"),
    (r"\bgrammer\b", "grammar"),
    (r"\buntill\b", "until"),
    # Spacing and punctuation artifacts
    (r"\s+([,.!?;:])", r"\1"),
    (r"([,.!?;:])([A-Za-z])", r"\1 \2"),
]


class GrammarCorrector:
    """Corrects grammar and spelling errors in document text."""

    def correct_text(self, text: str) -> Tuple[str, List[str]]:
        """
        Correct spelling, grammar, and capitalization.
        Returns (corrected_text, list_of_changes).
        """
        if not text or not text.strip():
            return "", []

        original = text
        corrected = text
        changes = []

        # 1. Apply rule-based grammar and spelling fixes
        for pattern, replacement in COMMON_CORRECTIONS:
            matches = list(re.finditer(pattern, corrected, flags=re.IGNORECASE))
            if matches:
                for m in matches:
                    matched_str = m.group(0)
                    if matched_str.lower() != replacement.lower():
                        changes.append(f"Corrected '{matched_str}' to '{replacement}'")
                corrected = re.sub(pattern, replacement, corrected, flags=re.IGNORECASE)

        # 2. Fix capitalization at sentence starts
        def cap_sentence(m):
            return m.group(1) + m.group(2).upper()

        corrected = re.sub(r"(^|[.!?]\s+)([a-z])", cap_sentence, corrected)

        # 3. Capitalize standalone 'i'
        corrected = re.sub(r"\b(i)\b", "I", corrected)

        # 4. Optional consultation of conversational AI provider if available
        try:
            from backend.conversational_ai.ai_provider import AI_MANAGER
            preferred = AI_MANAGER.get_preferred_provider()
            if preferred and preferred.name == "OpenAI" and preferred.is_configured():
                messages = [
                    {
                        "role": "system",
                        "content": (
                            "You are a professional copyeditor. Correct grammatical, spelling, and punctuation errors "
                            "in the user's text. Preserve the original meaning exactly without adding commentary, "
                            "disclaimers, or invented facts. Return ONLY the corrected text."
                        ),
                    },
                    {"role": "user", "content": corrected},
                ]
                ok, ai_corrected = preferred.generate_response(messages, max_tokens=len(corrected.split()) * 2 + 50)
                if ok and ai_corrected and len(ai_corrected.strip()) > 5:
                    corrected = ai_corrected.strip()
                    changes.append("AI grammar and style enhancement applied.")
        except Exception as e:
            logger.debug(f"AI grammar enhancement skipped: {e}")

        return corrected, changes


GRAMMAR_CORRECTOR = GrammarCorrector()
