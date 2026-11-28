"""
Worksheet Manager for Microsoft Excel Assistant.
Coordinates multi-sheet operations: creating, renaming, switching, copying, and deleting worksheets.
"""

from __future__ import annotations

import logging
import re
from typing import List, Optional, Tuple

from .excel_controller import ExcelController

logger = logging.getLogger(__name__)


class WorksheetManager:
    """Manages worksheets in active Excel workbooks."""

    def __init__(self, controller: Optional[ExcelController] = None):
        self.controller = controller

    def _get_controller(self, ec: Optional[ExcelController] = None) -> ExcelController:
        return ec or self.controller or ExcelController()

    def add_sheet(self, name: Optional[str] = None, ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Create a new worksheet with an optional title."""
        c = self._get_controller(ec)
        return c.add_worksheet(name=name)

    def rename_sheet(self, old_name: str, new_name: str, ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Rename an existing worksheet."""
        c = self._get_controller(ec)
        return c.rename_worksheet(old_name, new_name)

    def switch_sheet(self, sheet_name: str, ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Switch active worksheet view to target sheet."""
        c = self._get_controller(ec)
        return c.activate_worksheet(sheet_name)

    def delete_sheet(self, sheet_name: str, confirmed: bool = False, ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Delete worksheet after user confirmation."""
        c = self._get_controller(ec)
        sheets = c.list_worksheets()
        if len(sheets) <= 1:
            return False, "Cannot delete the only worksheet in the workbook."
        if not confirmed:
            return False, f"Are you sure you want to delete sheet '{sheet_name}'? Please confirm."
        return c.delete_worksheet(sheet_name)

    def list_sheets(self, ec: Optional[ExcelController] = None) -> List[str]:
        """Return list of sheet names."""
        c = self._get_controller(ec)
        return c.list_worksheets()


WORKSHEET_MANAGER = WorksheetManager()
