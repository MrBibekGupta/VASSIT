"""
Paraphrasing Manager for Microsoft Word Assistant.
Rewrites document text to improve clarity, vocabulary, professional tone,
or formal academic style while strictly preserving original meaning.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class ParaphrasingManager:
    """Improves tone, clarity, and phrasing of document text."""

    def paraphrase_text(self, text: str, style: str = "professional") -> Tuple[bool, str]:
        """
        Rewrite text according to requested style:
        - "professional": clearer, business-appropriate, active voice.
        - "academic": formal, scholarly tone, rigorous sentence structure.
        - "concise": removes wordiness and redundant phrasing.
        - "clarity": simplifies complex sentences for readability.
        """
        if not text or not text.strip():
            return False, "No text provided for paraphrasing."

        clean = text.strip()

        # 1. Check if configured AI provider is available for advanced paraphrasing
        try:
            from backend.conversational_ai.ai_provider import AI_MANAGER
            preferred = AI_MANAGER.get_preferred_provider()
            if preferred and preferred.name == "OpenAI" and preferred.is_configured():
                style_prompt = {
                    "academic": "Rewrite in a formal academic tone with rigorous structure and scholarly vocabulary.",
                    "professional": "Rewrite in a clear, polished, professional business tone.",
                    "concise": "Make this concise and direct, removing filler words.",
                    "clarity": "Improve clarity and readability while keeping the language simple and accessible.",
                }.get(style.lower(), "Rewrite clearly in a professional tone.")

                messages = [
                    {
                        "role": "system",
                        "content": (
                            f"{style_prompt} Do NOT invent any facts, numbers, citations, or statistics. "
                            "Preserve the author's original meaning completely. Return ONLY the rewritten text."
                        ),
                    },
                    {"role": "user", "content": clean},
                ]
                ok, ai_result = preferred.generate_response(messages, max_tokens=len(clean.split()) * 2 + 50)
                if ok and ai_result and len(ai_result.strip()) > 5:
                    return True, ai_result.strip()
        except Exception as e:
            logger.debug(f"AI paraphrasing skipped or unavailable: {e}")

        # 2. Rule-based / Heuristic Paraphrasing Baseline
        improved = clean

        # Common redundant phrases to tighten
        substitutions = [
            (r"\bdue to the fact that\b", "because"),
            (r"\bin order to\b", "to"),
            (r"\bat this point in time\b", "currently"),
            (r"\butilize\b", "use"),
            (r"\ba large number of\b", "many"),
            (r"\bfor the purpose of\b", "for"),
            (r"\bin the event that\b", "if"),
            (r"\bhas the ability to\b", "can"),
            (r"\bis able to\b", "can"),
            (r"\btake into consideration\b", "consider"),
        ]

        if style.lower() in ("professional", "academic"):
            substitutions.extend([
                (r"\ba lot of\b", "substantial" if style.lower() == "academic" else "significant"),
                (r"\bget\b", "obtain"),
                (r"\bmake sure\b", "ensure"),
                (r"\bfind out\b", "determine"),
                (r"\blook into\b", "investigate"),
                (r"\bshow\b", "demonstrate"),
            ])

        for pat, repl in substitutions:
            improved = re.sub(pat, repl, improved, flags=re.IGNORECASE)

        # Capitalize start
        improved = improved[0].upper() + improved[1:] if improved else ""

        return True, improved


PARAPHRASING_MANAGER = ParaphrasingManager()
