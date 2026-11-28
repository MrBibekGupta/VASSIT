"""
Sorting & Filtering Manager for Microsoft Excel Assistant.
Handles row-integrity preserving sorting and AutoFilter management.
"""

from __future__ import annotations

import logging
import re
from typing import Optional, Tuple

from .excel_controller import ExcelController

logger = logging.getLogger(__name__)


class SortingFilteringManager:
    """Manages sorting and filtering with strict row integrity protection."""

    def __init__(self, controller: Optional[ExcelController] = None):
        self.controller = controller

    def _get_controller(self, ec: Optional[ExcelController] = None) -> ExcelController:
        return ec or self.controller or ExcelController()

    def sort_data(self, key_col: str, descending: bool = False,
                  range_ref: Optional[str] = None, ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """
        Sort full data rows by key column. Always preserves entire row integrity.
        """
        c = self._get_controller(ec)
        c.ensure_workbook()
        # Find column letter
        key_letter = key_col.strip().upper()
        if not key_letter.isalpha():
            m = re.search(r"\bCOL(?:UMN)?\s+([A-Z]|\d+)\b", key_col, re.I)
            if m:
                part = m.group(1)
                key_letter = part.upper() if part.isalpha() else chr(64 + int(part))
            else:
                key_letter = "A"

        # Determine full range if not specified
        used = c.sheet.UsedRange
        if not range_ref:
            if hasattr(used, "start_row"):
                start_l = c._col_to_letter(used.start_col)
                end_l = c._col_to_letter(used.end_col)
                range_ref = f"{start_l}{used.start_row}:{end_l}{used.end_row}"
            else:
                range_ref = "A1:Z100"

        return c.sort_range(range_ref, key_letter, descending=descending, has_header=True)

    def apply_filter(self, col_index_or_name: str, criteria: str,
                     range_ref: Optional[str] = None, ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Apply filter criteria to specific column."""
        c = self._get_controller(ec)
        c.ensure_workbook()
        used = c.sheet.UsedRange
        if not range_ref:
            if hasattr(used, "start_row"):
                start_l = c._col_to_letter(used.start_col)
                end_l = c._col_to_letter(used.end_col)
                range_ref = f"{start_l}{used.start_row}:{end_l}{used.end_row}"
            else:
                range_ref = "A1:Z100"

        col_idx = 1
        if str(col_index_or_name).isdigit():
            col_idx = int(col_index_or_name)
        elif len(str(col_index_or_name).strip()) == 1 and str(col_index_or_name).strip().isalpha():
            col_idx = ord(str(col_index_or_name).upper()) - ord('A') + 1

        return c.filter_range(range_ref, col_idx, criteria)

    def clear_filter(self, ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Remove AutoFilter from active sheet."""
        c = self._get_controller(ec)
        c.ensure_workbook()
        try:
            if hasattr(c.sheet, "AutoFilterMode"):
                c.sheet.AutoFilterMode = False
            return True, "Removed filters from worksheet."
        except Exception as e:
            return False, f"Could not clear filters: {e}"


SORTING_FILTERING_MANAGER = SortingFilteringManager()
