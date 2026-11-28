"""
Chart Manager for Microsoft Excel Assistant.
Creates and configures Excel charts: column, bar, line, pie, and area charts
with automated range detection, series labeling, and titles.
"""

from __future__ import annotations

import logging
import re
from typing import Optional, Tuple

from .excel_controller import ExcelController

logger = logging.getLogger(__name__)


class ChartManager:
    """Manages Excel chart creation and customization."""

    def __init__(self, controller: Optional[ExcelController] = None):
        self.controller = controller

    def _get_controller(self, ec: Optional[ExcelController] = None) -> ExcelController:
        return ec or self.controller or ExcelController()

    def create_chart(self, chart_type: str = "column", data_range: Optional[str] = None,
                     title: Optional[str] = None, ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Create a chart with the given parameters."""
        c = self._get_controller(ec)
        # Normalize chart type
        ct = chart_type.lower()
        if "pie" in ct:
            norm_type = "pie"
        elif "line" in ct:
            norm_type = "line"
        elif "bar" in ct:
            norm_type = "bar"
        elif "area" in ct:
            norm_type = "area"
        elif "scatter" in ct:
            norm_type = "scatter"
        else:
            norm_type = "column"

        chart_title = title or f"{norm_type.title()} Chart"
        return c.add_chart(chart_type=norm_type, data_range=data_range, title=chart_title)

    def interpret_chart_command(self, text: str) -> Tuple[str, Optional[str], Optional[str]]:
        """
        Parse spoken chart instructions into (chart_type, data_range, title).
        E.g. 'create a pie chart for A1:B10 titled Sales Distribution'
        """
        clean = text.strip()
        chart_type = "column"
        for t in ("pie", "line", "bar", "column", "area", "scatter"):
            if t in clean.lower():
                chart_type = t
                break

        m_range = re.search(r"\b(?:for|using|from|range)\s+([A-Z]{1,3}\d+\s*:\s*[A-Z]{1,3}\d+)\b", clean, re.I)
        data_range = m_range.group(1).replace(" ", "").upper() if m_range else None

        m_title = re.search(r"\b(?:titled|named|title|called)\s+[\"']?([^\"'\n]+)[\"']?", clean, re.I)
        title = m_title.group(1).strip() if m_title else None

        return chart_type, data_range, title


CHART_MANAGER = ChartManager()
