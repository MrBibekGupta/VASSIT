"""Conversational state machine for voice-controlled Microsoft Notepad."""

from __future__ import annotations

import re
import time
from typing import Any, Callable, Dict, Optional, Tuple

from .notepad_controller import NOTEPAD_CONTROLLER

STATE_IDLE = "IDLE"
STATE_NOTEPAD_OPENING = "NOTEPAD_OPENING"
STATE_AWAITING_DOCUMENT_CHOICE = "AWAITING_DOCUMENT_CHOICE"
STATE_NEW_TAB_CREATING = "NEW_TAB_CREATING"
STATE_READY_FOR_DICTATION = "READY_FOR_DICTATION"
STATE_DICTATING = "DICTATING"
STATE_DICTATION_PAUSED = "DICTATION_PAUSED"
STATE_AWAITING_SAVE_LOCATION = "AWAITING_SAVE_LOCATION"
STATE_AWAITING_FILENAME = "AWAITING_FILENAME"
STATE_AWAITING_OVERWRITE_CONFIRM = "AWAITING_OVERWRITE_CONFIRM"
STATE_SAVING = "SAVING"
STATE_DOCUMENT_SAVED = "DOCUMENT_SAVED"
STATE_EXITING = "EXITING"
STATE_FAILED = "FAILED"

_NEW_TAB_PHRASES = (
    "open a new one",
    "new one",
    "new tab",
    "open a new tab",
    "open new tab",
    "create a new document",
    "create new document",
    "start a fresh document",
    "open a blank page",
    "blank page",
    "start a new file",
    "i want a new one",
    "create another tab",
    "start fresh",
    "new document please",
    "new document",
    "new file",
)

_PREVIOUS_DOC_PHRASES = (
    "open the previous one",
    "previous one",
    "previous document",
    "continue the previous document",
    "use my last file",
    "last file",
    "continue where i left off",
    "open the existing document",
    "existing document",
    "continue working on it",
    "continue previous",
    "previous",
)

_EXIT_PHRASES = (
    "i'm done",
    "im done",
    "no more",
    "exit notepad mode",
    "exit notepad",
    "stop working in notepad",
    "finish notepad",
    "that's all",
    "thats all",
    "i don't want to continue",
    "i do not want to continue",
    "back to normal assistant",
    "let's do something else",
    "leave notepad mode",
)

_SAVE_TRIGGERS = (
    "save this file",
    "save file",
    "save the file",
    "save document",
    "save this document",
    "save it",
    "save again",
    "save with another name",
    "save as",
)

_CONTINUE_PHRASES = (
    "continue writing",
    "add more text",
    "keep working",
    "resume dictation",
    "start speaking",
    "continue",
)

_PAUSE_PHRASES = (
    "stop dictation",
    "pause dictation",
    "i am finished",
    "i'm finished",
    "finish dictating",
)

_CANCEL_PHRASES = ("cancel", "never mind", "nevermind", "abort", "forget it")


def _norm(text: str) -> str:
    return re.sub(r"[.!?,।]+$", "", (text or "").strip().lower()).strip()


def _extract_folder(low: str) -> Optional[str]:
    if any(k in low for k in ("documents", "my documents", "document folder")):
        return "documents"
    if any(k in low for k in ("desktop", "my desktop")):
        return "desktop"
    if any(k in low for k in ("downloads", "my downloads", "download folder")):
        return "downloads"
    return None


