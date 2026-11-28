"""
WhatsApp Context Manager for VA Assist.
Maintains conversation, recipient, message draft, attachment, voice note,
call state, and pronoun reference resolution across multi-turn interactions.
"""

from __future__ import annotations

import logging
import re
import time
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class WhatsAppContext:
    """Manages multi-turn conversation and task state for WhatsApp."""

    def __init__(self):
        self.active_platform: str = "web"
        self.active_contact: Optional[Dict[str, Any]] = None
        self.verified_recipient: str = ""
        self.contact_type: str = "individual"  # "individual" | "group"
        self.current_draft: str = ""
        self.current_attachment: Optional[Dict[str, Any]] = None
        self.voice_message: Dict[str, Any] = {
            "is_recording": False,
            "duration": 0.0,
            "preview_ready": False,
            "audio_path": None,
        }
        self.call_state: str = "IDLE"
        self.call_recipient: Optional[Dict[str, Any]] = None
        self.call_started_at: Optional[float] = None
        self.pending_question: str = ""
        self.pending_candidates: List[Dict[str, Any]] = []
        self.pending_confirmation: Optional[Dict[str, Any]] = None
        self.last_action: str = ""
        self.last_verified_heading: str = ""
        self.previous_service: str = ""
        self.listed_recent_files: List[Dict[str, Any]] = []
        self.recent_file_location: str = ""
        self.dictation_active: bool = False

    def reset(self):
        """Reset context to default clean state."""
        self.active_platform = "web"
        self.active_contact = None
        self.verified_recipient = ""
        self.contact_type = "individual"
        self.current_draft = ""
        self.current_attachment = None
        self.voice_message = {
            "is_recording": False,
            "duration": 0.0,
            "preview_ready": False,
            "audio_path": None,
        }
        self.call_state = "IDLE"
        self.call_recipient = None
        self.call_started_at = None
        self.pending_question = ""
        self.pending_candidates.clear()
        self.pending_confirmation = None
        self.last_action = ""
        self.last_verified_heading = ""
        self.previous_service = ""
        self.listed_recent_files.clear()
        self.recent_file_location = ""
        self.dictation_active = False

    def set_active_contact(self, contact: Dict[str, Any], verified_heading: str = ""):
        """Set verified recipient contact."""
        self.active_contact = dict(contact)
        self.verified_recipient = contact.get("name", "")
        self.contact_type = contact.get("type", "individual")
        self.last_verified_heading = verified_heading or contact.get("name", "")

    def resolve_pronoun_reference(self, phrase: str) -> Optional[Dict[str, Any]]:
        """
        Resolve conversational references ('him', 'her', 'them', 'that contact', 'same person').
        Returns active contact if valid, or None if ambiguous/unavailable.
        """
        p = phrase.strip().lower()
        pronouns = {"him", "her", "them", "that contact", "same contact", "same person", "that person", "this person", "that group"}
        if p in pronouns or any(pr in p for pr in ("send him", "send her", "send them", "call him", "call her", "call them", "to him", "to her", "to them", "message him", "message her", "message them", "tell him", "tell her", "tell them")) or re.search(r"\b(?:him|her|them)\b", p):
            if self.active_contact:
                return self.active_contact
        return None

    def resolve_ordinal_candidate(self, phrase: str) -> Optional[Dict[str, Any]]:
        """
        Resolve ordinal selections ('the first one', 'the second one', 'number 2', etc.)
        against pending_candidates.
        """
        if not self.pending_candidates:
            return None

        p = phrase.strip().lower()
        if re.search(r"\b(?:fifth|5th|5)\b", p):
            idx = 4
        elif re.search(r"\b(?:fourth|4th|4)\b", p):
            idx = 3
        elif re.search(r"\b(?:third|3rd|3)\b", p):
            idx = 2
        elif re.search(r"\b(?:second|2nd|2)\b", p):
            idx = 1
        elif re.search(r"\b(?:first|1st|1|one)\b", p):
            idx = 0
        else:
            return None

        if 0 <= idx < len(self.pending_candidates):
            return self.pending_candidates[idx]
        return None

    def to_dict(self) -> Dict[str, Any]:
        """Serialize context for task preservation and state snapshots."""
        return {
            "active_platform": self.active_platform,
            "active_contact": dict(self.active_contact) if self.active_contact else None,
            "verified_recipient": self.verified_recipient,
            "contact_type": self.contact_type,
            "current_draft": self.current_draft,
            "current_attachment": dict(self.current_attachment) if self.current_attachment else None,
            "voice_message": dict(self.voice_message),
            "call_state": self.call_state,
            "call_recipient": dict(self.call_recipient) if self.call_recipient else None,
            "call_started_at": self.call_started_at,
            "pending_question": self.pending_question,
            "pending_candidates": list(self.pending_candidates),
            "pending_confirmation": dict(self.pending_confirmation) if self.pending_confirmation else None,
            "last_action": self.last_action,
            "last_verified_heading": self.last_verified_heading,
            "previous_service": self.previous_service,
        }

    @property
    def pending_attachment(self):
        return self.current_attachment

    @property
    def pending_voice_message(self):
        if self.voice_message.get("preview_ready") or self.voice_message.get("is_recording"):
            return self.voice_message
        return None

    def update_from_dict(self, data: Dict[str, Any]):
        """Restore context from serialized snapshot."""
        self.active_platform = data.get("active_platform", "web")
        self.active_contact = data.get("active_contact")
        self.verified_recipient = data.get("verified_recipient", "")
        self.contact_type = data.get("contact_type", "individual")
        self.current_draft = data.get("current_draft", "")
        self.current_attachment = data.get("current_attachment")
        self.voice_message = data.get("voice_message", {
            "is_recording": False, "duration": 0.0, "preview_ready": False, "audio_path": None
        })
        self.call_state = data.get("call_state", "IDLE")
        self.call_recipient = data.get("call_recipient")
        self.call_started_at = data.get("call_started_at")
        self.pending_question = data.get("pending_question", "")
        self.pending_candidates = list(data.get("pending_candidates", []))
        self.pending_confirmation = data.get("pending_confirmation")
        self.last_action = data.get("last_action", "")
        self.last_verified_heading = data.get("last_verified_heading", "")
        self.previous_service = data.get("previous_service", "")

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "WhatsAppContext":
        ctx = cls()
        ctx.update_from_dict(data)
        return ctx


WHATSAPP_CONTEXT = WhatsAppContext()
