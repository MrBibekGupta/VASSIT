"""
Natural Thinking Announcement System for VA Assist.

Monitors long-running operations and speaks natural interim updates when processing
exceeds a configurable delay (default: 2.0 - 2.5 seconds).
Ensures non-blocking background execution, context-appropriate phrasing, non-repetition,
and immediate cancellation when the answer is ready or interrupted.
"""

from __future__ import annotations

import logging
import random
import threading
import time
from typing import Callable, Dict, List, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# 20+ Canonical Thinking Announcements categorized by operational context
# ---------------------------------------------------------------------------

THINKING_ANNOUNCEMENTS_THINKING = [
    "Hold on, I'm finding the best answer.",
    "Let me think about this for a moment.",
    "I'm working on your answer.",
    "One moment, I'm processing your request.",
    "I'm still working on that.",
    "Give me a little moment to get this right.",
    "Almost there, I'm preparing your answer.",
    "I'm taking a closer look at this.",
    "Just a moment, I'm putting everything together.",
    "I'm checking the details before answering.",
]

THINKING_ANNOUNCEMENTS_SEARCH = [
    "Just a moment, I'm searching for you.",
    "Give me a second, I'm checking that.",
    "Just a second, I'm gathering the information.",
    "Hold on, I'm looking into it.",
    "Let me find the most accurate information.",
    "I'm checking a few things for you.",
    "I'm searching for a reliable answer.",
    "Let me check the available information.",
    "Bear with me, I'm finding the right information.",
    "I'm still searching for the best result.",
]

THINKING_ANNOUNCEMENTS_READING = [
    "Hold on, I'm preparing the webpage summary.",
    "Just a moment, I'm extracting the article text.",
    "Give me a second, I'm processing the page headlines.",
    "Bear with me, I'm organizing the contents to read.",
]

ALL_20_ANNOUNCEMENTS = [
    "Hold on, I'm finding the best answer.",
    "Just a moment, I'm searching for you.",
    "Give me a second, I'm checking that.",
    "Let me think about this for a moment.",
    "I'm working on your answer.",
    "Just a second, I'm gathering the information.",
    "Hold on, I'm looking into it.",
    "Let me find the most accurate information.",
    "I'm checking a few things for you.",
    "One moment, I'm processing your request.",
    "I'm still working on that.",
    "Give me a little moment to get this right.",
    "I'm searching for a reliable answer.",
    "Let me check the available information.",
    "Almost there, I'm preparing your answer.",
    "I'm taking a closer look at this.",
    "Just a moment, I'm putting everything together.",
    "I'm checking the details before answering.",
    "Bear with me, I'm finding the right information.",
    "I'm still searching for the best result.",
]

CANONICAL_THINKING_ANNOUNCEMENTS = ALL_20_ANNOUNCEMENTS


class ThinkingAnnouncer:
    """
    Manages timed, context-appropriate thinking announcements for asynchronous
    and long-running operations.
    """

    def __init__(
        self,
        default_delay: float = 2.0,
        interval: float = 5.0,
        speak_fn: Optional[Callable[[str], bool]] = None,
        broadcast_fn: Optional[Callable[[str, Dict], None]] = None,
        initial_delay: Optional[float] = None,
        tts_speak_fn: Optional[Callable[[str], bool]] = None,
    ):
        self.default_delay = initial_delay if initial_delay is not None else default_delay
        self.interval = interval
        self.speak_fn = tts_speak_fn if tts_speak_fn is not None else speak_fn
        self.broadcast_fn = broadcast_fn

        self._active = False
        self._cancel_event = threading.Event()
        self._timer_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._last_spoken_phrase: Optional[str] = None
        self._history: List[str] = []

    def set_speak_fn(self, fn: Callable[[str], bool]):
        """Register the spoken output function."""
        self.speak_fn = fn

    def set_broadcast_fn(self, fn: Callable[[str, Dict], None]):
        """Register frontend status update callback."""
        self.broadcast_fn = fn

    def start(
        self,
        context_type: str = "thinking",
        delay_seconds: Optional[float] = None,
        custom_query: str = "",
    ):
        """
        Start the background timer for a thinking announcement.
        context_type can be: 'thinking', 'search', 'reading', or 'general'.
        If the caller finishes before delay_seconds, stop() cancels it with zero speech.
        """
        with self._lock:
            # Stop any existing timer
            self._cancel_event.set()
            self._active = True
            self._cancel_event = threading.Event()

            delay = delay_seconds if delay_seconds is not None else self.default_delay

            self._timer_thread = threading.Thread(
                target=self._run_announcements,
                args=(context_type, delay, self._cancel_event, custom_query),
                name="ThinkingAnnouncer-Thread",
                daemon=True,
            )
            self._timer_thread.start()

    def stop(self):
        """
        Immediately stop all pending and future thinking announcements.
        Guarantees that no delayed announcement will be spoken after the answer is ready.
        """
        with self._lock:
            self._active = False
            self._cancel_event.set()

    def is_active(self) -> bool:
        return self._active and not self._cancel_event.is_set()

    def _select_phrase(self, context_type: str, is_first: bool = True) -> str:
        """Select a natural announcement phrase, avoiding consecutive repetitions."""
        if context_type == "search":
            pool = THINKING_ANNOUNCEMENTS_SEARCH
        elif context_type == "reading":
            pool = THINKING_ANNOUNCEMENTS_READING
        else:
            pool = THINKING_ANNOUNCEMENTS_THINKING

        candidates = [p for p in pool if p != self._last_spoken_phrase]
        if not candidates:
            candidates = pool

        chosen = random.choice(candidates)
        self._last_spoken_phrase = chosen
        self._history.append(chosen)
        return chosen

    def _run_announcements(
        self,
        context_type: str,
        initial_delay: float,
        cancel_evt: threading.Event,
        custom_query: str,
    ):
        """Timer loop running in background daemon thread."""
        # Step 1: Wait for initial delay (e.g. 2.0s)
        if cancel_evt.wait(timeout=initial_delay):
            # Operation finished within threshold: do nothing!
            return

        if cancel_evt.is_set():
            return

        # Step 2: Speak first announcement
        phrase = self._select_phrase(context_type, is_first=True)
        self._speak_phrase(phrase, custom_query, cancel_evt)

        # Step 3: Loop for subsequent announcements if operation continues
        while not cancel_evt.is_set():
            if cancel_evt.wait(timeout=self.interval):
                break
            if cancel_evt.is_set():
                break

            subsequent_phrase = self._select_phrase(context_type, is_first=False)
            self._speak_phrase(subsequent_phrase, custom_query, cancel_evt)

    def _speak_phrase(self, phrase: str, query: str, cancel_evt: threading.Event):
        """Deliver announcement via broadcast and speaker."""
        if cancel_evt.is_set():
            return

        logger.info(f"[ThinkingAnnouncement] Speaking: '{phrase}'")

        if self.broadcast_fn:
            try:
                self.broadcast_fn("status", {
                    "status": "thinking",
                    "message": phrase,
                    "query": query,
                    "timestamp": time.time(),
                })
            except Exception as e:
                logger.debug(f"Broadcast warning: {e}")

        if self.speak_fn and not cancel_evt.is_set():
            try:
                self.speak_fn(phrase)
            except Exception as err:
                logger.warning(f"[ThinkingAnnouncement] Speak error: {err}")


# Global singleton instance
THINKING_ANNOUNCER = ThinkingAnnouncer()