class NotepadDialogueManager:
    """Manages multi-turn conversational Notepad workflows."""

    def __init__(self, controller: Any = None) -> None:
        self.nc = controller or NOTEPAD_CONTROLLER
        self.state: str = STATE_IDLE
        self.pending_folder: str = ""
        self.pending_filename: str = ""
        self._last_segment: str = ""
        self._last_segment_ts: float = 0.0

    def reset(self) -> None:
        self.state = STATE_IDLE
        self.pending_folder = ""
        self.pending_filename = ""
        self._last_segment = ""
        self._last_segment_ts = 0.0

    def _exit_mode(self) -> Tuple[bool, str, Dict[str, Any]]:
        self.state = STATE_EXITING
        self.reset()
        return True, "Okay. What would you like me to do next?", {"notepad_exited": True}

    def _is_command_not_dictation(self, low: str) -> bool:
        if low in _EXIT_PHRASES or low in _SAVE_TRIGGERS or low in _PAUSE_PHRASES or low in _CANCEL_PHRASES:
            return True
        if low in _NEW_TAB_PHRASES or low in _CONTINUE_PHRASES:
            return True
        if low in ("what do you want to do next", "what would you like to do next"):
            return True
        return False

    def handle_user_input(
        self,
        raw_text: str,
        broadcast_fn: Optional[Callable[..., Any]] = None,
    ) -> Tuple[bool, str, Dict[str, Any]]:
        text = (raw_text or "").strip()
        low = _norm(text)

        # Global exit from Notepad mode in any state
        if low in _EXIT_PHRASES:
            return self._exit_mode()

        # Explicit Notepad launch
        if re.fullmatch(
            r"(?:please\s+)?(?:open|launch|start)\s+(?:microsoft\s+)?notepad(?:\s+session)?",
            low,
        ) or low in ("start a new notepad session", "open notepad", "launch notepad", "start notepad", "open microsoft notepad"):
            self.state = STATE_NOTEPAD_OPENING
            res = self.nc.open_notepad()
            if not res.get("ok"):
                self.state = STATE_FAILED
                return (
                    False,
                    "I couldn't bring Notepad onto your screen. Please check the desktop application and try again.",
                    {"notepad_failed": True, "state": self.state},
                )
            self.state = STATE_AWAITING_DOCUMENT_CHOICE
            return (
                True,
                "Would you like to open a new tab or continue working on your previous document?",
                {"notepad_open": True, "state": self.state},
            )

        # State: AWAITING_DOCUMENT_CHOICE
        if self.state == STATE_AWAITING_DOCUMENT_CHOICE:
            if any(p == low or p in low for p in _NEW_TAB_PHRASES):
                self.state = STATE_NEW_TAB_CREATING
                res = self.nc.open_new_tab()
                if not res.get("ok"):
                    self.state = STATE_AWAITING_DOCUMENT_CHOICE
                    return False, res.get("error") or "I couldn't open a new Notepad tab.", {}
                self.state = STATE_READY_FOR_DICTATION
                self._last_segment = ""
                return (
                    True,
                    "Your new document is ready. Start speaking, and I'll type for you.",
                    {"notepad_ready": True, "state": self.state},
                )

            if any(p == low or p in low for p in _PREVIOUS_DOC_PHRASES):
                res = self.nc.focus_previous_document()
                if not res.get("ok"):
                    if res.get("no_previous"):
                        return (
                            True,
                            "I couldn't find a previous open document with content in Notepad. Would you like me to open a new tab?",
                            {"state": self.state},
                        )
                    return False, res.get("error") or "I couldn't access the previous Notepad document.", {}
                self.state = STATE_READY_FOR_DICTATION
                self._last_segment = ""
                return (
                    True,
                    "Your document is ready. Start speaking, and I'll type for you.",
                    {"notepad_ready": True, "state": self.state},
                )

            return (
                True,
                "Would you like to open a new tab or continue working on your previous document?",
                {"state": self.state},
            )

        # State: AWAITING_SAVE_LOCATION
        if self.state == STATE_AWAITING_SAVE_LOCATION:
            if low in _CANCEL_PHRASES:
                self.state = STATE_READY_FOR_DICTATION
                return True, "Save cancelled. You can continue dictating or tell me what to do next.", {}
            folder = _extract_folder(low)
            if not folder:
                return (
                    True,
                    "Please choose a save location: Documents, Desktop, or Downloads.",
                    {"state": self.state},
                )
            self.pending_folder = folder
            self.state = STATE_AWAITING_FILENAME
            return True, "What would you like to name your file?", {"state": self.state}

        # State: AWAITING_FILENAME
        if self.state == STATE_AWAITING_FILENAME:
            if low in _CANCEL_PHRASES:
                self.pending_folder = ""
                self.state = STATE_READY_FOR_DICTATION
                return True, "Save cancelled. You can continue dictating or tell me what to do next.", {}
            self.pending_filename = text
            self.state = STATE_SAVING
            res = self.nc.save_document(self.pending_folder, self.pending_filename, overwrite=False)
            if res.get("conflict"):
                self.state = STATE_AWAITING_OVERWRITE_CONFIRM
                return (
                    True,
                    f"A file named '{res['filename']}' already exists in {self.pending_folder.title()}. Would you like to replace it or choose another name?",
                    {"state": self.state},
                )
            if not res.get("ok"):
                self.state = STATE_READY_FOR_DICTATION
                return False, res.get("error") or "I couldn't save the Notepad file.", {}
            self.state = STATE_DOCUMENT_SAVED
            return (
                True,
                "Your file has been saved successfully. What would you like to do next?",
                {"notepad_saved": True, "path": res.get("path"), "state": self.state},
            )

        # State: AWAITING_OVERWRITE_CONFIRM
        if self.state == STATE_AWAITING_OVERWRITE_CONFIRM:
            if low in _CANCEL_PHRASES:
                self.pending_folder = ""
                self.pending_filename = ""
                self.state = STATE_READY_FOR_DICTATION
                return True, "Save cancelled. Your document was not overwritten.", {}
            if any(w in low for w in ("replace", "overwrite", "yes")):
                self.state = STATE_SAVING
                res = self.nc.save_document(self.pending_folder, self.pending_filename, overwrite=True)
                if not res.get("ok"):
                    self.state = STATE_READY_FOR_DICTATION
                    return False, res.get("error") or "I couldn't save the Notepad file.", {}
                self.state = STATE_DOCUMENT_SAVED
                return (
                    True,
                    "Your file has been saved successfully. What would you like to do next?",
                    {"notepad_saved": True, "path": res.get("path"), "state": self.state},
                )
            self.state = STATE_AWAITING_FILENAME
            return True, "Okay. What would you like to name your file?", {"state": self.state}

        # Commands valid ONLY after Notepad visibility gate has passed (active document workflow)
        if self.state in (
            STATE_READY_FOR_DICTATION,
            STATE_DICTATING,
            STATE_DICTATION_PAUSED,
            STATE_DOCUMENT_SAVED,
        ):
            if low in _SAVE_TRIGGERS:
                if not self.nc.verify_visible():
                    self.state = STATE_FAILED
                    return False, "Notepad closed unexpectedly. Please reopen Notepad first.", {}
                self.pending_folder = ""
                self.pending_filename = ""
                self.state = STATE_AWAITING_SAVE_LOCATION
                return True, "Where would you like to save your document?", {"state": self.state}

            if any(p == low or p in low for p in _NEW_TAB_PHRASES):
                self.state = STATE_NEW_TAB_CREATING
                res = self.nc.open_new_tab()
                if not res.get("ok"):
                    self.state = STATE_READY_FOR_DICTATION
                    return False, res.get("error") or "I couldn't open a new Notepad tab.", {}
                self.state = STATE_READY_FOR_DICTATION
                self._last_segment = ""
                return (
                    True,
                    "Your new document is ready. Start speaking, and I'll type for you.",
                    {"notepad_ready": True, "state": self.state},
                )

            if low in _PAUSE_PHRASES:
                self.state = STATE_DICTATION_PAUSED
                return True, "Dictation paused. Say 'continue writing' to resume or 'save this file' to save.", {"state": self.state}

            if low in _CONTINUE_PHRASES:
                if not self.nc.verify_visible():
                    self.state = STATE_FAILED
                    return False, "Notepad is no longer open. Please say 'open Notepad' first.", {}
                self.state = STATE_READY_FOR_DICTATION
                return True, "Your document is ready. Start speaking, and I'll type for you.", {"state": self.state}

        # Live dictation text insertion
        if self.state in (STATE_READY_FOR_DICTATION, STATE_DICTATING):
            if self._is_command_not_dictation(low):
                return True, "Tell me what you'd like to do next in Notepad.", {"state": self.state}

            # Duplicate segment protection (same text within 2.5s)
            now = time.time()
            if self._last_segment and low == _norm(self._last_segment) and (now - self._last_segment_ts) < 2.5:
                return True, "", {"duplicate_ignored": True}

            self.state = STATE_DICTATING
            ins = self.nc.append_text(text)
            if not ins.get("ok"):
                return False, ins.get("error") or "Failed to insert dictated text into Notepad.", {}
            self._last_segment = text
            self._last_segment_ts = now
            return True, "", {"notepad_dictated": True, "inserted": ins.get("inserted", text)}

        if self.state == STATE_DICTATION_PAUSED:
            return True, "Dictation is paused. Say 'continue writing' or 'save this file'.", {"state": self.state}

        if self.state == STATE_DOCUMENT_SAVED:
            return (
                True,
                "Your document is saved. You can say 'continue writing', 'open a new tab', or 'exit Notepad mode'.",
                {"state": self.state},
            )

        return False, "Notepad is not active yet. Say 'open Notepad' to begin.", {"state": self.state}


NOTEPAD_DIALOGUE_MANAGER = NotepadDialogueManager()
