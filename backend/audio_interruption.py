"""
Audio Interruption & Stop-Reading Management for VA Assist.

Provides immediate, thread-safe voice interruption across:
- Active speech playback (TTS)
- Thinking announcements
- Long page/document reading
- Multi-sentence answers

Recognizes at least 25 canonical interruption phrases and their Nepali equivalents.
Halts audio immediately without terminating the assistant, without stopping wake-word
detection, and without disabling the microphone.
"""

from __future__ import annotations

import logging
import re
import threading
from typing import Any, Callable, Dict, List, Optional, Set

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# 25 Canonical Interruption Commands + Natural Variations + Nepali Equivalents
# ---------------------------------------------------------------------------

CANONICAL_25_INTERRUPTION_COMMANDS: List[str] = [
    "stop reading",
    "stop speaking",
    "stop talking",
    "be quiet",
    "silence",
    "quiet please",
    "stop now",
    "that's enough",
    "enough",
    "cancel reading",
    "cancel speech",
    "stop the answer",
    "stop your response",
    "don't read anymore",
    "don't speak anymore",
    "i don't want to hear this",
    "that's all",
    "pause speaking",
    "pause reading",
    "stop voice",
    "shut up",
    "no more talking",
    "stop explaining",
    "end reading",
    "cancel the current narration",
]

CANONICAL_STOP_COMMANDS = CANONICAL_25_INTERRUPTION_COMMANDS

NEPALI_STOP_PHRASES: List[str] = [
    "पढ्न रोक",
    "पढ्न बन्द गर",
    "आवाज बन्द गर",
    "चुप लाग",
    "चुप बस",
    "बन्द गर",
    "रोक",
    "पुग्यो",
    "अब नपढ",
    "अब नबोल",
]

ALL_INTERRUPTION_PHRASES: Set[str] = {
    # 25 Canonical Commands
    "stop reading",
    "stop speaking",
    "stop talking",
    "be quiet",
    "silence",
    "quiet please",
    "quiet, please",
    "stop now",
    "that's enough",
    "thats enough",
    "enough",
    "cancel reading",
    "cancel speech",
    "stop the answer",
    "stop your response",
    "don't read anymore",
    "dont read anymore",
    "don't speak anymore",
    "dont speak anymore",
    "i don't want to hear this",
    "i dont want to hear this",
    "that's all",
    "thats all",
    "pause speaking",
    "pause reading",
    "stop voice",
    "shut up",
    "no more talking",
    "stop explaining",
    "end reading",
    "cancel the current narration",
    "cancel narration",
    # Single-word and common short variants
    "stop",
    "quiet",
    "hush",
    "halt",
    "please stop",
    "stop please",
    "stop it",
    "stop answer",
    "stop talking now",
    "stop reading now",
    "stop the speech",
    "stop speech",
    # Nepali Interruption Phrases
    "पढ्न रोक",
    "पढ्न बन्द गर",
    "आवाज बन्द गर",
    "चुप लाग",
    "चुप बस",
    "शान्त बस",
    "बन्द गर",
    "रोक",
    "पुग्यो",
    "अब नपढ",
    "अब नबोल",
}


