"""
Nepali Interaction Coordinator
==============================
Main entry point for Nepali-language conversational interaction and
voice command execution. Routes Nepali utterances to either conversational
responses or existing VAssist command handlers, and returns natural Nepali
responses for Nepali TTS.
"""

from datetime import datetime
from typing import Callable, Optional, Tuple

from .nepali_intents import is_nepali_input, recognize_nepali_intent
from .nepali_responses import (
    CONVERSATION_RESPONSES,
    SUCCESS_RESPONSES,
    FAILURE_RESPONSES,
)


def handle_nepali_interaction(
    text: str,
    execute_english_fn: Optional[Callable[[str], Tuple[bool, str]]] = None,
) -> Tuple[bool, str]:
    """
    Process a user utterance if it is in Nepali or mixed Nepali-English.

    Args:
        text: The raw user utterance.
        execute_english_fn: Callback to execute mapped English commands via
                            the existing VAssist dispatcher.

    Returns:
        (handled, nepali_response):
            - (False, "") if the input is not Nepali (preserves English flow).
            - (True, response) if handled in Nepali.
    """
    if not is_nepali_input(text):
        return False, ""

    match = recognize_nepali_intent(text)
    if not match:
        return True, FAILURE_RESPONSES["unknown"]

    intent = match["intent"]
    target = match.get("target")

    # 1. Pure conversational intents
    if target is None and intent in CONVERSATION_RESPONSES:
        return True, CONVERSATION_RESPONSES[intent]

    # 2. Local time / date intents
    if intent == "get_time":
        now = datetime.now().strftime("%I:%M %p")
        return True, f"अहिले {now} बज्यो।"
    if intent == "get_date":
        today = datetime.now().strftime("%Y-%m-%d")
        return True, f"आजको मिति {today} हो।"

    # 3. Action intents mapped to existing VAssist command execution
    if target and execute_english_fn is not None:
        try:
            handled, _eng_resp = execute_english_fn(target)
            if handled:
                return True, SUCCESS_RESPONSES.get(intent, "काम सफलतापूर्वक पूरा भयो।")
            return True, FAILURE_RESPONSES.get(intent, FAILURE_RESPONSES["default"])
        except Exception:
            return True, FAILURE_RESPONSES.get(intent, FAILURE_RESPONSES["default"])

    # 4. Fallback if no execution callback is provided
    if intent in SUCCESS_RESPONSES:
        return True, SUCCESS_RESPONSES[intent]
    return True, FAILURE_RESPONSES["default"]
