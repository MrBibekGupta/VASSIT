"""
Table Manager for Microsoft Excel Assistant.
Creates and manages official Excel ListObject tables with automatic headers,
table styles, and range bounds.
"""

from __future__ import annotations

import logging
from typing import List, Optional, Tuple

from .excel_config import TABLE_STYLE_MEDIUM
from .excel_controller import ExcelController

logger = logging.getLogger(__name__)


class TableManager:
    """Manages Excel ListObject tables."""

    def __init__(self, controller: Optional[ExcelController] = None):
        self.controller = controller

    def _get_controller(self, ec: Optional[ExcelController] = None) -> ExcelController:
        return ec or self.controller or ExcelController()

    def create_table(self, range_ref: Optional[str] = None, table_name: Optional[str] = None,
                     style: str = TABLE_STYLE_MEDIUM, ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Convert a range or the used data range into an Excel table."""
        c = self._get_controller(ec)
        return c.create_table(range_ref=range_ref, table_name=table_name, style_name=style)

    def list_tables(self, ec: Optional[ExcelController] = None) -> List[str]:
        """List all tables in active worksheet."""
        c = self._get_controller(ec)
        c.ensure_workbook()
        try:
            return [tbl.Name for tbl in c.sheet.ListObjects]
        except Exception:
            return []


TABLE_MANAGER = TableManager()
