"""
Workbook Summariser for Microsoft Excel Assistant.
Generates concise, human-friendly voice summaries and frontend descriptions
from workbook structural analysis.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from .excel_controller import ExcelController
from .workbook_analyser import WORKBOOK_ANALYSER, WorkbookAnalyser

logger = logging.getLogger(__name__)


class WorkbookSummariser:
    """Summarises workbook contents for speech synthesis and chat UI."""

    def __init__(self, analyser: Optional[WorkbookAnalyser] = None):
        self.analyser = analyser or WORKBOOK_ANALYSER

    def generate_summary(self, ec: Optional[ExcelController] = None) -> str:
        """Produce a voice-ready summary of the active workbook."""
        info = self.analyser.inspect_workbook(ec)
        sheet_count = info.get("sheet_count", 1)
        sheets = info.get("sheets", [])

        if not sheets:
            return "This workbook is currently empty."

        first_sheet = sheets[0]
        sheet_name = first_sheet.get("name", "Sheet1")
        row_count = first_sheet.get("row_count", 0)
        col_count = first_sheet.get("col_count", 0)
        headers = [h for h in first_sheet.get("headers", []) if h]

        if row_count == 0:
            return f"The workbook has {sheet_count} sheet{'s' if sheet_count > 1 else ''}, and '{sheet_name}' is currently empty."

        summary = f"This workbook contains {sheet_count} sheet{'s' if sheet_count > 1 else ''}. "
        summary += f"The active sheet '{sheet_name}' has {row_count} rows across {col_count} columns"
        if headers:
            headers_preview = ", ".join(headers[:5])
            if len(headers) > 5:
                headers_preview += f", and {len(headers) - 5} more"
            summary += f": {headers_preview}."
        else:
            summary += "."

        # Check for charts and tables
        charts = sum(s.get("chart_count", 0) for s in sheets)
        tables = sum(s.get("table_count", 0) for s in sheets)
        extras = []
        if tables:
            extras.append(f"{tables} formatted table{'s' if tables > 1 else ''}")
        if charts:
            extras.append(f"{charts} chart{'s' if charts > 1 else ''}")
        if extras:
            summary += f" It includes {' and '.join(extras)}."

        return summary


WORKBOOK_SUMMARISER = WorkbookSummariser()
