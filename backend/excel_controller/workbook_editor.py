"""
Workbook Editor for Microsoft Excel Assistant.
Handles targeted cell modifications, row/column clearing, deletions with confirmation,
and find-and-replace operations.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Optional, Tuple

from .excel_controller import ExcelController

logger = logging.getLogger(__name__)


class WorkbookEditor:
    """Manages editing, clearing, row deletions, and text replacements in Excel."""

    def __init__(self, controller: Optional[ExcelController] = None):
        self.controller = controller

    def _get_controller(self, ec: Optional[ExcelController] = None) -> ExcelController:
        return ec or self.controller or ExcelController()

    def edit_cell(self, cell_ref: str, new_value: Any, ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Update single cell value."""
        c = self._get_controller(ec)
        return c.set_cell_value(cell_ref, new_value)

    def clear_range(self, range_ref: str, ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Clear values in specified range."""
        c = self._get_controller(ec)
        c.ensure_workbook()
        try:
            rng = c.sheet.Range(range_ref)
            rng.ClearContents()
            return True, f"Cleared contents of {range_ref}."
        except Exception as e:
            return False, f"Could not clear range: {e}"

    def delete_row(self, row_index: int, confirmed: bool = False, ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Delete specific row with safety confirmation check."""
        if not confirmed:
            return False, f"Are you sure you want to delete row {row_index}? Please confirm."
        c = self._get_controller(ec)
        c.ensure_workbook()
        try:
            rng = c.sheet.Range(f"A{row_index}:Z{row_index}")
            rng.Delete()
            return True, f"Deleted row {row_index}."
        except Exception as e:
            return False, f"Could not delete row: {e}"

    def find_and_replace(self, find_text: str, replace_text: str,
                         ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Replace occurrences of text across active worksheet."""
        c = self._get_controller(ec)
        c.ensure_workbook()
        count = 0
        used = c.sheet.UsedRange
        if not used or used.Value in (None, ()):
            return False, "Worksheet is empty."

        # If mock, iterate over cells
        if hasattr(c.sheet, "_cells"):
            for cell in c.sheet._cells.values():
                if cell.value is not None and find_text.lower() in str(cell.value).lower():
                    # Case-insensitive replacement
                    pattern = re.compile(re.escape(find_text), re.IGNORECASE)
                    cell.value = pattern.sub(replace_text, str(cell.value))
                    count += 1
        else:
            try:
                # COM Replace
                used.Replace(What=find_text, Replacement=replace_text, LookAt=2, MatchCase=False)
                return True, f"Replaced occurrences of '{find_text}' with '{replace_text}'."
            except Exception as e:
                return False, f"Replace failed: {e}"

        return True, f"Replaced {count} occurrence{'s' if count != 1 else ''} of '{find_text}' with '{replace_text}'."


WORKBOOK_EDITOR = WorkbookEditor()
