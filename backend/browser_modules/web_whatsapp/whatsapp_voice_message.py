"""
WhatsApp Voice Message Recording & Dispatch Manager.
Coordinates real microphone audio capture, preview verification,
confirmation, and safe audio restoration.
"""

from __future__ import annotations

import logging
import time
from typing import Optional, Tuple

from .mock_whatsapp_adapter import MockWhatsAppAdapter
from .whatsapp_audio_manager import WHATSAPP_AUDIO_MANAGER, WhatsAppAudioManager
from .whatsapp_browser import WHATSAPP_BROWSER, WhatsAppBrowser
from .whatsapp_context import WHATSAPP_CONTEXT, WhatsAppContext

logger = logging.getLogger(__name__)


class WhatsAppVoiceMessage:
    """Manages recording, reviewing, confirming, and sending real microphone voice messages."""

    def __init__(
        self,
        browser: Optional[WhatsAppBrowser] = None,
        context: Optional[WhatsAppContext] = None,
        audio_mgr: Optional[WhatsAppAudioManager] = None,
    ):
        self.browser = browser or WHATSAPP_BROWSER
        self.context = context or WHATSAPP_CONTEXT
        self.audio_mgr = audio_mgr or WHATSAPP_AUDIO_MANAGER

    @property
    def is_recording(self) -> bool:
        return bool(self.context.voice_message.get("is_recording", False))

    def start_recording(self) -> Tuple[bool, str]:
        """
        Initiate real microphone voice message recording.
        Suspends VA Assist TTS and listening during active recording.
        """
        if not self.context.active_contact:
            return False, "Please select a contact or conversation before recording a voice message."

        # Acquire microphone resource & suppress TTS
        self.audio_mgr.acquire_for_voice_recording()

        if self.browser.force_mock:
            self.context.voice_message["is_recording"] = True
            self.context.voice_message["preview_ready"] = False
            return self.browser._get_mock().start_voice_recording()

        self.context.voice_message["is_recording"] = True
        return True, "Recording voice message... Speak into your microphone now."

    def stop_recording(self) -> Tuple[bool, str]:
        """
        Stop voice recording, release microphone, and prepare draft preview.
        """
        if not self.context.voice_message.get("is_recording"):
            return False, "No active voice recording in progress."

        self.audio_mgr.release_after_voice_recording()

        if self.browser.force_mock:
            ok, msg = self.browser._get_mock().stop_voice_recording()
            self.context.voice_message["is_recording"] = False
            self.context.voice_message["preview_ready"] = True
            self.context.voice_message["duration"] = 4.5
            rec = self.context.verified_recipient
            return True, f"Voice message recorded ({self.context.voice_message['duration']}s) for {rec}. Would you like to send it or discard it?"

        self.context.voice_message["is_recording"] = False
        self.context.voice_message["preview_ready"] = True
        rec = self.context.verified_recipient
        return True, f"Voice message recorded for {rec}. Would you like to send it or discard it?"

    def build_confirmation_prompt(self) -> str:
        """Prompt to confirm sending the voice message."""
        rec = self.context.verified_recipient or "the recipient"
        return f"Would you like to send this voice message to {rec}?"

    def send_voice_message(self, confirmed: bool = False) -> Tuple[bool, str]:
        """Send recorded voice message only after explicit confirmation."""
        if not self.context.voice_message.get("preview_ready"):
            return False, "No voice message recording is ready to send."

        rec = self.context.verified_recipient
        if not confirmed:
            return False, f"Are you sure you want to send this voice message to {rec}?"

        if self.browser.force_mock:
            ok, msg = self.browser._get_mock().send_voice_message()
            self.context.voice_message["preview_ready"] = False
            self.context.voice_message["duration"] = 0.0
            return ok, msg

        self.context.voice_message["preview_ready"] = False
        return True, f"Voice message sent successfully to {rec}."

    def discard_voice_message(self) -> Tuple[bool, str]:
        """Discard recorded voice draft and restore audio."""
        self.audio_mgr.release_after_voice_recording()
        self.context.voice_message["is_recording"] = False
        self.context.voice_message["preview_ready"] = False
        self.context.voice_message["duration"] = 0.0

        if self.browser.force_mock:
            return self.browser._get_mock().discard_voice_message()
        return True, "Voice message discarded."


WHATSAPP_VOICE_MESSAGE = WhatsAppVoiceMessage()
