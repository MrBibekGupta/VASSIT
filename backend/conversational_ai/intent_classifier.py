"""
Core Intent Classifier for VA Assist Conversational AI.
Enforces the mandatory 3-way request categorization:
- TYPE A: NORMAL AI CONVERSATION (Direct chatbot answer, no browser opened)
- TYPE B: BACKGROUND INFORMATION SEARCH (Headless search & synthesis, no visible Chrome)
- TYPE C: EXPLICIT APPLICATION OR BROWSER OPERATION (Routes to existing service manager)
"""

from __future__ import annotations
import re
from typing import Dict, Any, Tuple
from backend.information_retrieval.search_orchestrator import SEARCH_ORCHESTRATOR

TYPE_A_CONVERSATION = "TYPE_A_CONVERSATION"
TYPE_B_BACKGROUND_SEARCH = "TYPE_B_BACKGROUND_SEARCH"
TYPE_C_EXPLICIT_OPERATION = "TYPE_C_EXPLICIT_OPERATION"

# Explicit application / browser operational verbs
EXPLICIT_OPERATION_PATTERNS = [
    r"^(?:please\s+)?(?:open|launch|start|run|go to)\s+(?:the\s+)?(?:google\s+)?(?:chrome|browser|youtube|facebook|instagram|tiktok|whatsapp|gmail|email|word|excel|notepad|calculator)\b",
    r"^(?:please\s+)?(?:search(?:\s+(?:on|in|the))?\s+(?:youtube|facebook|instagram|tiktok|twitter|linkedin)\s+(?:for)?)\s+(.+)",
    r"^(?:please\s+)?(?:search(?:\s+for)?|find)\s+(.+?)\s+(?:on|in)\s+(?:youtube|facebook|instagram|tiktok)\b",
    r"^(?:please\s+)?(?:open\s+(?:google\s+)?chrome\s+and\s+search\s+for|search\s+google\s+and\s+open|open\s+(?:the\s+)?first\s+result)\b",
    r"^(?:please\s+)?(?:play|pause|resume|freeze|mute|unmute|next|previous|skip|like|unlike)\s+(?:the\s+)?(?:video|reel|shorts?|audio|sound|song|tiktok)\b",
    r"^(?:compose|draft|send)\s+(?:an?\s+)?(?:email|gmail|message)\b",
    r"^(?:close\s+(?:the\s+)?(?:tab|browser|player)|exit\s+tab|shut\s+tab)\b",
    r"^(?:shut\s*down\s+va\s*assist|exit\s+(?:the\s+)?application|close\s+va\s*assist)\b",
]


class CoreIntentClassifier:
    """Classifies user requests into Type A, Type B, or Type C."""

    def __init__(self, search_orchestrator=SEARCH_ORCHESTRATOR):
        self.search_orchestrator = search_orchestrator

    def classify(self, raw_input: str) -> str:
        """Convenience method returning just the string type: TYPE_A, TYPE_B, or TYPE_C."""
        req_type, _ = self.classify_request(raw_input)
        return req_type

    def classify_request(self, raw_input: str) -> Tuple[str, Dict[str, Any]]:
        """
        Classifies input into:
        (TYPE_A_CONVERSATION | TYPE_B_BACKGROUND_SEARCH | TYPE_C_EXPLICIT_OPERATION, metadata)
        """
        clean = (raw_input or "").strip()
        lower = clean.lower()

        if not clean:
            return TYPE_A_CONVERSATION, {"reason": "empty"}

        # 1. TYPE C — EXPLICIT APPLICATION OR BROWSER OPERATION
        for pat in EXPLICIT_OPERATION_PATTERNS:
            if re.search(pat, lower):
                return TYPE_C_EXPLICIT_OPERATION, {
                    "pattern": pat,
                    "reason": "Explicit application or external browser automation operation requested.",
                }

        # 2. TYPE B — BACKGROUND INFORMATION SEARCH
        # Questions asking for current facts, living political leaders, live statistics, or breaking news
        if self.search_orchestrator.needs_background_search(clean):
            return TYPE_B_BACKGROUND_SEARCH, {
                "reason": "Query requires current live verification or temporal information.",
            }

        # 3. TYPE A — NORMAL AI CONVERSATION (Default)
        return TYPE_A_CONVERSATION, {
            "reason": "Default conversational interaction, question answering, or knowledge explanation.",
        }


CORE_INTENT_CLASSIFIER = CoreIntentClassifier()
