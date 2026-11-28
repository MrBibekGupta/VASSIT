"""
Excel Response Manager for Microsoft Excel Assistant.
Constructs natural voice responses and rich UI event cards for the React frontend.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, Optional

logger = logging.getLogger(__name__)


class ExcelResponseManager:
    """Formats speech output and dispatches frontend UI cards."""

    def emit_card(self, card_type: str, data: Dict[str, Any], broadcast_fn: Optional[Callable] = None):
        """Send a real-time event card to the frontend."""
        if not broadcast_fn:
            return
        payload = {
            "type": "excel_ui_card",
            "card_type": card_type,
            "data": data,
        }
        try:
            broadcast_fn(payload)
        except Exception as e:
            logger.warning(f"Could not broadcast Excel UI card: {e}")

    def format_save_success(self, file_path: str, filename: str, size_str: str,
                            broadcast_fn: Optional[Callable] = None) -> str:
        """Construct response and emit card for successful save."""
        self.emit_card("save_success", {
            "file_path": file_path,
            "filename": filename,
            "size": size_str,
        }, broadcast_fn)
        return f"Workbook saved successfully as {filename} ({size_str})."

    def format_formula_result(self, cell: str, formula: str, value: Any,
                              broadcast_fn: Optional[Callable] = None) -> str:
        """Construct response and emit card for evaluated formula."""
        self.emit_card("formula_result", {
            "cell": cell,
            "formula": formula,
            "result": value,
        }, broadcast_fn)
        return f"Inserted formula {formula} in cell {cell}. The result is {value}."

    def format_chart_created(self, chart_type: str, title: str, range_ref: str,
                             broadcast_fn: Optional[Callable] = None) -> str:
        """Construct response and emit card for chart creation."""
        self.emit_card("chart_created", {
            "chart_type": chart_type,
            "title": title,
            "range": range_ref,
        }, broadcast_fn)
        return f"Created {chart_type} chart titled '{title}'."


EXCEL_RESPONSE_MANAGER = ExcelResponseManager()
