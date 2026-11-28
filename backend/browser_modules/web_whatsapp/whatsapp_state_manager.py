"""
WhatsApp State & Workflow Manager.
Coordinates workflow transitions, task pausing, resumption snapshots,
and synchronization with the VA Assist Global Service Manager.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional, Tuple

from .whatsapp_config import (
    STATE_CALL_ACTIVE,
    STATE_CONTACT_SELECTION,
    STATE_IDLE,
    STATE_MESSAGE_COMPOSITION,
    STATE_MESSAGE_REVIEW,
    STATE_PLATFORM_SELECTION,
    STATE_SEND_CONFIRMATION,
    STATE_TASK_PAUSED,
    STATE_TASK_RESUMING,
    STATE_VOICE_MESSAGE_RECORDING,
    STATE_WHATSAPP_OPENING,
)
from .whatsapp_context import WHATSAPP_CONTEXT, WhatsAppContext

logger = logging.getLogger(__name__)


class WhatsAppStateManager:
    """Coordinates WhatsApp workflow state transitions and task preservation."""

    def __init__(self, context: Optional[WhatsAppContext] = None):
        self.context = context or WHATSAPP_CONTEXT
        self.state: str = STATE_IDLE
        self.previous_state: Optional[str] = None
        self.pending_question: str = ""
        self.last_state_change: float = time.time()

    def set_state(self, new_state: str, pending_question: str = ""):
        """Transition to a new workflow state."""
        self.previous_state = self.state
        self.state = new_state
        self.pending_question = pending_question
        self.context.pending_question = pending_question
        self.last_state_change = time.time()
        logger.info(f"[WhatsAppState] Transition: {self.previous_state} -> {self.state} (Question: '{pending_question}')")

    def reset(self):
        """Reset state machine to IDLE."""
        self.state = STATE_IDLE
        self.previous_state = None
        self.pending_question = ""
        self.context.reset()

    def pause_session(self) -> Dict[str, Any]:
        """
        Safely pause the WhatsApp workflow when switching to another service.
        Preserves active recipient, draft, attachment, and state snapshot.
        """
        paused_state = self.state
        self.set_state(STATE_TASK_PAUSED, pending_question="Session paused for another service.")

        snapshot = {
            "workflow_state": paused_state,
            "active_contact": dict(self.context.active_contact) if self.context.active_contact else None,
            "verified_recipient": self.context.verified_recipient,
            "current_draft": self.context.current_draft,
            "current_attachment": dict(self.context.current_attachment) if self.context.current_attachment else None,
            "call_state": self.context.call_state,
            "pending_question": self.pending_question,
            "pending_confirmation": self.context.pending_confirmation,
            "context": self.context.to_dict(),
            "timestamp": time.time(),
        }
        logger.info(f"[WhatsAppState] Paused workflow state '{paused_state}'. Recipient: {self.context.verified_recipient}")
        return snapshot

    def resume_session(self, preserved_state: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Resume a previously paused WhatsApp workflow.
        Restores recipient, unsent drafts, and prompts user for next action.
        """
        prev_state = preserved_state.get("workflow_state", STATE_MESSAGE_COMPOSITION)
        self.pending_question = preserved_state.get("pending_question", "")

        ctx_data = preserved_state.get("context", {})
        if ctx_data:
            self.context.from_dict(ctx_data)

        rec = self.context.verified_recipient
        draft = self.context.current_draft

        self.set_state(prev_state, pending_question=self.pending_question)

        if rec and draft:
            msg = f"Resumed your WhatsApp message to {rec}: '{draft}'. Would you like to review or send it?"
        elif rec:
            msg = f"Resumed WhatsApp conversation with {rec}. What would you like to do?"
        else:
            msg = "Resumed WhatsApp. Who would you like to communicate with?"

        return True, msg


WHATSAPP_STATE_MANAGER = WhatsAppStateManager()
