"""
Excel Context Manager for Microsoft Excel Assistant.
Maintains conversational and document context across multi-turn interactions.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class ExcelContextManager:
    """Tracks state and context for conversational spreadsheet operations."""

    def __init__(self):
        self.workbook_name: str = ""
        self.active_file_path: Optional[str] = None
        self.active_sheet: str = "Sheet1"
        self.active_cell: str = "A1"
        self.active_range: str = "A1"
        self.spreadsheet_topic: str = ""
        self.headers: List[str] = []
        self.pending_question: str = ""
        self.pending_candidates: List[Dict[str, Any]] = []
        self.last_action: str = ""

    def reset(self):
        """Reset context to default clean state."""
        self.workbook_name = ""
        self.active_file_path = None
        self.active_sheet = "Sheet1"
        self.active_cell = "A1"
        self.active_range = "A1"
        self.spreadsheet_topic = ""
        self.headers.clear()
        self.pending_question = ""
        self.pending_candidates.clear()
        self.last_action = ""

    def to_dict(self) -> Dict[str, Any]:
        """Serialize context to dictionary for persistence/snapshots."""
        return {
            "workbook_name": self.workbook_name,
            "active_file_path": self.active_file_path,
            "active_sheet": self.active_sheet,
            "active_cell": self.active_cell,
            "active_range": self.active_range,
            "spreadsheet_topic": self.spreadsheet_topic,
            "headers": list(self.headers),
            "pending_question": self.pending_question,
            "last_action": self.last_action,
        }

    def from_dict(self, data: Dict[str, Any]):
        """Restore context from dictionary."""
        self.workbook_name = data.get("workbook_name", "")
        self.active_file_path = data.get("active_file_path")
        self.active_sheet = data.get("active_sheet", "Sheet1")
        self.active_cell = data.get("active_cell", "A1")
        self.active_range = data.get("active_range", "A1")
        self.spreadsheet_topic = data.get("spreadsheet_topic", "")
        self.headers = list(data.get("headers", []))
        self.pending_question = data.get("pending_question", "")
        self.last_action = data.get("last_action", "")


EXCEL_CONTEXT_MANAGER = ExcelContextManager()
