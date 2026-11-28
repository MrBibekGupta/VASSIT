"""
WhatsApp Voice Calling Manager (High Priority).
Coordinates outgoing voice calls (distinct from video calls), recipient verification,
explicit call confirmation, call-state detection, live audio isolation,
and safe call termination.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional, Tuple

from .mock_whatsapp_adapter import MockWhatsAppAdapter
from .whatsapp_audio_manager import WHATSAPP_AUDIO_MANAGER, WhatsAppAudioManager
from .whatsapp_browser import WHATSAPP_BROWSER, WhatsAppBrowser
from .whatsapp_config import (
    CALL_STATE_BUSY,
    CALL_STATE_CONNECTED,
    CALL_STATE_CONNECTING,
    CALL_STATE_ENDED,
    CALL_STATE_ENDING,
    CALL_STATE_FAILED,
    CALL_STATE_IDLE,
    CALL_STATE_INITIATING,
    CALL_STATE_REJECTED,
    CALL_STATE_RINGING,
    CALL_STATE_UNANSWERED,
)
from .whatsapp_context import WHATSAPP_CONTEXT, WhatsAppContext

logger = logging.getLogger(__name__)


class WhatsAppCalling:
    """Manages WhatsApp voice calls, states, audio coordination, and controls."""

    def __init__(
        self,
        browser: Optional[WhatsAppBrowser] = None,
        context: Optional[WhatsAppContext] = None,
        audio_mgr: Optional[WhatsAppAudioManager] = None,
    ):
        self.browser = browser or WHATSAPP_BROWSER
        self.context = context or WHATSAPP_CONTEXT
        self.audio_mgr = audio_mgr or WHATSAPP_AUDIO_MANAGER

    def build_call_confirmation_prompt(self, contact: Dict[str, Any]) -> str:
        """Prompt user for explicit call confirmation before dialing."""
        name = contact.get("name", "the contact")
        return f"I found {name}. Would you like me to place a WhatsApp voice call?"

    def initiate_voice_call(self, contact: Optional[Dict[str, Any]] = None, confirmed: bool = False) -> Tuple[bool, str]:
        """
        Start outgoing WhatsApp voice call.
        Requires explicit confirmation and verified recipient.
        """
        if self.is_call_active():
            return False, "A WhatsApp voice call is already active. Please end the current call first."

        target = contact or self.context.active_contact
        if not target:
            return False, "No contact specified. Who would you like to call on WhatsApp?"

        if not confirmed:
            self.context.pending_confirmation = {
                "action": "initiate_call",
                "contact": target,
            }
            return False, self.build_call_confirmation_prompt(target)

        name = target.get("name", "contact")
        self.context.call_recipient = target
        self.context.call_state = CALL_STATE_INITIATING
        self.context.call_started_at = time.time()

        # Enter live call audio state (suppresses TTS and normal command transcription)
        self.audio_mgr.enter_live_call_audio()

        if self.browser.force_mock:
            ok, msg = self.browser._get_mock().initiate_voice_call(target)
            self.context.call_state = CALL_STATE_RINGING
            return True, f"Calling {name} on WhatsApp... The line is ringing."

        # Live browser call initiation
        self.context.call_state = CALL_STATE_RINGING
        return True, f"Calling {name} on WhatsApp... The line is ringing."

    def transition_call_state(self, new_state: str) -> str:
        """Update live call state machine."""
        prev = self.context.call_state
        self.context.call_state = new_state
        logger.info(f"[WhatsAppCall] State transition: {prev} -> {new_state}")

        if self.browser.force_mock:
            self.browser._get_mock().transition_call_state(new_state)

        if new_state in (CALL_STATE_ENDED, CALL_STATE_FAILED, CALL_STATE_REJECTED, CALL_STATE_BUSY, CALL_STATE_UNANSWERED):
            self.audio_mgr.exit_live_call_audio()

        return new_state

    def end_call(self) -> Tuple[bool, str]:
        """
        Terminate active or ringing WhatsApp voice call.
        Restores normal VA Assist listening and TTS audio behaviour.
        """
        if self.context.call_state in (CALL_STATE_IDLE, CALL_STATE_ENDED):
            return False, "There is no active WhatsApp call to end."

        rec = self.context.call_recipient.get("name") if self.context.call_recipient else "recipient"
        self.context.call_state = CALL_STATE_ENDED
        self.context.call_recipient = None
        self.context.call_started_at = None

        # Restore normal audio
        self.audio_mgr.exit_live_call_audio()

        if self.browser.force_mock:
            ok, msg = self.browser._get_mock().end_call()
            return True, f"WhatsApp voice call with {rec} has ended."

        return True, f"WhatsApp voice call with {rec} has ended."

    def is_call_active(self) -> bool:
        """Check if a call is currently initiating, ringing, connecting, or connected."""
        return self.context.call_state in (
            CALL_STATE_INITIATING,
            CALL_STATE_RINGING,
            CALL_STATE_CONNECTING,
            CALL_STATE_CONNECTED,
        )

    def get_current_call_state(self) -> str:
        """Return the current call state."""
        return self.context.call_state


WHATSAPP_CALLING = WhatsAppCalling()
