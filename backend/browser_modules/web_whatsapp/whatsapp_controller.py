"""
WhatsApp Controller for VA Assist.
Coordinates WhatsApp Web & Desktop automation, contacts, messaging, attachments,
voice messages, live calling, and service state synchronization.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List, Optional, Tuple

from .whatsapp_attachments import WHATSAPP_ATTACHMENTS, WhatsAppAttachments
from .whatsapp_audio_manager import WHATSAPP_AUDIO_MANAGER, WhatsAppAudioManager
from .whatsapp_browser import WHATSAPP_BROWSER, WhatsAppBrowser
from .whatsapp_calling import WHATSAPP_CALLING, WhatsAppCalling
from .whatsapp_config import PLATFORM_DESKTOP, PLATFORM_WEB, SERVICE_WHATSAPP
from .whatsapp_contacts import WHATSAPP_CONTACTS, WhatsAppContacts
from .whatsapp_context import WHATSAPP_CONTEXT, WhatsAppContext
from .whatsapp_desktop import WHATSAPP_DESKTOP, WhatsAppDesktop
from .whatsapp_dialogue_manager import WHATSAPP_DIALOGUE_MANAGER, WhatsAppDialogueManager
from .whatsapp_messaging import WHATSAPP_MESSAGING, WhatsAppMessaging
from .whatsapp_response_manager import WHATSAPP_RESPONSE_MANAGER, WhatsAppResponseManager
from .whatsapp_state_manager import WHATSAPP_STATE_MANAGER, WhatsAppStateManager
from .whatsapp_voice_message import WHATSAPP_VOICE_MESSAGE, WhatsAppVoiceMessage

logger = logging.getLogger(__name__)


class WhatsAppController:
    """Central coordinator for the WhatsApp Communication and Calling Service."""

    def __init__(
        self,
        browser: Optional[WhatsAppBrowser] = None,
        desktop: Optional[WhatsAppDesktop] = None,
        contacts: Optional[WhatsAppContacts] = None,
        messaging: Optional[WhatsAppMessaging] = None,
        attachments: Optional[WhatsAppAttachments] = None,
        voice_msg: Optional[WhatsAppVoiceMessage] = None,
        calling: Optional[WhatsAppCalling] = None,
        context: Optional[WhatsAppContext] = None,
        state_mgr: Optional[WhatsAppStateManager] = None,
        dialogue: Optional[WhatsAppDialogueManager] = None,
        response_mgr: Optional[WhatsAppResponseManager] = None,
    ):
        self.browser = browser or WHATSAPP_BROWSER
        self.desktop = desktop or WHATSAPP_DESKTOP
        self.contacts = contacts or WHATSAPP_CONTACTS
        self.messaging = messaging or WHATSAPP_MESSAGING
        self.attachments = attachments or WHATSAPP_ATTACHMENTS
        self.voice_msg = voice_msg or WHATSAPP_VOICE_MESSAGE
        self.calling = calling or WHATSAPP_CALLING
        self.context = context or WHATSAPP_CONTEXT
        self.state_mgr = state_mgr or WHATSAPP_STATE_MANAGER
        self.dialogue = dialogue or WHATSAPP_DIALOGUE_MANAGER
        self.response_mgr = response_mgr or WHATSAPP_RESPONSE_MANAGER

    def open_whatsapp(self, platform: str = PLATFORM_WEB) -> Tuple[bool, str]:
        """Open WhatsApp Web or Desktop."""
        if platform == PLATFORM_DESKTOP:
            return self.desktop.open_desktop()
        return self.browser.open_whatsapp_web()

    def search_and_open_contact(self, name: str) -> Tuple[bool, str]:
        """Find contact or group and open conversation."""
        status, candidates, msg = self.contacts.search_and_resolve(name)
        if status == "EXACT_MATCH":
            return self.contacts.open_verified_chat(candidates[0])
        return False, msg

    def send_message(self, text: str, confirmed: bool = False) -> Tuple[bool, str]:
        """Set draft and send message."""
        self.messaging.set_draft(text)
        return self.messaging.send_message(confirmed=confirmed)

    def send_attachment(self, file_path: str, confirmed: bool = False) -> Tuple[bool, str]:
        """Stage and send attachment."""
        ok, msg = self.attachments.stage_attachment(file_path)
        if not ok:
            return False, msg
        return self.attachments.send_attachment(confirmed=confirmed)

    def start_voice_call(self, contact_name: Optional[str] = None, confirmed: bool = False) -> Tuple[bool, str]:
        """Initiate voice call with contact."""
        target = None
        if contact_name:
            status, candidates, _ = self.contacts.search_and_resolve(contact_name)
            if status == "EXACT_MATCH":
                target = candidates[0]
        return self.calling.initiate_voice_call(contact=target, confirmed=confirmed)

    def end_call(self) -> Tuple[bool, str]:
        """End active or ringing voice call."""
        return self.calling.end_call()

    def pause_session(self) -> Dict[str, Any]:
        """Preserve workflow state snapshot."""
        return self.state_mgr.pause_session()

    def resume_session(self, preserved_state: Dict[str, Any]) -> Tuple[bool, str]:
        """Restore preserved workflow snapshot."""
        return self.state_mgr.resume_session(preserved_state)


WHATSAPP_CONTROLLER = WhatsAppController()
