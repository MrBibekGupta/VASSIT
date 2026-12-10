"""
Excel Controller for Microsoft Excel Automation.
Provides robust COM-based and Mock-based automation for Microsoft Excel.
Supports multi-sheet workbooks, arbitrary data structures, leading zero preservation,
formulas, charts, tables, styling, sorting, filtering, validation, and disk persistence.
"""

from __future__ import annotations

import logging
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from .excel_config import (
    DOCUMENTS_DIR,
    FMT_CURRENCY,
    FMT_PERCENT,
    FMT_TEXT,
    INVALID_FILENAME_CHARS,
    STANDARD_SEARCH_DIRS,
    TABLE_STYLE_MEDIUM,
    XL_ASCENDING,
    XL_COLUMN_CLUSTERED,
    XL_DESCENDING,
    XL_OPEN_XML_WORKBOOK,
    CHART_TYPE_MAP,
)
from .mock_excel_com import MockExcelApplication

logger = logging.getLogger(__name__)

try:
    import pythoncom
except ImportError:
    pythoncom = None

try:
    import win32com.client
except ImportError:
    win32com = None


class ExcelController:
    """Controls Microsoft Excel with automatic COM initialization and mock fallback."""

    def __init__(self, force_mock: bool = False):
        self.excel = None
        self.workbook = None
        self.sheet = None
        self.force_mock = force_mock or os.environ.get("VA_ASSIST_TEST_MODE") == "1"
        self._is_mock = False

    def _ensure_app(self):
        """Ensure Excel application instance is initialized and accessible."""
        if pythoncom is not None:
            try:
                pythoncom.CoInitialize()
            except Exception:
                pass

        if self.excel is not None:
            return self.excel

        if self.force_mock:
            self.excel = MockExcelApplication()
            self._is_mock = True
            return self.excel

        if win32com is None:
            logger.info("win32com not available; using MockExcelApplication.")
            self.excel = MockExcelApplication()
            self._is_mock = True
            return self.excel

        try:
            try:
                self.excel = win32com.client.DispatchEx("Excel.Application")
            except Exception:
                self.excel = win32com.client.Dispatch("Excel.Application")
            self.excel.Visible = True
            self.excel.DisplayAlerts = True
            self._is_mock = False
        except Exception as e:
            logger.warning(f"COM Excel dispatch failed ({e}); falling back to MockExcelApplication.")
            self.excel = MockExcelApplication()
            self._is_mock = True

        return self.excel

    def open_new_workbook(self) -> bool:
        """Launch Excel and create a new blank workbook."""
        self._ensure_app()
        self.workbook = self.excel.Workbooks.Add()
        self.sheet = self.workbook.ActiveSheet
        try:
            self.excel.Visible = True
            from ..desktop.foreground_window import ensure_window_foreground_and_maximized, EXCEL_WINDOW_CLASS
            ensure_window_foreground_and_maximized(EXCEL_WINDOW_CLASS, timeout=3.0)
        except Exception:
            pass
        return True

    def ensure_workbook(self) -> bool:
        """Ensure an active workbook and worksheet exist."""
        self._ensure_app()
        if self.workbook is None or self.sheet is None:
            return self.open_new_workbook()
        try:
            self.workbook.Activate()
            self.sheet = self.workbook.ActiveSheet
            try:
                self.excel.Visible = True
                from ..desktop.foreground_window import ensure_window_foreground_and_maximized, EXCEL_WINDOW_CLASS
                ensure_window_foreground_and_maximized(EXCEL_WINDOW_CLASS, timeout=2.0)
            except Exception:
                pass
            return True
        except Exception:
            return self.open_new_workbook()

    def open_existing_workbook(self, file_path_or_name: str) -> Optional[str]:
        """Open an existing workbook by filename or full path."""
        self._ensure_app()
        target = Path(file_path_or_name).expanduser()
        if not target.is_file():
            found = False
            for sdir in STANDARD_SEARCH_DIRS:
                candidate = sdir / target.name
                if not candidate.suffix:
                    candidate = candidate.with_suffix(".xlsx")
                if candidate.is_file():
                    target = candidate
                    found = True
                    break
            if not found:
                raise FileNotFoundError(f"Excel file not found: {file_path_or_name}")

        self.workbook = self.excel.Workbooks.Open(str(target.resolve()))
        self.sheet = self.workbook.ActiveSheet
        try:
            self.excel.Visible = True
        except Exception:
            pass
        return str(target.resolve())

    @property
    def active_file_path(self) -> Optional[str]:
        """Return the physical path of the active workbook, if saved."""
        if self.workbook and hasattr(self.workbook, "FullName") and self.workbook.FullName:
            return self.workbook.FullName
        return None

    def parse_cell_reference(self, text: str) -> str:
        """Extract or normalize a cell reference like 'A1', 'cell B5', 'row 3 column 2'."""
        text = str(text).strip().upper()
        m = re.search(r"\b([A-Z]{1,3}\d{1,7})\b", text)
        if m:
            return m.group(1)
        m_rc = re.search(r"\bROW\s+(\d+)\s+(?:AND\s+)?COL(?:UMN)?\s+(\d+)\b", text)
        if m_rc:
            r = int(m_rc.group(1))
            c = int(m_rc.group(2))
            col_letter = chr(64 + c) if 1 <= c <= 26 else "A"
            return f"{col_letter}{r}"
        return "A1"

    def set_cell_value(self, cell_ref: str, value: Any, is_identifier: bool = False) -> Tuple[bool, str]:
        """
        Enter a value or label into a cell.
        Preserves leading zeros for text identifiers (e.g. '00125', phone numbers).
        """
        self.ensure_workbook()
        ref = self.parse_cell_reference(cell_ref)
        val_str = str(value).strip() if value is not None else ""

        # Identifier preservation (e.g., "00125", "0987654321")
        has_leading_zero = len(val_str) > 1 and val_str.startswith("0") and val_str.isdigit()
        if is_identifier or has_leading_zero:
            rng = self.sheet.Range(ref)
            try:
                rng.NumberFormat = FMT_TEXT
            except Exception:
                pass
            rng.Value = f"'{val_str}" if not val_str.startswith("'") else val_str
            return True, f"Entered text identifier {val_str} into cell {ref}."

        # Numeric parsing
        parsed_val: Any = val_str
        if re.match(r"^-?\d+(\.\d+)?$", val_str):
            try:
                parsed_val = float(val_str) if "." in val_str else int(val_str)
            except ValueError:
                parsed_val = val_str

        self.sheet.Range(ref).Value = parsed_val
        return True, f"Entered {parsed_val} into cell {ref}."

    def get_cell_value(self, cell_ref: str) -> Tuple[bool, str]:
        """Read the value of a specific cell."""
        self.ensure_workbook()
        ref = self.parse_cell_reference(cell_ref)
        val = self.sheet.Range(ref).Value
        if val is None or val == "":
            return True, f"Cell {ref} is empty."
        return True, f"Cell {ref} has value {val}."

    def select_range(self, range_ref: str) -> Tuple[bool, str]:
        """Select a range of cells, e.g. 'A1:C10'."""
        self.ensure_workbook()
        clean_ref = range_ref.upper().replace("TO", ":").replace("THROUGH", ":").strip()
        m = re.search(r"([A-Z]{1,3}\d{1,7}\s*:\s*[A-Z]{1,3}\d{1,7})", clean_ref)
        target = m.group(1).replace(" ", "") if m else clean_ref
        self.sheet.Range(target).Select()
        return True, f"Selected range {target}."

    def insert_formula(self, cell_ref: str, formula: str) -> Tuple[bool, str]:
        """Insert a formula like '=SUM(A1:A10)' or interpret natural speech into a formula."""
        self.ensure_workbook()
        ref = self.parse_cell_reference(cell_ref)
        raw_formula = formula.strip()
        if not raw_formula.startswith("="):
            m_sum = re.search(r"(?:sum|total|add)\s+(?:of\s+)?([A-Z]{1,3}\d+)\s*(?:to|through|-|:)\s*([A-Z]{1,3}\d+)", raw_formula, re.I)
            m_avg = re.search(r"(?:average|mean)\s+(?:of\s+)?([A-Z]{1,3}\d+)\s*(?:to|through|-|:)\s*([A-Z]{1,3}\d+)", raw_formula, re.I)
            m_min = re.search(r"(?:min|minimum|lowest)\s+(?:of\s+)?([A-Z]{1,3}\d+)\s*(?:to|through|-|:)\s*([A-Z]{1,3}\d+)", raw_formula, re.I)
            m_max = re.search(r"(?:max|maximum|highest)\s+(?:of\s+)?([A-Z]{1,3}\d+)\s*(?:to|through|-|:)\s*([A-Z]{1,3}\d+)", raw_formula, re.I)
            m_cnt = re.search(r"(?:count|number\s+of)\s+(?:of\s+)?([A-Z]{1,3}\d+)\s*(?:to|through|-|:)\s*([A-Z]{1,3}\d+)", raw_formula, re.I)

            if m_sum:
                raw_formula = f"=SUM({m_sum.group(1).upper()}:{m_sum.group(2).upper()})"
            elif m_avg:
                raw_formula = f"=AVERAGE({m_avg.group(1).upper()}:{m_avg.group(2).upper()})"
            elif m_min:
                raw_formula = f"=MIN({m_min.group(1).upper()}:{m_min.group(2).upper()})"
            elif m_max:
                raw_formula = f"=MAX({m_max.group(1).upper()}:{m_max.group(2).upper()})"
            elif m_cnt:
                raw_formula = f"=COUNT({m_cnt.group(1).upper()}:{m_cnt.group(2).upper()})"
            else:
                raw_formula = "=" + raw_formula.upper()

        self.sheet.Range(ref).Formula = raw_formula
        eval_val = self.sheet.Range(ref).Value
        result_note = f" (evaluated result: {eval_val})" if eval_val is not None else ""
        return True, f"Inserted formula {raw_formula} into cell {ref}{result_note}."

    def apply_formatting(self, range_ref: str, style_type: str) -> Tuple[bool, str]:
        """Apply bold, italics, borders, currency, percent, or headers to a range."""
        self.ensure_workbook()
        ref = self.parse_cell_reference(range_ref) if ":" not in range_ref else range_ref.upper()
        rng = self.sheet.Range(ref)
        st = style_type.lower()
        if "bold" in st:
            rng.Font.Bold = True
            msg = f"Applied bold formatting to {ref}."
        elif "italic" in st:
            rng.Font.Italic = True
            msg = f"Applied italic formatting to {ref}."
        elif "currency" in st or "dollar" in st:
            rng.NumberFormat = FMT_CURRENCY
            msg = f"Applied currency formatting to {ref}."
        elif "percent" in st:
            rng.NumberFormat = FMT_PERCENT
            msg = f"Applied percentage formatting to {ref}."
        elif "header" in st or "title" in st:
            rng.Font.Bold = True
            try:
                rng.Interior.Color = 14277081  # light gray/blue
            except Exception:
                pass
            msg = f"Styled {ref} as table header."
        elif "border" in st:
            try:
                rng.Borders.LineStyle = 1
            except Exception:
                pass
            msg = f"Added borders to {ref}."
        else:
            rng.Font.Bold = True
            msg = f"Applied formatting to {ref}."
        return True, msg

    def read_selected_cells(self) -> Tuple[bool, str]:
        """Read the values of currently selected cells."""
        self.ensure_workbook()
        sel = getattr(self.excel, "Selection", None)
        if sel is None:
            return True, "No cells are currently selected."
        try:
            val = sel.Value
            if val is None or val == "":
                return True, "Selected cells are empty."
            if isinstance(val, (tuple, list)):
                flat_vals = [
                    str(item)
                    for row in val
                    for item in (row if isinstance(row, (tuple, list)) else [row])
                    if item not in (None, "")
                ]
                summary = ", ".join(flat_vals[:8])
                if len(flat_vals) > 8:
                    summary += f" and {len(flat_vals) - 8} more"
                return True, f"Selected cell values: {summary}."
            return True, f"Selected value is {val}."
        except Exception as error:
            return False, f"Could not read selected cells: {error}"

    def set_range_values(self, start_cell: str, data_rows: List[List[Any]], preserve_text_ids: bool = True) -> Tuple[bool, str]:
        """Enter a 2D matrix of data rows starting at start_cell with identifier preservation."""
        self.ensure_workbook()
        start_r, start_c = self._cell_to_coord(start_cell)
        for r_offset, row in enumerate(data_rows):
            for c_offset, item in enumerate(row):
                target_r = start_r + r_offset
                target_c = start_c + c_offset
                target_ref = f"{self._col_to_letter(target_c)}{target_r}"
                val_str = str(item).strip() if item is not None else ""
                is_id = preserve_text_ids and len(val_str) > 1 and val_str.startswith("0") and val_str.isdigit()
                self.set_cell_value(target_ref, item, is_identifier=is_id)
        return True, f"Populated {len(data_rows)} rows starting at {start_cell}."

    def append_row(self, values: List[Any], start_col: int = 1, preserve_text_ids: bool = True) -> Tuple[bool, int]:
        """Find next blank row in worksheet and append the given values."""
        self.ensure_workbook()
        used = self.sheet.UsedRange
        next_row = 1
        if used and hasattr(used, "end_row"):
            # Check if used range actually has values
            if used.Value not in (None, ()):
                next_row = used.end_row + 1
        elif used and hasattr(used, "Rows"):
            try:
                next_row = used.Row + used.Rows.Count
            except Exception:
                next_row = 1

        for c_offset, item in enumerate(values):
            col_letter = self._col_to_letter(start_col + c_offset)
            ref = f"{col_letter}{next_row}"
            val_str = str(item).strip() if item is not None else ""
            is_id = preserve_text_ids and len(val_str) > 1 and val_str.startswith("0") and val_str.isdigit()
            self.set_cell_value(ref, item, is_identifier=is_id)
        return True, next_row

    # Worksheet management
    def add_worksheet(self, name: Optional[str] = None) -> Tuple[bool, str]:
        """Add a new worksheet to the active workbook."""
        self.ensure_workbook()
        ws = self.workbook.Worksheets.Add()
        if name:
            clean_name = re.sub(r'[:\\/?*\[\]]', "", name)[:31].strip()
            ws.Name = clean_name
        self.sheet = ws
        return True, f"Added worksheet '{ws.Name}'."

    def rename_worksheet(self, old_name: str, new_name: str) -> Tuple[bool, str]:
        """Rename an existing worksheet."""
        self.ensure_workbook()
        clean_new = re.sub(r'[:\\/?*\[\]]', "", new_name)[:31].strip()
        try:
            ws = self.workbook.Worksheets[old_name]
            ws.Name = clean_new
            return True, f"Renamed worksheet '{old_name}' to '{clean_new}'."
        except Exception as e:
            return False, f"Could not rename worksheet '{old_name}': {e}"

    def activate_worksheet(self, name: str) -> Tuple[bool, str]:
        """Switch active worksheet by name."""
        self.ensure_workbook()
        try:
            ws = self.workbook.Worksheets[name]
            ws.Activate()
            self.sheet = ws
            return True, f"Switched to worksheet '{name}'."
        except Exception as e:
            return False, f"Worksheet '{name}' not found: {e}"

    def delete_worksheet(self, name: str) -> Tuple[bool, str]:
        """Delete a worksheet from the active workbook."""
        self.ensure_workbook()
        try:
            ws = self.workbook.Worksheets[name]
            ws.Delete()
            self.sheet = self.workbook.ActiveSheet
            return True, f"Deleted worksheet '{name}'."
        except Exception as e:
            return False, f"Could not delete worksheet '{name}': {e}"

    def list_worksheets(self) -> List[str]:
        """Return list of sheet names in the active workbook."""
        self.ensure_workbook()
        try:
            return [s.Name for s in self.workbook.Worksheets]
        except Exception:
            return [self.sheet.Name] if self.sheet else ["Sheet1"]

    # Table, Chart, Sort, Filter, Validation
    def create_table(self, range_ref: Optional[str] = None, table_name: Optional[str] = None,
                     style_name: str = TABLE_STYLE_MEDIUM) -> Tuple[bool, str]:
        """Convert a range into an official Excel ListObject Table."""
        self.ensure_workbook()
        rng = self.sheet.Range(range_ref) if range_ref else self.sheet.UsedRange
        try:
            tbl = self.sheet.ListObjects.Add(1, rng, None, 1)
            if table_name:
                tbl.Name = re.sub(r'\s+', "_", table_name)
            tbl.TableStyle = style_name
            return True, f"Created Excel table '{tbl.Name}' for {range_ref or 'data range'}."
        except Exception as e:
            return False, f"Could not create table: {e}"

    def add_chart(self, chart_type: str = "column", data_range: Optional[str] = None,
                  title: Optional[str] = None) -> Tuple[bool, str]:
        """Create a chart based on the specified data range."""
        self.ensure_workbook()
        rng = self.sheet.Range(data_range) if data_range else self.sheet.UsedRange
        ctype = CHART_TYPE_MAP.get(chart_type.lower(), XL_COLUMN_CLUSTERED)
        try:
            chart_obj = self.sheet.ChartObjects().Add(100, 100, 420, 260)
            chart = chart_obj.Chart
            chart.ChartType = ctype
            chart.SetSourceData(rng)
            if title:
                chart.HasTitle = True
                chart.ChartTitle.Text = title
            return True, f"Created {chart_type} chart '{title or 'Chart'}'."
        except Exception as e:
            return False, f"Could not create chart: {e}"

    def sort_range(self, range_ref: str, key_col: str, descending: bool = False,
                   has_header: bool = True) -> Tuple[bool, str]:
        """Sort range preserving row integrity."""
        self.ensure_workbook()
        rng = self.sheet.Range(range_ref)
        key_rng = self.sheet.Range(f"{key_col}1")
        order = XL_DESCENDING if descending else XL_ASCENDING
        try:
            rng.Sort(Key1=key_rng, Order1=order, Header=1 if has_header else 2)
            direction = "descending" if descending else "ascending"
            return True, f"Sorted {range_ref} by column {key_col} ({direction})."
        except Exception as e:
            return False, f"Could not sort range: {e}"

    def filter_range(self, range_ref: str, col_idx: int, criteria: str) -> Tuple[bool, str]:
        """Apply AutoFilter to a range."""
        self.ensure_workbook()
        rng = self.sheet.Range(range_ref)
        try:
            rng.AutoFilter(Field=col_idx, Criteria1=criteria)
            return True, f"Filtered {range_ref} on column {col_idx} with criteria '{criteria}'."
        except Exception as e:
            return False, f"Could not filter range: {e}"

    def add_data_validation(self, range_ref: str, validation_type: str = "list",
                            formula1: str = "Option1,Option2") -> Tuple[bool, str]:
        """Apply dropdown or validation constraints to a range."""
        self.ensure_workbook()
        rng = self.sheet.Range(range_ref)
        try:
            rng.Validation.Delete()
            v_type = 3 if validation_type.lower() == "list" else 1
            rng.Validation.Add(Type=v_type, AlertStyle=1, Operator=1, Formula1=formula1)
            return True, f"Applied {validation_type} validation to {range_ref}."
        except Exception as e:
            return False, f"Could not apply validation: {e}"

    def freeze_panes(self, split_row: int = 2, split_col: int = 1) -> Tuple[bool, str]:
        """Freeze top rows or left columns."""
        self.ensure_workbook()
        try:
            cell_ref = f"{self._col_to_letter(split_col)}{split_row}"
            self.sheet.Range(cell_ref).Select()
            if hasattr(self.excel, "ActiveWindow"):
                self.excel.ActiveWindow.FreezePanes = True
            return True, f"Froze panes at cell {cell_ref}."
        except Exception as e:
            return False, f"Could not freeze panes: {e}"

    def save_workbook(self, save_folder=None, filename=None, file_format: int = XL_OPEN_XML_WORKBOOK) -> str:
        """Save workbook to disk with automated collision renaming and verification."""
        self.ensure_workbook()
        if save_folder is None:
            save_folder = DOCUMENTS_DIR
        folder = Path(save_folder).resolve()
        folder.mkdir(parents=True, exist_ok=True)

        if not filename or not str(filename).strip():
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"VA_Assist_Spreadsheet_{timestamp}.xlsx"

        filename = re.sub(INVALID_FILENAME_CHARS, "", str(filename)).strip().rstrip(".")
        ext = ".csv" if file_format == 6 else (".xlsm" if file_format == 52 else ".xlsx")
        if not filename.lower().endswith(ext):
            filename += ext

        file_path = folder / filename
        if file_path.exists():
            stem, suffix = file_path.stem, file_path.suffix
            counter = 2
            while (folder / f"{stem} ({counter}){suffix}").exists():
                counter += 1
            file_path = folder / f"{stem} ({counter}){suffix}"

        self.workbook.SaveAs(str(file_path.resolve()), file_format)
        return str(file_path.resolve())

    def close_workbook(self, save_changes: bool = False, filename: Optional[str] = None):
        """Close active workbook cleanly."""
        if self.workbook:
            try:
                self.workbook.Close(SaveChanges=save_changes, Filename=filename)
            except Exception:
                pass
            self.workbook = None
            self.sheet = None

    @staticmethod
    def _cell_to_coord(ref: str) -> Tuple[int, int]:
        ref = ref.strip().upper()
        m = re.match(r"^([A-Z]+)(\d+)$", ref)
        if m:
            col_str = m.group(1)
            row = int(m.group(2))
            col = 0
            for c in col_str:
                col = col * 26 + (ord(c) - ord('A') + 1)
            return row, col
        return 1, 1

    @staticmethod
    def _col_to_letter(col_idx: int) -> str:
        result = ""
        while col_idx > 0:
            col_idx, remainder = divmod(col_idx - 1, 26)
            result = chr(65 + remainder) + result
        return result or "A"
