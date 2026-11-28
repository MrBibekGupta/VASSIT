
"""Voice Assistant Service.

Manages hands-free voice interaction, wake-word detection,
speech recognition, command dispatching and frontend status updates.
"""

import sys
import threading
import time
from pathlib import Path
from typing import Optional, Callable, Dict, Any

# Ensure backend package context
_current_dir = Path(__file__).resolve().parent
_project_root = _current_dir.parent

if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

if str(_current_dir) not in sys.path:
    sys.path.insert(0, str(_current_dir))

if not __package__:
    __package__ = "backend"

from . import voice_assistant_test as vat
from . import dispatcher
from .terminal_logger import TERMINAL_LOGGER


class VoiceService:
    """Background hands-free voice assistant service."""

    def __init__(self):
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._paused = False

        self._stop_event = threading.Event()

        self._broadcast_callback: Optional[
            Callable[[Dict[str, Any]], None]
        ] = None

        self._state = "starting"
        self._greeting_spoken = False

        self._lock = threading.Lock()

        self._last_command = ""
        self._last_response = ""

    def set_broadcast_callback(self, cb):
        self._broadcast_callback = cb

    def broadcast_state(
        self,
        status: str,
        message: str = "",
        extra: Optional[Dict[str, Any]] = None,
    ):
        self._state = status

        payload = {
            "type": "status",
            "status": status,
            "message": message,
            "timestamp": time.time(),
        }

        if extra:
            payload.update(extra)

        callback = self._broadcast_callback

        if callback:
            try:
                callback(payload)
            except Exception as error:
                print("VoiceService broadcast warning:", repr(error))

    def get_status(self):
        return {
            "success": True,
            "running": self._running,
            "paused": self._paused,
            "state": self._state,
            "greeting_spoken": self._greeting_spoken,
            "last_command": self._last_command,
            "last_response": self._last_response,
        }

    def start(self, broadcast_fn=None):
        """Start the voice worker only once."""

        with self._lock:
            if broadcast_fn:
                self._broadcast_callback = broadcast_fn

            if self._running and self._thread and self._thread.is_alive():
                print("VoiceService is already running.")
                return

            self._running = True
            self._paused = False
            self._stop_event.clear()

            self._greeting_spoken = False

            self._thread = threading.Thread(
                target=self._worker_loop,
                name="VA-Assist-Voice-Engine",
                daemon=True,
            )

            self._thread.start()

        print("VoiceService background worker launched successfully.")

    def pause(self):
        self._paused = True

        self.broadcast_state(
            "paused",
            "Voice assistant paused.",
        )

        print("VoiceService paused.")

    def resume(self):
        self._paused = False

        self.broadcast_state(
            "listening",
            "Voice assistant resumed.",
            {"mode": "conversation"},
        )

        print("VoiceService resumed.")

    def stop(self):
        with self._lock:
            self._running = False
            self._stop_event.set()

        self.broadcast_state(
            "idle",
            "Voice assistant stopped.",
        )

        print("VoiceService stopped.")

    def restart(self):
        print("Restarting VoiceService...")

        self.stop()
        time.sleep(0.6)
        self.start()

    def _should_stop(self):
        return (
            self._stop_event.is_set()
            or not self._running
            or self._paused
        )

    def _speak(self, message):
        """Speak a message and report whether TTS completed."""

        if self._should_stop():
            return False

        self.broadcast_state(
            "speaking",
            message,
        )

        try:
            completed = vat.speak(message)

            if not completed:
                print("[VoiceService] TTS did not complete:", message)

            return bool(completed)

        except Exception as error:
            print("[VoiceService] TTS error:", repr(error))
            return False

    def _worker_loop(self):
        """Main hands-free conversation loop."""

        print("VoiceService background loop initializing...")

        self.broadcast_state(
            "starting",
            "Initializing audio and wake-word model...",
        )

        try:
            # Load audio dependencies and wake-word model.
            vat._preload_wakeword_model()

            if self._should_stop():
                return

            # Connect dispatcher responses to the working TTS function.
            d = vat._load_dispatcher()
            d.set_tts_speaker(vat.speak)

            # Automatically greet the user when the service starts.
            if not self._greeting_spoken:
                time.sleep(0.5)

                if self._should_stop():
                    return

                self._speak("How can I help you?")
                self._greeting_spoken = True

            print("VoiceService ready. Starting hands-free conversation.")

        except Exception as startup_error:
            print("VoiceService startup error:", repr(startup_error))

            self.broadcast_state(
                "error",
                f"Voice engine startup error: {startup_error}",
            )

            return

        # Start in active conversation mode.
        active_conversation = True
        silence_turns = 0

        while self._running and not self._stop_event.is_set():

            if self._paused:
                time.sleep(0.3)
                continue

            try:
                # --------------------------------------------
                # ACTIVE CONVERSATION MODE
                # --------------------------------------------

                if active_conversation:
                    TERMINAL_LOGGER.voice("VA Assist is listening...")
                    TERMINAL_LOGGER.voice("Speak now...")

                    self.broadcast_state(
                        "listening",
                        "Listening for your command...",
                        {
                            "mode": "conversation",
                            "wake_word": False,
                        },
                    )

                    command = vat.listen_for_command(
                        should_stop_fn=self._should_stop,
                    )

                    if self._should_stop():
                        continue

                    # No speech detected.
                    if not command or not command.strip():
                        print("[VOICE DIAGNOSTIC] NO_SPEECH_DETECTED")

                        silence_turns += 1

                        if silence_turns >= 2:
                            TERMINAL_LOGGER.voice("Listening stopped (standby mode).")
                            print(
                                "[VoiceService] No command detected. "
                                "Switching to wake-word standby."
                            )

                            active_conversation = False
                            silence_turns = 0

                        continue

                    clean_cmd = command.strip()
                    lower_cmd = clean_cmd.lower()

                    TERMINAL_LOGGER.voice_input(clean_cmd)
                    print(f"[VOICE DIAGNOSTIC] TRANSCRIPTION_SUCCESS: {command}")
                    silence_turns = 0

                    self._last_command = clean_cmd

                    print(
                        f"[VoiceService] Command received: {clean_cmd}"
                    )

                    # ----------------------------------------
                    # SLEEP COMMANDS (Never triggered by farewell phrases)
                    # ----------------------------------------

                    if lower_cmd in {
                        "stop listening",
                        "go to sleep",
                        "sleep",
                        "sleep now",
                    }:
                        TERMINAL_LOGGER.voice("Listening stopped.")
                        TERMINAL_LOGGER.va_assist("Going to sleep. Say Hey Maya whenever you need me.")

                        self._speak(
                            "Going to sleep. Say Hey Maya whenever you need me."
                        )

                        active_conversation = False
                        continue

                    # ----------------------------------------
                    # WAKE WORD DURING ACTIVE CONVERSATION
                    # ----------------------------------------

                    if lower_cmd in {"hey maya", "maya"}:
                        TERMINAL_LOGGER.voice("Wake-word 'Hey Maya' detected.")
                        TERMINAL_LOGGER.va_assist("I'm listening. Go ahead.")
                        self.broadcast_state(
                            "wake_detected",
                            "Wake word detected.",
                            {"wake_word": True, "mode": "conversation"},
                        )
                        self._speak(
                            "I'm listening. Go ahead."
                        )

                        active_conversation = True
                        continue

                    # ----------------------------------------
                    # COMMAND PROCESSING
                    # ----------------------------------------

                    self.broadcast_state(
                        "processing",
                        f"Processing command: {clean_cmd}",
                        {
                            "userCommand": clean_cmd,
                            "mode": "conversation",
                        },
                    )

                    # Dispatcher handles command execution,
                    # conversation storage and TTS response.
                    handled, response = d.execute_command(clean_cmd)

                    self._last_response = response or ""

                    if not handled and not response:
                        print(
                            "[VoiceService] Command was not handled:",
                            clean_cmd,
                        )
                        print(f"[VOICE DIAGNOSTIC] COMMAND_NOT_UNDERSTOOD: {clean_cmd}")

                    if d.intent_engine.classify_intent(clean_cmd).get("intent") == "application_shutdown":
                        print("[VoiceService] Explicit application shutdown command executed. Exiting listening loop.")
                        self._running = False
                        break

                    if self._should_stop():
                        continue

                    # IMPORTANT:
                    # execute_command() has already finished its TTS
                    # before returning. Do not speak the response again.
                    # Now return to listening.
                    self.broadcast_state(
                        "listening",
                        "Ready for your next command.",
                        {
                            "userCommand": clean_cmd,
                            "assistantResponse": self._last_response,
                            "handled": handled,
                            "mode": "conversation",
                        },
                    )

                    active_conversation = True

                    print(
                        "[VoiceService] Response completed. "
                        "Ready for the next command."
                    )

                # --------------------------------------------
                # WAKE-WORD STANDBY MODE
                # --------------------------------------------

                else:

                    self.broadcast_state(
                        "waiting",
                        "Listening for Hey Maya...",
                        {
                            "wake_word": "waiting",
                            "mode": "wake_word",
                        },
                    )

                    wake_detected = vat.listen_for_wake_word(
                        should_stop_fn=self._should_stop,
                    )

                    if not wake_detected or self._should_stop():
                        continue

                    print(
                        "[VoiceService] Hey Maya detected."
                    )
                    TERMINAL_LOGGER.voice("Wake-word 'Hey Maya' detected.")
                    TERMINAL_LOGGER.va_assist("I'm listening. Go ahead.")

                    self.broadcast_state(
                        "wake_detected",
                        "Wake word detected.",
                        {
                            "wake_word": True,
                            "detected": True,
                            "mode": "conversation",
                        },
                    )

                    self._speak(
                        "I'm listening. Go ahead."
                    )

                    active_conversation = True
                    silence_turns = 0

            except Exception as loop_error:

                print(
                    "[VoiceService] Loop iteration error:",
                    repr(loop_error),
                )

                self.broadcast_state(
                    "error",
                    f"Voice processing error: {loop_error}",
                )

                time.sleep(1.0)

        self.broadcast_state(
            "idle",
            "Voice assistant stopped.",
        )

        print("VoiceService background worker loop finished.")


# Global singleton instance
voice_service = VoiceService()
