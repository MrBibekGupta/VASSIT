"""
VA Assist — Unified Real-Time Terminal Logger.

Displays all voice interactions, speech recognition, intent classifications,
routing decisions, execution steps, TTS outputs, and backend activities
directly in the VS Code integrated terminal in real-time.
"""

import sys
import threading
import re
from datetime import datetime
from typing import Optional, Any


class TerminalLogger:
    """Thread-safe, non-blocking real-time terminal logger with formatted badges."""

    def __init__(self):
        self._lock = threading.Lock()
        self._activity_in_progress = False

    @staticmethod
    def _sanitize(text: Any) -> str:
        """Sanitize passwords, API keys, and sensitive tokens from log messages."""
        s = str(text or "")
        # Mask API keys and bearer tokens
        s = re.sub(r"(?:Bearer\s+)[A-Za-z0-9_\-\.]{15,}", "Bearer [REDACTED_TOKEN]", s)
        s = re.sub(r"(?:key[-_]?)[A-Za-z0-9_\-]{20,}", "key-[REDACTED]", s, flags=re.I)
        s = re.sub(r"(password|secret|apikey|api_key)\s*[:=]\s*['\"]?[^'\",\s]+['\"]?", r"\1: [REDACTED]", s, flags=re.I)
        return s

    def _emit(self, tag: str, message: str, color_code: str = ""):
        clean_msg = self._sanitize(message).strip()
        timestamp = datetime.now().strftime("%H:%M:%S")
        reset = "\033[0m"
        dim = "\033[2m"

        formatted = f"{dim}[{timestamp}]{reset} {color_code}[{tag}]{reset} {clean_msg}"
        with self._lock:
            print(formatted, flush=True)

    def activity_start(self, title: str = "VA ASSIST ACTIVITY"):
        with self._lock:
            self._activity_in_progress = True
            print(f"\n\033[1;36m{'=' * 10} {title} {'=' * 10}\033[0m\n", flush=True)

    def activity_end(self):
        with self._lock:
            self._activity_in_progress = False
            print(f"\n\033[1;36m{'=' * 40}\033[0m\n", flush=True)

    def voice(self, message: str):
        """Voice listening lifecycle updates."""
        self._emit("VOICE", message, "\033[1;36m")

    def voice_input(self, user_said: str):
        """Recognized user speech utterance."""
        self._emit("VOICE INPUT", f"User said: {user_said}", "\033[1;32m")

    def va_assist(self, response: str):
        """Assistant response text / voice output."""
        self._emit("VA ASSIST", response, "\033[1;37m")

    def intent(self, intent_name: str, confidence: Optional[float] = None):
        """Detected user intent."""
        conf_str = f" (confidence: {confidence:.2f})" if confidence is not None else ""
        self._emit("INTENT", f"Detected: {intent_name.upper()}{conf_str}", "\033[1;33m")

    def router(self, module_name: str, action: str = ""):
        """Service manager / router module selection."""
        act_str = f" -> {action}" if action else ""
        self._emit("ROUTER", f"Selected module: {module_name}{act_str}", "\033[1;35m")

    def dispatch(self, message: str):
        """Command dispatching step."""
        self._emit("DISPATCH", message, "\033[34m")

    def search(self, message: str):
        """Web search engine operations."""
        self._emit("SEARCH", message, "\033[34m")

    def search_error(self, message: str):
        """Web search error reporting."""
        self._emit("SEARCH ERROR", message, "\033[1;31m")

    def browser(self, message: str):
        """Browser automation actions."""
        self._emit("BROWSER", message, "\033[34m")

    def extension(self, message: str):
        """Chrome extension bridge communications."""
        self._emit("EXTENSION", message, "\033[36m")

    def whatsapp(self, message: str):
        """WhatsApp workflow actions."""
        self._emit("WHATSAPP", message, "\033[32m")

    def social(self, platform: str, message: str):
        """Social media automation (YouTube, TikTok, Facebook, etc.)."""
        self._emit(platform.upper(), message, "\033[35m")

    def ai(self, provider: str, message: str):
        """Conversational AI provider selections and queries."""
        self._emit("AI", f"[{provider}] {message}", "\033[33m")

    def mongodb(self, message: str):
        """MongoDB database operations."""
        self._emit("MONGODB", message, "\033[32m")

    def tts(self, message: str):
        """Text-to-speech generation and audio playback."""
        self._emit("TTS", message, "\033[36m")

    def status(self, message: str, success: bool = True):
        """Task execution status."""
        color = "\033[1;32m" if success else "\033[1;31m"
        self._emit("STATUS", message, color)

    def error(self, message: str):
        """Error diagnostic output."""
        self._emit("ERROR", message, "\033[1;31m")


# Global singleton instance
TERMINAL_LOGGER = TerminalLogger()
