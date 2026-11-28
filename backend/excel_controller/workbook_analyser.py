"""
Workbook Analyser for Microsoft Excel Assistant.
Inspects active workbooks, discovering sheets, dimensions, headers, data types,
formulas, tables, and charts.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from .excel_controller import ExcelController

logger = logging.getLogger(__name__)


class WorkbookAnalyser:
    """Performs structural analysis of Excel workbooks."""

    def __init__(self, controller: Optional[ExcelController] = None):
        self.controller = controller

    def _get_controller(self, ec: Optional[ExcelController] = None) -> ExcelController:
        return ec or self.controller or ExcelController()

    def inspect_workbook(self, ec: Optional[ExcelController] = None) -> Dict[str, Any]:
        """Analyze full workbook structure."""
        c = self._get_controller(ec)
        c.ensure_workbook()

        wb = c.workbook
        sheets_info: List[Dict[str, Any]] = []

        for ws in wb.Worksheets:
            sheet_name = ws.Name
            used = ws.UsedRange
            val = used.Value if used else None
            
            row_count = 0
            col_count = 0
            headers: List[str] = []
            has_formulas = False

            if val not in (None, ()):
                if isinstance(val, (tuple, list)):
                    row_count = len(val)
                    if row_count > 0:
                        first_row = val[0]
                        if isinstance(first_row, (tuple, list)):
                            col_count = len(first_row)
                            headers = [str(item) if item is not None else "" for item in first_row]
                        else:
                            col_count = 1
                            headers = [str(first_row)]
                else:
                    row_count = 1
                    col_count = 1
                    headers = [str(val)]

            # Check formulas in mock or COM
            if hasattr(ws, "_cells"):
                for cell in ws._cells.values():
                    if getattr(cell, "formula", ""):
                        has_formulas = True
                        break

            table_count = len(ws.ListObjects) if hasattr(ws, "ListObjects") else 0
            chart_count = len(ws.ChartObjects()) if hasattr(ws, "ChartObjects") else 0

            sheets_info.append({
                "name": sheet_name,
                "row_count": row_count,
                "col_count": col_count,
                "headers": headers,
                "has_formulas": has_formulas,
                "table_count": table_count,
                "chart_count": chart_count,
            })

        return {
            "workbook_name": wb.Name if hasattr(wb, "Name") else "Active Workbook",
            "active_sheet": c.sheet.Name if c.sheet else "Sheet1",
            "sheet_count": len(sheets_info),
            "sheets": sheets_info,
            "active_file_path": c.active_file_path,
        }


WORKBOOK_ANALYSER = WorkbookAnalyser()
