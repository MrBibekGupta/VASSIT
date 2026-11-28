"""
Natural Emotional & Conversational Expression Engine for VA Assist.

Selects contextually appropriate conversational expressions and speech styling:
- Surprise and excitement
- Thinking and consideration
- Positive reactions
- Understanding and empathy
- Conversational transitions

Enforces intelligent emotional rules:
- Celebrates user achievements and good news naturally.
- Empathizes with user tiredness or difficulties.
- Engages thoughtfully with complex or philosophical queries.
- Prepares structured transitions for factual retrieval.
- Remains direct and concise for simple commands without unnecessary emotional filler.
- Modulates speech prosody (rate, rhythm, pauses) where supported by the TTS engine.
- Preserves distinct English and Nepali voice rendering.
"""

from __future__ import annotations

import logging
import random
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# 30 Canonical Conversational Expressions Categorized
# ---------------------------------------------------------------------------

EXPRESSIONS_SURPRISE_EXCITEMENT: List[str] = [
    "Wow!",
    "Oh, wow!",
    "That's amazing!",
    "That's incredible!",
    "Really? That's exciting!",
    "No way, that's fantastic!",
]

EXPRESSIONS_THINKING_CONSIDERATION: List[str] = [
    "Hmm...",
    "Let me think.",
    "Interesting...",
    "That's an interesting question.",
    "Let's see...",
    "Well, here's what I think.",
]

EXPRESSIONS_POSITIVE_REACTIONS: List[str] = [
    "That's great!",
    "Good to hear that!",
    "Fantastic!",
    "Excellent!",
    "That's wonderful!",
    "I'm glad to hear that!",
]

EXPRESSIONS_UNDERSTANDING_EMPATHY: List[str] = [
    "I see what you mean.",
    "That makes sense.",
    "I understand.",
    "Oh, I see.",
    "That sounds difficult.",
    "I can understand why you feel that way.",
]

EXPRESSIONS_TRANSITIONS: List[str] = [
    "Absolutely!",
    "Of course!",
    "Here's the interesting part.",
    "Let me explain.",
    "Actually, there's something important here.",
    "Here's what I found.",
]

ALL_30_EXPRESSIONS: List[str] = (
    EXPRESSIONS_SURPRISE_EXCITEMENT
    + EXPRESSIONS_THINKING_CONSIDERATION
    + EXPRESSIONS_POSITIVE_REACTIONS
    + EXPRESSIONS_UNDERSTANDING_EMPATHY
    + EXPRESSIONS_TRANSITIONS
)

# ---------------------------------------------------------------------------
# Tone Classification Categories
# ---------------------------------------------------------------------------
TONE_EXCITED = "excited"
TONE_HAPPY = "happy"
TONE_THOUGHTFUL = "thoughtful"
TONE_EMPATHETIC = "empathetic"
TONE_FACTUAL = "factual"
TONE_DIRECT = "direct"
TONE_NEUTRAL = "neutral"

# Speech rate adjustments for expressive TTS
PROSODY_RATES = {
    TONE_EXCITED: 180,     # Brisk, energetic
    TONE_HAPPY: 175,       # Upbeat
    TONE_THOUGHTFUL: 155,  # Measured, reflective
    TONE_EMPATHETIC: 150,  # Slower, calm, reassuring
    TONE_FACTUAL: 165,     # Clear, standard
    TONE_DIRECT: 170,      # Direct execution
    TONE_NEUTRAL: 165,     # Baseline
}


