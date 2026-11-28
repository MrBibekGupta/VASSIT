"""
Word Session Manager for Microsoft Word Assistant.
Coordinates the finite state machine for document workflows, task pausing,
resumption, recovery, and synchronization with the Global Service Manager.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .document_autosave import DOCUMENT_AUTOSAVE
from .word_context_manager import WORD_CONTEXT_MANAGER, WordContextManager
from .word_controller import WordController

logger = logging.getLogger(__name__)

# Standard Workflow States
STATE_IDLE = "IDLE"
STATE_DOCUMENT_TYPE_SELECTION = "DOCUMENT_TYPE_SELECTION"
STATE_TOPIC_SELECTION = "TOPIC_SELECTION"
STATE_EXISTING_DOCUMENT_SELECTION = "EXISTING_DOCUMENT_SELECTION"
STATE_DOCUMENT_ANALYSIS = "DOCUMENT_ANALYSIS"
STATE_READY_FOR_DICTATION = "READY_FOR_DICTATION"
STATE_DICTATION_ACTIVE = "DICTATION_ACTIVE"
STATE_DICTATION_PAUSED = "DICTATION_PAUSED"
STATE_DICTATION_FINISHED = "DICTATION_FINISHED"
STATE_DOCUMENT_REVIEW = "DOCUMENT_REVIEW"
STATE_EDITING_INSTRUCTIONS = "EDITING_INSTRUCTIONS"
STATE_SAVE_CONFIRMATION = "SAVE_CONFIRMATION"
STATE_SAVE_LOCATION_SELECTION = "SAVE_LOCATION_SELECTION"
STATE_FILENAME_SELECTION = "FILENAME_SELECTION"
STATE_DOCUMENT_SAVED = "DOCUMENT_SAVED"
STATE_PAUSED_FOR_OTHER_SERVICE = "PAUSED_FOR_OTHER_SERVICE"


class WordSessionManager:
    """Manages active Word workflow states, transitions, pausing, and resumption."""

    def __init__(self, context: Optional[WordContextManager] = None):
        self.context = context or WORD_CONTEXT_MANAGER
        self.state: str = STATE_IDLE
        self.previous_state: Optional[str] = None
        self.pending_question: str = ""
        self.pending_candidates: List[Dict[str, Any]] = []
        self.pending_save_folder: Optional[Path] = None
        self.pending_save_filename: Optional[str] = None
        self.last_state_change: float = time.time()

    def set_state(self, new_state: str, pending_question: str = ""):
        """Transition to a new workflow state."""
        self.previous_state = self.state
        self.state = new_state
        self.pending_question = pending_question
        self.context.pending_question = pending_question
        self.last_state_change = time.time()
        logger.info(f"[WordSession] Transition: {self.previous_state} -> {self.state} (Question: '{pending_question}')")

    def reset(self):
        """Reset session to clean idle state."""
        self.state = STATE_IDLE
        self.previous_state = None
        self.pending_question = ""
        self.pending_candidates.clear()
        self.pending_save_folder = None
        self.pending_save_filename = None
        self.context.reset()

    def pause_session(self, wc: WordController) -> Dict[str, Any]:
        """
        Safely pause the Word workflow when switching to another service.
        Flushes speech, creates an autosave recovery draft, preserves state,
        and returns a snapshot dict for the Global Service Manager.
        """
        # Save recovery draft
        draft_path = DOCUMENT_AUTOSAVE.save_recovery_draft(
            wc=wc,
            topic=self.context.document_topic or "",
            workflow_state=self.state,
        )

        paused_state = self.state
        self.set_state(STATE_PAUSED_FOR_OTHER_SERVICE, pending_question="Session paused for another service.")

        snapshot = {
            "workflow_state": paused_state,
            "document_topic": self.context.document_topic,
            "document_title": self.context.document_title,
            "active_file_path": wc.active_file_path,
            "pending_question": self.pending_question,
            "pending_save_folder": str(self.pending_save_folder) if self.pending_save_folder else None,
            "pending_save_filename": self.pending_save_filename,
            "recovery_draft": draft_path,
            "context": self.context.to_dict(),
            "timestamp": time.time(),
        }
        logger.info(f"[WordSession] Paused workflow state '{paused_state}'. Recovery draft: {draft_path}")
        return snapshot

    def resume_session(self, snapshot: Dict[str, Any], wc: WordController) -> Tuple[bool, str]:
        """
        Restore workflow state, active document, and pending prompt after returning to Word.
        """
        try:
            prev_wf = snapshot.get("workflow_state", STATE_READY_FOR_DICTATION)
            if prev_wf == STATE_PAUSED_FOR_OTHER_SERVICE:
                prev_wf = STATE_READY_FOR_DICTATION

            # Restore context
            if "context" in snapshot:
                self.context.restore_from_dict(snapshot["context"])

            self.pending_question = snapshot.get("pending_question", "")

            # Ensure document is open and activated
            wc.ensure_document()
            try:
                wc.document.Activate()
                wc.word.Visible = True
            except Exception:
                pass

            # Restore state
            self.set_state(prev_wf, pending_question=self.pending_question)

            # Craft resumption message
            doc_label = self.context.document_title or self.context.document_topic or "document"
            if prev_wf in (STATE_DICTATION_ACTIVE, STATE_READY_FOR_DICTATION):
                msg = f"Resumed your Word document on '{doc_label}'. Please continue dictating whenever you're ready."
            elif prev_wf == STATE_DOCUMENT_REVIEW:
                msg = f"Resumed your Word document on '{doc_label}'. Would you like me to review and improve it, or save the file?"
            elif prev_wf in (STATE_SAVE_LOCATION_SELECTION, STATE_FILENAME_SELECTION):
                msg = f"Resumed your Word document. {self.pending_question or 'Where would you like to save it?'}"
            else:
                msg = f"Resumed your Word document. {self.pending_question or 'How would you like to proceed?'}"

            logger.info(f"[WordSession] Resumed workflow into '{self.state}'. Prompt: {msg}")
            return True, msg

        except Exception as e:
            logger.error(f"[WordSession] Error during resumption: {e}")
            self.set_state(STATE_READY_FOR_DICTATION)
            return True, "Resumed your Word document session."


WORD_SESSION_MANAGER = WordSessionManager()
