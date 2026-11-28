"""
Data Entry Manager for Microsoft Excel Assistant.
Handles tabular data ingestion, appending records, and preserving identifier formats
(such as leading zeros like '00125' and telephone numbers).
"""

from __future__ import annotations

import logging
import re
from typing import Any, List, Optional, Tuple

from .excel_controller import ExcelController

logger = logging.getLogger(__name__)


class DataEntryManager:
    """Manages tabular data entry, appending records, and format preservation."""

    def __init__(self, controller: Optional[ExcelController] = None):
        self.controller = controller

    def _get_controller(self, ec: Optional[ExcelController] = None) -> ExcelController:
        return ec or self.controller or ExcelController()

    @staticmethod
    def is_identifier(val: Any) -> bool:
        """
        Check if a value represents a text identifier (e.g. '00125', phone numbers)
        that must preserve leading zeros and not convert to scientific notation.
        """
        val_str = str(val).strip()
        if not val_str:
            return False
        # Starts with zero followed by digits (e.g. '00125', '0981234567')
        if len(val_str) > 1 and val_str.startswith("0") and val_str.isdigit():
            return True
        # Phone numbers with formatting (e.g. '+977-9812345678', '01-4455667')
        if re.match(r"^(\+?\d{1,4}[-\s]?)?\(?\d{2,5}\)?[-\s]?\d{3,9}$", val_str):
            return True
        # Product codes with alphanumeric like 'SKU-0012'
        if re.match(r"^[A-Z0-9]+[-_]\d+$", val_str, re.I):
            return True
        return False

    def insert_headers(self, headers: List[str], start_cell: str = "A1",
                       style_as_header: bool = True, ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Insert column headers across row."""
        c = self._get_controller(ec)
        ok, msg = c.set_range_values(start_cell, [headers], preserve_text_ids=False)
        if ok and style_as_header:
            start_col_letter = c.parse_cell_reference(start_cell)
            end_col_idx = c._cell_to_coord(start_cell)[1] + len(headers) - 1
            end_col_letter = c._col_to_letter(end_col_idx)
            header_row = c._cell_to_coord(start_cell)[0]
            rng_ref = f"{start_col_letter}:{end_col_letter}{header_row}" if ":" in start_col_letter else f"{start_cell}:{end_col_letter}{header_row}"
            c.apply_formatting(rng_ref, "header")
            c.apply_formatting(rng_ref, "bold")
        return ok, f"Inserted {len(headers)} column headers at {start_cell}."

    def append_record(self, values: List[Any], ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Append a data row preserving all leading zeros and identifiers."""
        c = self._get_controller(ec)
        ok, row_idx = c.append_row(values, preserve_text_ids=True)
        if ok:
            return True, f"Appended new record at row {row_idx}: {', '.join(str(v) for v in values)}."
        return False, "Failed to append record."

    def populate_grid(self, start_cell: str, matrix: List[List[Any]], ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Bulk populate rows and columns with identifier safety."""
        c = self._get_controller(ec)
        return c.set_range_values(start_cell, matrix, preserve_text_ids=True)

    def parse_spoken_row(self, spoken_text: str) -> List[str]:
        """Parse spoken comma-separated or word-separated row items."""
        clean = re.sub(r"^(?:add\s+row|enter\s+row|insert\s+record|add\s+record|row\s+data)\s*", "", spoken_text, flags=re.I).strip()
        if "," in clean:
            return [item.strip() for item in clean.split(",") if item.strip()]
        # Space or 'and' separated
        parts = re.split(r"\s+and\s+|\s*,\s*", clean, flags=re.I)
        return [p.strip() for p in parts if p.strip()]


DATA_ENTRY_MANAGER = DataEntryManager()
