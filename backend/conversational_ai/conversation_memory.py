"""
Conversation Memory & Multi-Turn Context Manager for VA Assist Conversational AI.
Tracks conversation turns, active topics, entities, and resolves anaphoric pronouns
across sequential user interactions.
"""

from __future__ import annotations
import re
import time
from typing import List, Dict, Any, Optional, Tuple


class ConversationMemory:
    """Maintains active session memory for the conversational chatbot."""

    def __init__(self, max_turns: int = 20):
        self.max_turns = max_turns
        self.turns: List[Dict[str, Any]] = []
        self.current_topic: str = ""
        self.last_user_query: str = ""
        self.last_assistant_response: str = ""

    def reset(self):
        self.turns.clear()
        self.current_topic = ""
        self.last_user_query = ""
        self.last_assistant_response = ""

    def add_turn(
        self,
        user_message: str,
        assistant_response: str,
        intent_type: str = "TYPE_A_CONVERSATION",
        metadata: Optional[Dict[str, Any]] = None,
    ):
        turn = {
            "turn_index": len(self.turns) + 1,
            "timestamp": time.time(),
            "user": user_message,
            "assistant": assistant_response,
            "intent_type": intent_type,
            "metadata": metadata or {},
        }
        self.turns.append(turn)
        if len(self.turns) > self.max_turns:
            self.turns = self.turns[-self.max_turns:]

        self.last_user_query = user_message
        self.last_assistant_response = assistant_response

        # Update active topic heuristic
        extracted_topic = self._extract_subject(user_message)
        if extracted_topic:
            self.current_topic = extracted_topic

    def _extract_subject(self, text: str) -> Optional[str]:
        clean = (text or "").strip()
        m = re.search(r"^(?:what\s+is|who\s+is|explain|tell\s+me\s+about|define)\s+(?:the\s+|a\s+|an\s+)?(.+)", clean, re.I)
        if m:
            sub = m.group(1).rstrip("?.!,:;")
            return sub.strip()
        return None

    def resolve_pronouns(self, utterance: str) -> Tuple[str, bool]:
        """
        Resolve anaphoric pronouns ("it", "its", "that", "this concept", "यसको")
        to the active conversational topic.
        """
        raw = (utterance or "").strip()
        lower = raw.lower()

        if not self.current_topic:
            return raw, False

        topic = self.current_topic
        modified = False
        resolved = raw

        # Pattern: "what are its advantages / features / disadvantages"
        if re.search(r"\b(?:its|it's)\b", lower):
            resolved = re.sub(r"\b(?:its|it's)\b", f"{topic}'s", resolved, flags=re.I)
            modified = True

        # Pattern: "give me an example of it / that / this"
        if re.search(r"\b(?:of\s+it|of\s+that|of\s+this)\b", lower):
            resolved = re.sub(r"\b(?:of\s+it|of\s+that|of\s+this)\b", f"of {topic}", resolved, flags=re.I)
            modified = True

        # Pattern: "compare it with X / compare that with X"
        if re.search(r"\b(?:compare\s+it\s+with|compare\s+that\s+with)\b", lower):
            resolved = re.sub(r"\b(?:compare\s+it\s+with|compare\s+that\s+with)\b", f"compare {topic} with", resolved, flags=re.I)
            modified = True

        # Pattern: "explain that in simple language / explain it simply"
        if re.search(r"\b(?:explain\s+(?:that|it)|simplify\s+(?:that|it))\b", lower):
            resolved = re.sub(r"\b(?:explain\s+(?:that|it)|simplify\s+(?:that|it))\b", f"explain {topic}", resolved, flags=re.I)
            modified = True

        # Nepali pronoun: "यसको / त्यसको"
        if "यसको" in raw or "त्यसको" in raw:
            resolved = resolved.replace("यसको", f"{topic} को").replace("त्यसको", f"{topic} को")
            modified = True

        return resolved, modified

    def clear(self):
        """Reset conversation memory and active topic."""
        self.turns = []
        self.current_topic = None

    def get_history_for_prompt(self, max_messages: int = 6) -> List[Dict[str, str]]:
        """Format recent turns for model input messages."""
        messages: List[Dict[str, str]] = []
        recent = self.turns[-max_messages:]
        for turn in recent:
            messages.append({"role": "user", "content": turn["user"]})
            messages.append({"role": "assistant", "content": turn["assistant"]})
        return messages


CONVERSATION_MEMORY = ConversationMemory()
