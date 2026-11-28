"""
Excel Session Manager for Microsoft Excel Assistant.
Coordinates the finite state machine for spreadsheet workflows, task pausing,
resumption, recovery drafts, and synchronization with the Global Service Manager.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .excel_autosave import EXCEL_AUTOSAVE
from .excel_context_manager import EXCEL_CONTEXT_MANAGER, ExcelContextManager
from .excel_controller import ExcelController

logger = logging.getLogger(__name__)

# Standard Workflow States
STATE_IDLE = "IDLE"
STATE_WORKBOOK_TYPE_SELECTION = "WORKBOOK_TYPE_SELECTION"
STATE_REQUIREMENTS_GATHERING = "REQUIREMENTS_GATHERING"
STATE_EXISTING_WORKBOOK_SELECTION = "EXISTING_WORKBOOK_SELECTION"
STATE_DATA_ENTRY = "DATA_ENTRY"
STATE_FORMULA_CREATION = "FORMULA_CREATION"
STATE_FORMATTING = "FORMATTING"
STATE_CHART_CREATION = "CHART_CREATION"
STATE_DATA_ANALYSIS = "DATA_ANALYSIS"
STATE_WORKBOOK_REVIEW = "WORKBOOK_REVIEW"
STATE_SAVE_CONFIRMATION = "SAVE_CONFIRMATION"
STATE_SAVE_LOCATION_SELECTION = "SAVE_LOCATION_SELECTION"
STATE_FILENAME_SELECTION = "FILENAME_SELECTION"
STATE_WORKBOOK_SAVED = "WORKBOOK_SAVED"
STATE_PAUSED_FOR_OTHER_SERVICE = "PAUSED_FOR_OTHER_SERVICE"


class ExcelSessionManager:
    """Manages active Excel workflow states, transitions, pausing, and resumption."""

    def __init__(self, context: Optional[ExcelContextManager] = None):
        self.context = context or EXCEL_CONTEXT_MANAGER
        self.state: str = STATE_IDLE
        self.previous_state: Optional[str] = None
        self.pending_question: str = ""
        self.pending_candidates: List[Dict[str, Any]] = []
        self.pending_save_folder: Optional[Path] = None
        self.pending_save_filename: Optional[str] = None
        self.pending_save_format: str = "xlsx"
        self.last_state_change: float = time.time()

    def set_state(self, new_state: str, pending_question: str = ""):
        """Transition to a new workflow state."""
        self.previous_state = self.state
        self.state = new_state
        self.pending_question = pending_question
        self.context.pending_question = pending_question
        self.last_state_change = time.time()
        logger.info(f"[ExcelSession] Transition: {self.previous_state} -> {self.state} (Question: '{pending_question}')")

    def reset(self):
        """Reset session to clean idle state."""
        self.state = STATE_IDLE
        self.previous_state = None
        self.pending_question = ""
        self.pending_candidates.clear()
        self.pending_save_folder = None
        self.pending_save_filename = None
        self.pending_save_format = "xlsx"
        self.context.reset()

    def pause_session(self, ec: ExcelController) -> Dict[str, Any]:
        """
        Safely pause the Excel workflow when switching to another service.
        Creates an autosave recovery draft, preserves state, and returns snapshot dict.
        """
        draft_path = EXCEL_AUTOSAVE.save_recovery_draft(
            ec=ec,
            topic=self.context.spreadsheet_topic or "",
            workflow_state=self.state,
        )

        paused_state = self.state
        self.set_state(STATE_PAUSED_FOR_OTHER_SERVICE, pending_question="Session paused for another service.")

        snapshot = {
            "workflow_state": paused_state,
            "spreadsheet_topic": self.context.spreadsheet_topic,
            "workbook_name": self.context.workbook_name,
            "active_file_path": ec.active_file_path,
            "pending_question": self.pending_question,
            "pending_save_folder": str(self.pending_save_folder) if self.pending_save_folder else None,
            "pending_save_filename": self.pending_save_filename,
            "recovery_draft": draft_path,
            "context": self.context.to_dict(),
            "timestamp": time.time(),
        }
        logger.info(f"[ExcelSession] Paused workflow state '{paused_state}'. Recovery draft: {draft_path}")
        return snapshot

    def resume_session(self, preserved_state: Dict[str, Any], ec: ExcelController) -> Tuple[bool, str]:
        """
        Resume a previously paused Excel session.
        Restores context, verifies active workbook, and prompts user for next action.
        """
        prev_workflow_state = preserved_state.get("workflow_state", STATE_DATA_ENTRY)
        self.pending_question = preserved_state.get("pending_question", "")
        self.pending_save_filename = preserved_state.get("pending_save_filename")

        saved_folder = preserved_state.get("pending_save_folder")
        if saved_folder:
            self.pending_save_folder = Path(saved_folder)

        ctx_data = preserved_state.get("context", {})
        if ctx_data:
            self.context.from_dict(ctx_data)

        # Restore workbook if needed
        recovery_draft = preserved_state.get("recovery_draft")
        if ec.workbook is None:
            if recovery_draft and Path(recovery_draft).is_file():
                EXCEL_AUTOSAVE.restore_recovery_draft(recovery_draft, ec)
            elif preserved_state.get("active_file_path") and Path(preserved_state["active_file_path"]).is_file():
                ec.open_existing_workbook(preserved_state["active_file_path"])
            else:
                ec.ensure_workbook()

        self.set_state(prev_workflow_state, pending_question=self.pending_question)
        topic = self.context.spreadsheet_topic or "your spreadsheet"
        msg = f"Resuming Microsoft Excel on {topic}. What would you like to do next?"
        return True, msg


EXCEL_SESSION_MANAGER = ExcelSessionManager()