def normalize_interruption_phrase(text: str) -> str:
    """Normalize input text for interruption matching."""
    t = str(text or "").strip().lower()
    # Strip apostrophes without inserting space (e.g. that's -> thats, don't -> dont)
    t = re.sub(r"['’`]", "", t)
    t = re.sub(r"[^\w\s\u0900-\u097F]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


# Add normalized versions of all canonical phrases to ensure instant O(1) set lookup
for _phrase in list(ALL_INTERRUPTION_PHRASES) + CANONICAL_STOP_COMMANDS:
    _norm = normalize_interruption_phrase(_phrase)
    if _norm:
        ALL_INTERRUPTION_PHRASES.add(_norm)


def is_interruption_command(text: str) -> bool:
    """
    Check if the user input matches any of the 25 interruption commands
    or their variants.
    """
    norm = normalize_interruption_phrase(text)
    if not norm:
        return False

    if norm in ALL_INTERRUPTION_PHRASES:
        return True

    # Check prefix or exact boundary matches
    interruption_regexes = [
        r"^(?:please\s+)?(?:stop\s+(?:reading|speaking|talking|speech|explaining|the\s+answer|your\s+response|voice|now))(?:.*)?$",
        r"^(?:be\s+quiet|silence|quiet(?:\s+please)?|shut\s+up|that\'?s\s+enough|enough|that\'?s\s+all)(?:.*)?$",
        r"^(?:cancel\s+(?:reading|speech|the\s+current\s+narration|narration))(?:.*)?$",
        r"^(?:don\'?t\s+(?:read|speak)\s+anymore|no\s+more\s+talking|i\s+don\'?t\s+want\s+to\s+hear\s+this)(?:.*)?$",
        r"^(?:pause\s+(?:speaking|reading)|end\s+reading)(?:.*)?$",
    ]

    for pattern in interruption_regexes:
        if re.match(pattern, norm):
            return True

    return False


class InterruptionManager:
    """
    Thread-safe interruption coordinator for VA Assist.
    Monitors speech states, thinking announcements, and active sound playback.
    """

    def __init__(self):
        self._stop_event = threading.Event()
        self._is_speaking = False
        self._lock = threading.Lock()
        self._active_engine = None
        self._on_interrupt_callbacks: List[Callable[[], None]] = []

    @property
    def stop_event(self) -> threading.Event:
        return self._stop_event

    def register_callback(self, cb: Callable[[], None]):
        """Register a callback to be notified when speech is interrupted."""
        with self._lock:
            if cb not in self._on_interrupt_callbacks:
                self._on_interrupt_callbacks.append(cb)

    def set_speaking(self, speaking: bool):
        """Set whether TTS or reading audio is currently active."""
        with self._lock:
            self._is_speaking = speaking
            if speaking:
                self._stop_event.clear()

    @property
    def is_speaking(self) -> bool:
        with self._lock:
            return self._is_speaking

    def is_interrupted(self) -> bool:
        """Check if interruption stop_event has been signaled."""
        return self._stop_event.is_set()

    def interrupt(self, reason: str = "voice_command") -> bool:
        """
        Immediately interrupt any active speech, reading, or thinking announcement.
        Returns True if an interruption was performed.
        """
        logger.info(f"[InterruptionManager] Interrupt triggered. Reason: {reason}")

        # 1. Signal stop event
        self._stop_event.set()

        # 2. Stop thinking announcements immediately
        try:
            from .conversational_ai.thinking_announcer import THINKING_ANNOUNCER
            THINKING_ANNOUNCER.stop()
        except Exception:
            pass

        # 3. Stop audio hardware playback via Windows MCI / winsound
        try:
            from .voice_assistant_test import stop_windows_audio, STOP_READING
            STOP_READING.set()
            stop_windows_audio()
        except Exception:
            pass

        try:
            import winsound
            winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception:
            pass

        # 4. Stop pyttsx3 SAPI engine if active
        try:
            from .voice_assistant_test import _SYSTEM_TTS_ENGINE, _SYSTEM_TTS_LOCK
            with _SYSTEM_TTS_LOCK:
                if _SYSTEM_TTS_ENGINE is not None:
                    _SYSTEM_TTS_ENGINE.stop()
        except Exception:
            pass

        # 5. Fire any registered interruption callbacks
        with self._lock:
            self._is_speaking = False
            callbacks = list(self._on_interrupt_callbacks)

        for cb in callbacks:
            try:
                cb()
            except Exception as e:
                logger.debug(f"Interruption callback error: {e}")

        return True

    def reset(self):
        """Reset interruption state for the next command."""
        with self._lock:
            self._stop_event.clear()
            self._is_speaking = False


# Global singleton interruption manager
INTERRUPTION_MANAGER = InterruptionManager()
