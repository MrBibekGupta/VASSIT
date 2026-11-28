"""
Data Analysis Manager for Microsoft Excel Assistant.
Performs quantitative analysis on spreadsheet data: totals, averages, min/max,
row/column counts, missing values, and natural language question answering.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from .excel_controller import ExcelController

logger = logging.getLogger(__name__)


class DataAnalysisManager:
    """Extracts summary insights and answers quantitative questions from spreadsheet data."""

    def __init__(self, controller: Optional[ExcelController] = None):
        self.controller = controller

    def _get_controller(self, ec: Optional[ExcelController] = None) -> ExcelController:
        return ec or self.controller or ExcelController()

    def analyze_sheet(self, ec: Optional[ExcelController] = None) -> Dict[str, Any]:
        """Extract comprehensive statistics for active worksheet."""
        c = self._get_controller(ec)
        c.ensure_workbook()
        used = c.sheet.UsedRange
        data = used.Value if used else None

        if not data:
            return {"empty": True, "rows": 0, "columns": 0}

        # Normalize 2D data
        matrix: List[List[Any]] = []
        if isinstance(data, (tuple, list)):
            for row in data:
                if isinstance(row, (tuple, list)):
                    matrix.append(list(row))
                else:
                    matrix.append([row])
        else:
            matrix = [[data]]

        if not matrix:
            return {"empty": True, "rows": 0, "columns": 0}

        total_rows = len(matrix)
        total_cols = len(matrix[0]) if total_rows > 0 else 0

        # Assume row 0 may be headers if strings
        headers = [str(col).strip() if col is not None else f"Col{i+1}" for i, col in enumerate(matrix[0])]
        data_rows = matrix[1:] if total_rows > 1 else []

        # Column stats
        col_stats: Dict[str, Dict[str, Any]] = {}
        for c_idx, header in enumerate(headers):
            numeric_vals = []
            text_vals = []
            empty_count = 0
            for r in data_rows:
                val = r[c_idx] if c_idx < len(r) else None
                if val is None or val == "":
                    empty_count += 1
                else:
                    try:
                        numeric_vals.append(float(val))
                    except (ValueError, TypeError):
                        text_vals.append(str(val))

            col_stats[header] = {
                "numeric_count": len(numeric_vals),
                "text_count": len(text_vals),
                "empty_count": empty_count,
                "sum": sum(numeric_vals) if numeric_vals else None,
                "average": (sum(numeric_vals) / len(numeric_vals)) if numeric_vals else None,
                "min": min(numeric_vals) if numeric_vals else None,
                "max": max(numeric_vals) if numeric_vals else None,
            }

        return {
            "empty": False,
            "total_rows": total_rows,
            "data_rows_count": len(data_rows),
            "total_cols": total_cols,
            "headers": headers,
            "column_stats": col_stats,
        }

    def answer_question(self, question: str, ec: Optional[ExcelController] = None) -> str:
        """Answer natural language queries about the spreadsheet data."""
        stats = self.analyze_sheet(ec)
        if stats.get("empty"):
            return "The active worksheet is currently empty."

        q = question.lower()
        col_stats = stats.get("column_stats", {})

        # Total rows / count
        if "how many rows" in q or "number of rows" in q or "row count" in q:
            return f"There are {stats.get('data_rows_count')} data rows (plus 1 header row) in this sheet."

        if "how many columns" in q or "column count" in q:
            headers_str = ", ".join(stats.get("headers", []))
            return f"There are {stats.get('total_cols')} columns: {headers_str}."

        # Highest / maximum
        if "highest" in q or "maximum" in q or "max" in q or "greatest" in q:
            for header, s in col_stats.items():
                if header.lower() in q or len(col_stats) == 1 or s.get("max") is not None:
                    if s.get("max") is not None:
                        return f"The maximum {header} is {s['max']}."

        # Lowest / minimum
        if "lowest" in q or "minimum" in q or "min" in q or "least" in q:
            for header, s in col_stats.items():
                if header.lower() in q or len(col_stats) == 1 or s.get("min") is not None:
                    if s.get("min") is not None:
                        return f"The minimum {header} is {s['min']}."

        # Total / sum
        if "total" in q or "sum" in q or "overall" in q:
            for header, s in col_stats.items():
                if header.lower() in q or len(col_stats) == 1:
                    if s.get("sum") is not None:
                        return f"The total {header} is {s['sum']}."

        # Average / mean
        if "average" in q or "mean" in q:
            for header, s in col_stats.items():
                if header.lower() in q or len(col_stats) == 1:
                    if s.get("average") is not None:
                        return f"The average {header} is {s['average']:.2f}."

        # Generic summary
        h_list = stats.get("headers", [])
        return f"This sheet has {stats.get('data_rows_count')} rows across columns: {', '.join(h_list)}."


DATA_ANALYSIS_MANAGER = DataAnalysisManager()
