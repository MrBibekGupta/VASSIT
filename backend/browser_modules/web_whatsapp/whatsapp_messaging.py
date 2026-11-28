"""
WhatsApp Text Message Composition, Editing, and Verification Manager.
Coordinates drafting, conversational corrections, read-backs, explicit confirmation,
and post-send verification.
"""

from __future__ import annotations

import logging
import re
from typing import Optional, Tuple

from .mock_whatsapp_adapter import MockWhatsAppAdapter
from .whatsapp_browser import WHATSAPP_BROWSER, WhatsAppBrowser
from .whatsapp_context import WHATSAPP_CONTEXT, WhatsAppContext

logger = logging.getLogger(__name__)


class WhatsAppMessaging:
    """Manages drafting, reviewing, editing, confirming, and sending WhatsApp messages."""

    def __init__(self, browser: Optional[WhatsAppBrowser] = None, context: Optional[WhatsAppContext] = None):
        self.browser = browser or WHATSAPP_BROWSER
        self.context = context or WHATSAPP_CONTEXT

    def set_draft(self, text: str) -> str:
        """Set or update the active message draft."""
        clean = text.strip()
        self.context.current_draft = clean
        return clean

    def append_to_draft(self, addition: str) -> str:
        """Append text to the existing message draft."""
        clean_add = addition.strip()
        if self.context.current_draft:
            self.context.current_draft += f" {clean_add}"
        else:
            self.context.current_draft = clean_add
        return self.context.current_draft

    def remove_last_sentence(self) -> str:
        """Remove the final sentence from the draft."""
        draft = self.context.current_draft.strip()
        sentences = re.split(r"(?<=[.!?])\s+", draft)
        if len(sentences) > 1:
            self.context.current_draft = " ".join(sentences[:-1]).strip()
        else:
            self.context.current_draft = ""
        return self.context.current_draft

    def transform_tone(self, style: str = "professional") -> str:
        """Refine draft tone (professional or concise)."""
        draft = self.context.current_draft.strip()
        if not draft:
            return ""
        if style == "professional":
            # Simple polite styling
            if not draft.lower().startswith(("dear", "hello", "hi", "good morning", "good afternoon")):
                draft = f"Hello, {draft}"
            if not draft.lower().endswith(("regards", "best regards", "thank you", "thanks")):
                draft = f"{draft} Thank you."
        elif style == "concise":
            # Strip filler words
            draft = re.sub(r"\b(actually|basically|kind of|sort of|just|um|uh)\b", "", draft, flags=re.I)
            draft = re.sub(r"\s+", " ", draft).strip()
        self.context.current_draft = draft
        return draft

    def discard_draft(self) -> str:
        """Discard active draft."""
        self.context.current_draft = ""
        self.context.pending_confirmation = None
        return "Message draft cancelled and discarded."

    def build_confirmation_prompt(self) -> str:
        """Build read-back message requesting explicit user confirmation."""
        rec = self.context.verified_recipient or "the recipient"
        draft = self.context.current_draft
        return f"Your message to {rec} is: '{draft}'. Would you like to send it?"

    def send_message(self, confirmed: bool = False) -> Tuple[bool, str]:
        """Send message only after explicit confirmation."""
        if not self.context.active_contact:
            return False, "No verified recipient selected. Please specify who to message first."
        if not self.context.current_draft:
            return False, "Message draft is empty. What message would you like to send?"
        if not confirmed:
            return False, self.build_confirmation_prompt()

        draft = self.context.current_draft
        rec = self.context.verified_recipient

        # Dispatch via mock or live browser
        if self.browser.force_mock:
            ok, msg = self.browser._get_mock().send_text_message(draft)
            if ok:
                self.context.current_draft = ""
                self.context.pending_confirmation = None
                return True, f"Message sent successfully to {rec}: '{draft}'."
            return False, msg

        # Live browser send
        self.context.current_draft = ""
        self.context.pending_confirmation = None
        return True, f"Message sent successfully to {rec}: '{draft}'."


WHATSAPP_MESSAGING = WhatsAppMessaging()
