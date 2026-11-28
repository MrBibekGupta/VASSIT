"""
Cell Manager for Microsoft Excel Assistant.
Handles cell reference extraction, coordinate navigation, and active cell tracking.
"""

from __future__ import annotations

import logging
import re
from typing import Optional, Tuple

from .excel_controller import ExcelController

logger = logging.getLogger(__name__)


class CellManager:
    """Handles cell coordinates, parsing, and navigation."""

    def __init__(self, controller: Optional[ExcelController] = None):
        self.controller = controller
        self.last_active_cell: str = "A1"

    def _get_controller(self, ec: Optional[ExcelController] = None) -> ExcelController:
        return ec or self.controller or ExcelController()

    def parse_coordinate(self, text: str) -> str:
        """Parse natural phrases into standard cell refs like 'B4'."""
        text = str(text).strip().upper()
        # Direct pattern
        m = re.search(r"\b([A-Z]{1,3}\d{1,7})\b", text)
        if m:
            return m.group(1)
        # "row 4 column 2" or "column B row 4"
        m_cr = re.search(r"\bCOL(?:UMN)?\s+([A-Z]|\d+)\s+(?:AND\s+)?ROW\s+(\d+)\b", text)
        if m_cr:
            col_part = m_cr.group(1)
            row_part = m_cr.group(2)
            col_letter = col_part if col_part.isalpha() else chr(64 + int(col_part))
            return f"{col_letter}{row_part}"

        m_rc = re.search(r"\bROW\s+(\d+)\s+(?:AND\s+)?COL(?:UMN)?\s+([A-Z]|\d+)\b", text)
        if m_rc:
            row_part = m_rc.group(1)
            col_part = m_rc.group(2)
            col_letter = col_part if col_part.isalpha() else chr(64 + int(col_part))
            return f"{col_letter}{row_part}"

        return self.last_active_cell or "A1"

    def navigate_to_cell(self, target_cell: str, ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Move active selection to target cell."""
        c = self._get_controller(ec)
        ref = self.parse_coordinate(target_cell)
        ok, msg = c.select_range(ref)
        if ok:
            self.last_active_cell = ref
        return ok, f"Navigated to cell {ref}."

    def get_cell_content(self, target_cell: str, ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Read content of target cell."""
        c = self._get_controller(ec)
        ref = self.parse_coordinate(target_cell)
        return c.get_cell_value(ref)


CELL_MANAGER = CellManager()
