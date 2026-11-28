"""
Formatting Manager for Microsoft Excel Assistant.
Handles visual styling, number formats (currency, percent, date, text),
cell borders, background fills, autofit columns, and freeze panes.
"""

from __future__ import annotations

import logging
import re
from typing import Optional, Tuple

from .excel_config import FMT_CURRENCY, FMT_DATE, FMT_DECIMAL, FMT_INTEGER, FMT_PERCENT, FMT_TEXT
from .excel_controller import ExcelController

logger = logging.getLogger(__name__)


class FormattingManager:
    """Coordinates cell and table styling in active Excel workbooks."""

    def __init__(self, controller: Optional[ExcelController] = None):
        self.controller = controller

    def _get_controller(self, ec: Optional[ExcelController] = None) -> ExcelController:
        return ec or self.controller or ExcelController()

    def format_range(self, range_ref: str, style_type: str, ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Apply requested formatting to range."""
        c = self._get_controller(ec)
        st = style_type.lower()
        if "currency" in st or "dollar" in st:
            return c.apply_formatting(range_ref, "currency")
        elif "percent" in st:
            return c.apply_formatting(range_ref, "percent")
        elif "header" in st or "title" in st:
            return c.apply_formatting(range_ref, "header")
        elif "bold" in st:
            return c.apply_formatting(range_ref, "bold")
        elif "italic" in st:
            return c.apply_formatting(range_ref, "italic")
        elif "border" in st:
            return c.apply_formatting(range_ref, "border")
        return c.apply_formatting(range_ref, style_type)

    def set_number_format(self, range_ref: str, format_name: str, ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Apply explicit number format."""
        c = self._get_controller(ec)
        fmt_map = {
            "currency": FMT_CURRENCY,
            "percent": FMT_PERCENT,
            "date": FMT_DATE,
            "text": FMT_TEXT,
            "integer": FMT_INTEGER,
            "decimal": FMT_DECIMAL,
        }
        fmt = fmt_map.get(format_name.lower(), "General")
        c.ensure_workbook()
        try:
            rng = c.sheet.Range(range_ref)
            rng.NumberFormat = fmt
            return True, f"Applied {format_name} format ({fmt}) to {range_ref}."
        except Exception as e:
            return False, f"Could not apply format: {e}"

    def autofit_columns(self, range_ref: Optional[str] = None, ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Auto-fit column widths to content."""
        c = self._get_controller(ec)
        c.ensure_workbook()
        try:
            rng = c.sheet.Range(range_ref) if range_ref else c.sheet.UsedRange
            rng.EntireColumn.AutoFit()
            return True, "Auto-fitted column widths to content."
        except Exception as e:
            return False, f"Could not autofit columns: {e}"

    def freeze_panes(self, split_row: int = 2, split_col: int = 1, ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Freeze header rows or columns."""
        c = self._get_controller(ec)
        return c.freeze_panes(split_row, split_col)


FORMATTING_MANAGER = FormattingManager()
