"""
WhatsApp Audio & Microphone Resource Lifecycle Manager.
Coordinates microphone acquisition, TTS suspension, and safe audio restoration
during WhatsApp voice-message recording and live voice calls.
"""

from __future__ import annotations

import logging
import time
from typing import Optional, Tuple

from .whatsapp_config import (
    AUDIO_CALL_ACTIVE,
    AUDIO_CALL_ENDING,
    AUDIO_CALL_PREPARATION,
    AUDIO_COMMAND_CAPTURE,
    AUDIO_NORMAL_LISTENING,
    AUDIO_RECORDING_PREPARATION,
    AUDIO_RECOVERY,
    AUDIO_VOICE_RECORDING,
)

logger = logging.getLogger(__name__)


class WhatsAppAudioManager:
    """Manages audio states, microphone isolation, and TTS suppression."""

    def __init__(self):
        self.state: str = AUDIO_NORMAL_LISTENING
        self.is_tts_suppressed: bool = False
        self.recording_started_at: Optional[float] = None
        self.call_started_at: Optional[float] = None

    def _pause_voice_service(self):
        """Safely pause VA Assist global listening loop if available."""
        try:
            from backend import voice_service
            if hasattr(voice_service, "VOICE_SERVICE"):
                voice_service.VOICE_SERVICE.pause()
        except Exception as e:
            logger.debug(f"[WhatsAppAudio] Notice pausing VoiceService: {e}")

    def _resume_voice_service(self):
        """Safely resume VA Assist global listening loop if available."""
        try:
            from backend import voice_service
            if hasattr(voice_service, "VOICE_SERVICE"):
                voice_service.VOICE_SERVICE.resume()
        except Exception as e:
            logger.debug(f"[WhatsAppAudio] Notice resuming VoiceService: {e}")

    def acquire_for_voice_recording(self) -> Tuple[bool, str]:
        """
        Acquire microphone for real WhatsApp voice-message recording.
        Suspends VA Assist TTS and background speech recognition.
        """
        self.state = AUDIO_VOICE_RECORDING
        self.is_tts_suppressed = True
        self.recording_started_at = time.time()
        self._pause_voice_service()
        logger.info("[WhatsAppAudio] Acquired microphone for voice message recording. TTS suppressed.")
        return True, "Microphone acquired for voice recording."

    def release_after_voice_recording(self) -> Tuple[bool, str]:
        """Release microphone after recording finishes and restore normal listening."""
        self.state = AUDIO_NORMAL_LISTENING
        self.is_tts_suppressed = False
        self.recording_started_at = None
        self._resume_voice_service()
        logger.info("[WhatsAppAudio] Released microphone after voice recording. Normal listening restored.")
        return True, "Normal audio listening restored."

    def enter_live_call_audio(self) -> Tuple[bool, str]:
        """
        Enter call-aware audio state for an active WhatsApp voice call.
        Ensures VA Assist does not inject TTS or transcribe the other participant's speech.
        """
        self.state = AUDIO_CALL_ACTIVE
        self.is_tts_suppressed = True
        self.call_started_at = time.time()
        self._pause_voice_service()
        logger.info("[WhatsAppAudio] Entered live call audio mode. Normal TTS and command transcription suspended.")
        return True, "Live call audio mode active."

    def exit_live_call_audio(self) -> Tuple[bool, str]:
        """Exit live call mode and restore normal VA Assist listening and TTS."""
        self.state = AUDIO_NORMAL_LISTENING
        self.is_tts_suppressed = False
        self.call_started_at = None
        self._resume_voice_service()
        logger.info("[WhatsAppAudio] Exited live call mode. Normal audio state restored.")
        return True, "Normal audio state restored after call."

    def emergency_audio_recovery(self):
        """Failsafe cleanup to ensure VA Assist is never left in a muted/suppressed state."""
        self.state = AUDIO_NORMAL_LISTENING
        self.is_tts_suppressed = False
        self.recording_started_at = None
        self.call_started_at = None
        self._resume_voice_service()
        logger.info("[WhatsAppAudio] Emergency audio recovery executed.")


WHATSAPP_AUDIO_MANAGER = WhatsAppAudioManager()