class EmotionalExpressionEngine:
    """
    Analyzes user statement and conversational context to select natural
    expressive phrases and appropriate speech delivery styles.
    """

    def __init__(self):
        self._last_selected_expression: Optional[str] = None

    def analyze_tone_and_intent(self, user_text: str, is_command: bool = False) -> str:
        """
        Determine the emotional tone of the user input.
        """
        text = str(user_text or "").strip().lower()
        if not text:
            return TONE_NEUTRAL

        # If it is an explicit computer/browser/editing command, use direct tone
        if is_command or any(text.startswith(p) for p in (
            "open ", "launch ", "start ", "close ", "play ", "pause ", "mute ",
            "set cell", "save ", "attach ", "send ", "compose ", "write email", "what time", "tell me time",
        )):
            return TONE_DIRECT

        # 1. Good News, Achievements, Celebrations
        good_news_patterns = [
            r"\b(?:i\s+)?passed\b",
            r"\b(?:i\s+)?completed\s+(?:my\s+)?.*?\b(?:project|thesis|exam|work|assignment|degree)\b",
            r"\b(?:i\s+)?bought\s+(?:a\s+)?(?:new\s+)?(?:laptop|car|phone|house|watch)\b",
            r"\b(?:i\s+)?(?:got\s+promoted|promoted|got\s+(?:a\s+)?(?:job|promotion|hired|promoted|bonus|award|prize|A\+|100%))\b",
            r"\b(?:i\s+)?won\s+(?:the\s+)?(?:lottery|competition|match|game|hackathon)\b",
            r"\b(?:great|fantastic|amazing|wonderful|awesome)\s+news\b",
            r"\b(?:we\s+did\s+it|i\s+did\s+it|success|celebrate)\b",
        ]
        for p in good_news_patterns:
            if re.search(p, text):
                return TONE_EXCITED

        # 2. Tiredness, Sadness, Difficulties, Frustrations
        empathy_patterns = [
            r"\b(?:feeling\s+)?(?:tired|exhausted|drained|fatigued|sleepy)\b",
            r"\b(?:had\s+a\s+)?(?:.*\b)?(?:long|hard|rough|tough|terrible|exhausting|stressful)\s+day\b",
            r"\b(?:i\s+am\s+|feeling\s+)?(?:sad|depressed|unhappy|down|upset|heartbroken)\b",
            r"\b(?:i\s+)?failed\s+(?:my\s+)?(?:exam|test|interview)\b",
            r"\b(?:i\s+lost\s+my|sick|ill|headache|pain|hurts)\b",
            r"\b(?:stressed|stressful|anxious|worried|overwhelmed)\b",
            r"\b(?:rough|difficult|terrible|bad)\s+day\b",
        ]
        for p in empathy_patterns:
            if re.search(p, text):
                return TONE_EMPATHETIC

        # 3. Thoughtful, Philosophical, Deep, or Surprising questions
        thoughtful_patterns = [
            r"\b(?:what\s+do\s+you\s+think\s+about|do\s+you\s+think|your\s+opinion)\b",
            r"\b(?:why\s+do\s+humans|meaning\s+of\s+life|consciousness|quantum|universe)\b",
            r"\b(?:is\s+it\s+possible|can\s+machines|future\s+of\s+ai)\b",
            r"\b(?:difficult\s+question|hard\s+to\s+say|philosophical)\b",
        ]
        for p in thoughtful_patterns:
            if re.search(p, text):
                return TONE_THOUGHTFUL

        # 4. Factual Inquiries
        factual_patterns = [
            r"^(?:what\s+is|who\s+is|where\s+is|when\s+was|how\s+many|capital\s+of|define|explain)\b",
            r"\b(?:latest\s+news|weather\s+in|population\s+of|distance\s+between)\b",
        ]
        for p in factual_patterns:
            if re.search(p, text):
                return TONE_FACTUAL

        return TONE_NEUTRAL

    analyze_user_tone = analyze_tone_and_intent

    def select_expression(self, tone: str, user_text: str = "") -> Optional[str]:
        """
        Select a context-appropriate opening expression based on the detected tone.
        Returns None for direct commands or when no expression is warranted.
        """
        if tone == TONE_DIRECT:
            return None

        pool: List[str] = []
        if tone == TONE_EXCITED:
            pool = EXPRESSIONS_SURPRISE_EXCITEMENT + [
                "That's great!", "Fantastic!", "That's wonderful!"
            ]
        elif tone == TONE_HAPPY:
            pool = EXPRESSIONS_POSITIVE_REACTIONS
        elif tone == TONE_EMPATHETIC:
            pool = EXPRESSIONS_UNDERSTANDING_EMPATHY + ["Hmm..."]
        elif tone == TONE_THOUGHTFUL:
            pool = EXPRESSIONS_THINKING_CONSIDERATION
        elif tone == TONE_FACTUAL:
            # For factual queries, use light transitions or direct delivery
            pool = ["Here's what I found.", "Certainly.", "Here's what you need to know."]
        else:
            return None

        candidates = [e for e in pool if e != self._last_selected_expression]
        if not candidates:
            candidates = pool

        chosen = random.choice(candidates)
        self._last_selected_expression = chosen
        return chosen

    def craft_expressive_response(
        self,
        user_text: str,
        base_answer: str,
        is_command: bool = False,
    ) -> Tuple[str, str, int]:
        """
        Enhance a base assistant answer with a natural conversational expression
        and determine speech prosody (speech rate).

        Returns:
            (expressive_response_text, tone_category, recommended_speech_rate)
        """
        clean_user = str(user_text or "").strip()
        clean_base = str(base_answer or "").strip()

        tone = self.analyze_tone_and_intent(clean_user, is_command=is_command)
        prosody_rate = PROSODY_RATES.get(tone, 165)

        # Do not alter direct commands or empty responses
        if tone == TONE_DIRECT or not clean_base:
            return clean_base, tone, prosody_rate

        # Do not double-prefix if the base answer already starts with an expressive interjection
        already_expressive = any(
            clean_base.lower().startswith(exp.lower().rstrip("!.,?"))
            for exp in ALL_30_EXPRESSIONS
        )
        if already_expressive:
            return clean_base, tone, prosody_rate

        # Context-specific tailored responses
        lower_user = clean_user.lower()

        # Specific user situation 1: Examination / Achievement
        if re.search(r"\bpassed\s+(?:my\s+)?exam(?:ination)?\b", lower_user):
            expr = "Wow! That's fantastic. Congratulations!"
            if not clean_base.lower().startswith("congrat"):
                return f"{expr} {clean_base}", tone, prosody_rate
            return f"Wow! {clean_base}", tone, prosody_rate

        # Specific user situation 2: Tired today
        if re.search(r"\b(?:feeling|am)\s+tired\b|\bhad\s+a\s+long\s+day\b", lower_user):
            expr = "Hmm, sounds like you've had a long day."
            if "rest" in clean_base.lower() or "relax" in clean_base.lower():
                return f"{expr} {clean_base}", tone, prosody_rate
            return f"{expr} Try taking a little rest. {clean_base}", tone, prosody_rate

        # Specific user situation 3: Bought new item (e.g. laptop)
        m_bought = re.search(r"\bbought\s+(?:a\s+)?(?:new\s+)?([a-zA-Z]+)\b", lower_user)
        if m_bought:
            item = m_bought.group(1)
            expr = f"Oh, that's exciting! What {item} did you get?"
            if not clean_base or clean_base.startswith("I "):
                return expr, tone, prosody_rate

        # Specific user situation 4: Completed project
        if re.search(r"\bcompleted\s+(?:my\s+)?project\b", lower_user):
            expr = "That's amazing! Congratulations on completing it."
            if not clean_base.lower().startswith("congrat"):
                return f"{expr} {clean_base}", tone, prosody_rate

        # General expression selection
        prefix = self.select_expression(tone, user_text=clean_user)
        if prefix:
            # If base answer starts with a capital letter, natural separator
            combined = f"{prefix} {clean_base}"
            return combined, tone, prosody_rate

        return clean_base, tone, prosody_rate


# Global singleton engine
EMOTIONAL_EXPRESSION_ENGINE = EmotionalExpressionEngine()
