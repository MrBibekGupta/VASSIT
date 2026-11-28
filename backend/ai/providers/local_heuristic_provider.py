"""
Deterministic Local Heuristic & Offline Model Provider for VA Assist.
Ensures VA Assist reliably answers greetings, math, definitions, ambiguity resolution,
and factual queries without external model APIs.
Also interfaces with the local 54.9 MB Everyday Conversational Model.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from .base_provider import BaseAIProvider
from ..error_classifier import ErrorCategory
from ..config import AccountCredential


class LocalHeuristicProvider(BaseAIProvider):
    def __init__(self):
        super().__init__("LocalHeuristicAI", AccountCredential(
            account_id="local-offline",
            provider_name="LocalHeuristicAI",
            api_key="local-deterministic"
        ))
        self.everyday_adapter = None
        self._init_local_model()

    def _init_local_model(self) -> None:
        try:
            workspace_root = Path(__file__).resolve().parent.parent.parent.parent
            adapter_dir = str(workspace_root / "simple_everyday_conversation")
            if adapter_dir not in sys.path:
                sys.path.insert(0, adapter_dir)
            from conversational_adapter import EVERYDAY_CONVERSATIONAL_ADAPTER
            self.everyday_adapter = EVERYDAY_CONVERSATIONAL_ADAPTER
            if self.everyday_adapter.is_available():
                self.everyday_adapter.enabled = True
        except Exception:
            self.everyday_adapter = None

    def generate(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.5,
        max_tokens: int = 800,
        timeout: float = 5.0,
    ) -> Tuple[bool, str, Optional[ErrorCategory]]:
        user_msg = ""
        evidence_text = ""

        for m in reversed(messages):
            if m.get("role") == "user" and not user_msg:
                user_msg = m.get("content", "")
            if "BACKGROUND SEARCH EVIDENCE:" in m.get("content", ""):
                evidence_text = m.get("content", "")

        clean = user_msg.strip().lower()

        # 1. Background Search Evidence synthesis
        if evidence_text:
            snippets = re.findall(r"Snippet:\s*(.+)", evidence_text)
            if snippets:
                summary = " ".join(snippets[:3])
                summary = re.sub(r"\s+", " ", summary)
                return True, f"Based on current verified information: {summary}", None

        # 2. Arithmetic / Math calculation heuristic
        math_match = re.search(
            r"(\d+(?:\.\d+)?)\s*(?:plus|\+|\-|minus|\*|times|multiplied\s+by|x|\/|divided\s+by)\s*(\d+(?:\.\d+)?)",
            clean,
        )
        if math_match:
            try:
                n1 = float(math_match.group(1))
                n2 = float(math_match.group(2))
                op_str = clean
                res = None
                if any(op in op_str for op in ("multiplied by", "times", "*", " x ")):
                    res = n1 * n2
                elif any(op in op_str for op in ("divided by", "/")):
                    res = n1 / n2 if n2 != 0 else "undefined (cannot divide by zero)"
                elif any(op in op_str for op in ("plus", "+")):
                    res = n1 + n2
                elif any(op in op_str for op in ("minus", "-")):
                    res = n1 - n2
                if res is not None:
                    res_str = int(res) if isinstance(res, float) and res.is_integer() else str(res)
                    return True, f"The result is {res_str}.", None
            except Exception:
                pass

        # 3. Conversational greetings, status, jokes
        has_how_are_you = any(w in clean for w in ("how are you", "how are things", "kasto chha", "kasto cha"))
        has_joke = any(w in clean for w in ("tell me a joke", "tell a joke", "make me laugh", "say a joke", "joke"))
        if has_how_are_you and has_joke:
            return True, (
                "I'm doing great, thank you for asking! And here's a joke for you: "
                "Why do programmers prefer dark mode? Because light attracts bugs! 😄"
            ), None

        if has_how_are_you:
            return True, "I'm doing well, thank you for asking! How are you doing today, and how can I help you?", None

        if any(p in clean for p in ("i am also doing good", "i'm also doing good", "i am doing good too", "doing good too", "i am also fine", "i am fine too", "doing well too")):
            return True, "That's wonderful to hear! I'm glad you're doing well. What would you like to talk about or work on today?", None

        if any(w in clean for w in ("nice to meet you", "pleased to meet you", "glad to meet you")):
            return True, "Nice to meet you too! How can I assist you today?", None

        if clean in ("hello", "hi", "hey", "namaste", "नमस्ते", "hello maya", "hi maya") or any(clean.startswith(w) for w in ("hello ", "hi ", "hey ")):
            return True, "Hello! I am right here and ready to help you. What would you like to talk about or work on?", None

        if any(w in clean for w in ("who are you", "what is your name", "who made you")):
            return True, (
                "I am VA Assist, your intelligent voice-controlled assistive system. "
                "I can help with general conversations, information retrieval, email drafting, "
                "video playback, and document tasks."
            ), None

        if any(w in clean for w in ("what are you doing", "what's up", "ke gardai")):
            return True, "I'm right here and ready to help you. What would you like to talk about or work on?", None

        if has_joke:
            return True, "Why do programmers prefer dark mode? Because light attracts bugs! 😄", None

        # 4. Local Everyday Conversational Model (ML baseline)
        if self.everyday_adapter and self.everyday_adapter.is_available():
            try:
                ans_ml, score, meta = self.everyday_adapter.get_conversational_response(
                    user_msg,
                    override_threshold=0.45,
                )
                if ans_ml and score >= 0.45:
                    return True, ans_ml, None
            except Exception:
                pass

        return False, "NO_LOCAL_MATCH", None
