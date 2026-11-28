"""
WhatsApp Response & Frontend Card Dispatch Manager.
Formats voice responses and dispatches real-time UI cards to the React frontend.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, Optional

logger = logging.getLogger(__name__)


class WhatsAppResponseManager:
    """Formats voice responses and emits real-time event cards."""

    def emit_card(self, card_type: str, data: Dict[str, Any], broadcast_fn: Optional[Callable] = None):
        """Send a real-time event card to the frontend."""
        if not broadcast_fn:
            return
        payload = {
            "type": "whatsapp_ui_card",
            "card_type": card_type,
            "data": data,
        }
        try:
            try:
                broadcast_fn("whatsapp_ui_card", payload)
            except TypeError:
                broadcast_fn(payload)
        except Exception as e:
            logger.warning(f"Could not broadcast WhatsApp UI card: {e}")

    def format_contact_card(self, contact: Dict[str, Any], broadcast_fn: Optional[Callable] = None):
        self.emit_card("contact_card", {
            "name": contact.get("name"),
            "phone": contact.get("phone"),
            "type": contact.get("type", "individual"),
            "verified": True,
        }, broadcast_fn)

    def format_message_preview(self, recipient: str, draft: str, broadcast_fn: Optional[Callable] = None):
        self.emit_card("message_preview", {
            "recipient": recipient,
            "draft": draft,
            "status": "awaiting_confirmation",
        }, broadcast_fn)

    def format_call_status(self, recipient: str, call_state: str, duration: float = 0.0, broadcast_fn: Optional[Callable] = None):
        self.emit_card("call_status", {
            "recipient": recipient,
            "state": call_state,
            "duration": round(duration, 1),
        }, broadcast_fn)


WHATSAPP_RESPONSE_MANAGER = WhatsAppResponseManager()
