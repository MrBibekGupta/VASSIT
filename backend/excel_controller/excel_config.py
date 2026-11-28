"""
Excel Controller Configuration & Constants.
Defines paths, COM values, supported formats, chart types, styles, and service identifiers.
"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path

SERVICE_EXCEL = "microsoft_excel"
SERVICE_EXCEL_SHORT = "Excel"
SERVICE_EXCEL_NAME = "Microsoft Excel Assistant"

# Workspace directory
WORKSPACE_DIR = Path(__file__).resolve().parent.parent.parent

# Safe writable directory helper with fallback for restricted sandboxes
def _get_writable_dir(candidate: Path, fallback_name: str) -> Path:
    try:
        candidate.mkdir(parents=True, exist_ok=True)
        test_file = candidate / f".perm_test_{int(time.time() * 1000)}"
        with open(test_file, "w") as f:
            f.write("ok")
        test_file.unlink(missing_ok=True)
        return candidate
    except Exception:
        fallback = WORKSPACE_DIR / fallback_name
        try:
            fallback.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        return fallback

DOCUMENTS_DIR = _get_writable_dir(Path.home() / "Documents", "documents")
DESKTOP_DIR = _get_writable_dir(Path.home() / "Desktop", "desktop")
DOWNLOADS_DIR = _get_writable_dir(Path.home() / "Downloads", "downloads")

STANDARD_SEARCH_DIRS = [DOCUMENTS_DIR, DESKTOP_DIR, DOWNLOADS_DIR]

# Recovery & Autosave storage inside workspace
RECOVERY_DIR = WORKSPACE_DIR / "excel_recovery"
try:
    RECOVERY_DIR.mkdir(parents=True, exist_ok=True)
except Exception:
    pass

# Windows invalid characters for file names: <>:"/\|?* and control characters
INVALID_FILENAME_CHARS = r'[<>:"/\\|?*\x00-\x1f]'

# Excel COM File Formats
XL_OPEN_XML_WORKBOOK = 51           # .xlsx
XL_CSV = 6                          # .csv
XL_WORKBOOK_MACRO_ENABLED = 52     # .xlsm

# Excel Chart Types
XL_COLUMN_CLUSTERED = 51            # Clustered Column
XL_LINE = 4                         # Line chart
XL_PIE = 5                          # Pie chart
XL_BAR_CLUSTERED = 57               # Clustered Bar
XL_AREA = 1                         # Area chart
XL_XY_SCATTER = -4102               # Scatter chart

CHART_TYPE_MAP = {
    "column": XL_COLUMN_CLUSTERED,
    "bar": XL_BAR_CLUSTERED,
    "line": XL_LINE,
    "pie": XL_PIE,
    "area": XL_AREA,
    "scatter": XL_XY_SCATTER,
}

# Excel Alignment & Borders
XL_HALIGN_LEFT = -4131
XL_HALIGN_CENTER = -4108
XL_HALIGN_RIGHT = -4152

XL_CONTINUOUS = 1
XL_THIN = 2
XL_MEDIUM = -4138
XL_EDGE_BOTTOM = 9

# Excel Sorting Constants
XL_ASCENDING = 1
XL_DESCENDING = 2
XL_SORT_COLUMNS = 1
XL_SORT_ROWS = 2

# Number Formats
FMT_CURRENCY = "$#,##0.00"
FMT_PERCENT = "0.00%"
FMT_DATE = "YYYY-MM-DD"
FMT_TEXT = "@"
FMT_INTEGER = "#,##0"
FMT_DECIMAL = "#,##0.00"

# Table Styles
TABLE_STYLE_LIGHT = "TableStyleLight1"
TABLE_STYLE_MEDIUM = "TableStyleMedium9"
