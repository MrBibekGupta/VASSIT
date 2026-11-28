"""
High-Fidelity Mock for Microsoft Excel COM Automation.
Used for automated test suites where Excel COM access is sandboxed or Excel is not installed.
Simulates Excel.Application, Workbooks, Worksheets, Range, Cells, ListObjects (Tables),
Charts, Sort, Filter, Validation, and physical disk persistence (minimal OpenXML .xlsx and .csv).
"""

from __future__ import annotations

import csv
import io
import os
import re
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union


def create_minimal_xlsx_bytes(sheets_data: Dict[str, Dict[Tuple[int, int], Any]]) -> bytes:
    """Create genuine, minimal, readable .xlsx binary package bytes in memory."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        # [Content_Types].xml
        content_types = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
            '  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
            '  <Default Extension="xml" ContentType="application/xml"/>\n'
            '  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>\n'
        )
        sheet_idx = 1
        for _ in sheets_data:
            content_types += f'  <Override PartName="/xl/worksheets/sheet{sheet_idx}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>\n'
            sheet_idx += 1
        content_types += '</Types>'
        zf.writestr("[Content_Types].xml", content_types)

        # _rels/.rels
        rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
            '  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>\n'
            '</Relationships>'
        )
        zf.writestr("_rels/.rels", rels)

        # xl/_rels/workbook.xml.rels
        wb_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        )
        s_idx = 1
        for _ in sheets_data:
            wb_rels += f'  <Relationship Id="rId{s_idx}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{s_idx}.xml"/>\n'
            s_idx += 1
        wb_rels += '</Relationships>'
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)

        # xl/workbook.xml
        sheets_xml = ""
        s_idx = 1
        for sheet_name in sheets_data:
            escaped_name = sheet_name.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
            sheets_xml += f'    <sheet name="{escaped_name}" sheetId="{s_idx}" r:id="rId{s_idx}"/>\n'
            s_idx += 1

        wb_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">\n'
            '  <sheets>\n'
            f'{sheets_xml}'
            '  </sheets>\n'
            '</workbook>'
        )
        zf.writestr("xl/workbook.xml", wb_xml)

        # xl/worksheets/sheetN.xml
        s_idx = 1
        for sheet_name, cell_dict in sheets_data.items():
            # Group by row
            rows: Dict[int, List[Tuple[int, Any]]] = {}
            for (r, c), val in cell_dict.items():
                if r not in rows:
                    rows[r] = []
                rows[r].append((c, val))

            sheet_data_xml = ""
            for r in sorted(rows.keys()):
                row_cells_xml = ""
                for c, val in sorted(rows[r], key=lambda x: x[0]):
                    col_letter = _col_num_to_letter(c)
                    cell_ref = f"{col_letter}{r}"
                    val_str = str(val if val is not None else "")
                    escaped_val = val_str.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
                    if isinstance(val, (int, float)):
                        row_cells_xml += f'<c r="{cell_ref}"><v>{escaped_val}</v></c>'
                    else:
                        row_cells_xml += f'<c r="{cell_ref}" t="inlineStr"><is><t>{escaped_val}</t></is></c>'
                sheet_data_xml += f'<row r="{r}">{row_cells_xml}</row>'

            ws_xml = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">\n'
                f'  <sheetData>{sheet_data_xml}</sheetData>\n'
                '</worksheet>'
            )
            zf.writestr(f"xl/worksheets/sheet{s_idx}.xml", ws_xml)
            s_idx += 1

    return buf.getvalue()


def _col_num_to_letter(col_idx: int) -> str:
    """Convert 1-based column number to letter (1 -> A, 27 -> AA)."""
    result = ""
    while col_idx > 0:
        col_idx, remainder = divmod(col_idx - 1, 26)
        result = chr(65 + remainder) + result
    return result or "A"


def _col_letter_to_num(col_letter: str) -> int:
    """Convert column letter to 1-based number (A -> 1, AA -> 27)."""
    num = 0
    for char in col_letter.upper():
        num = num * 26 + (ord(char) - ord('A') + 1)
    return num


def parse_cell_coord(ref: str) -> Tuple[int, int]:
    """Parse 'A1' into (row=1, col=1)."""
    ref = ref.strip().upper()
    m = re.match(r"^([A-Z]+)(\d+)$", ref)
    if m:
        c = _col_letter_to_num(m.group(1))
        r = int(m.group(2))
        return r, c
    return 1, 1


class MockFont:
    def __init__(self):
        self.Bold: bool = False
        self.Italic: bool = False
        self.Underline: bool = False
        self.Size: int = 11
        self.Color: int = 0
        self.Name: str = "Calibri"


class MockInterior:
    def __init__(self):
        self.Color: Optional[int] = None
        self.Pattern: int = 1


class MockRangeFont:
    def __init__(self, rng: MockRange):
        self._rng = rng
        self._bold: bool = False
        self._italic: bool = False
        self._size: int = 11

    @property
    def Bold(self) -> bool:
        if self._rng.start_row == self._rng.end_row and self._rng.start_col == self._rng.end_col:
            cell = self._rng.worksheet._cells.get((self._rng.start_row, self._rng.start_col))
            if cell:
                return cell.font.Bold
        return self._bold

    @Bold.setter
    def Bold(self, val: bool):
        self._bold = bool(val)
        for r in range(self._rng.start_row, self._rng.end_row + 1):
            for c in range(self._rng.start_col, self._rng.end_col + 1):
                cell = self._rng.worksheet._get_or_create_cell(r, c)
                cell.font.Bold = bool(val)

    @property
    def Italic(self) -> bool:
        if self._rng.start_row == self._rng.end_row and self._rng.start_col == self._rng.end_col:
            cell = self._rng.worksheet._cells.get((self._rng.start_row, self._rng.start_col))
            if cell:
                return cell.font.Italic
        return self._italic

    @Italic.setter
    def Italic(self, val: bool):
        self._italic = bool(val)
        for r in range(self._rng.start_row, self._rng.end_row + 1):
            for c in range(self._rng.start_col, self._rng.end_col + 1):
                cell = self._rng.worksheet._get_or_create_cell(r, c)
                cell.font.Italic = bool(val)

    @property
    def Size(self) -> int:
        return self._size

    @Size.setter
    def Size(self, val: int):
        self._size = val
        for r in range(self._rng.start_row, self._rng.end_row + 1):
            for c in range(self._rng.start_col, self._rng.end_col + 1):
                cell = self._rng.worksheet._get_or_create_cell(r, c)
                cell.font.Size = val


class MockRangeInterior:
    def __init__(self, rng: MockRange):
        self._rng = rng
        self._color: Optional[int] = None

    @property
    def Color(self) -> Optional[int]:
        if self._rng.start_row == self._rng.end_row and self._rng.start_col == self._rng.end_col:
            cell = self._rng.worksheet._cells.get((self._rng.start_row, self._rng.start_col))
            if cell:
                return cell.interior.Color
        return self._color

    @Color.setter
    def Color(self, val: Optional[int]):
        self._color = val
        for r in range(self._rng.start_row, self._rng.end_row + 1):
            for c in range(self._rng.start_col, self._rng.end_col + 1):
                cell = self._rng.worksheet._get_or_create_cell(r, c)
                cell.interior.Color = val


class MockBorder:
    def __init__(self):
        self.LineStyle: int = 0
        self.Weight: int = 2
        self.Color: int = 0


class MockBorders:
    def __init__(self):
        self.LineStyle: int = 0
        self.Weight: int = 2
        self.Color: int = 0

    def __getitem__(self, idx: int) -> MockBorder:
        return MockBorder()


class MockValidation:
    def __init__(self):
        self.validation_type: Optional[int] = None
        self.alert_style: Optional[int] = None
        self.operator: Optional[int] = None
        self.formula1: str = ""
        self.formula2: str = ""
        self.error_title: str = ""
        self.error_message: str = ""
        self.input_title: str = ""
        self.input_message: str = ""

    def Delete(self):
        self.validation_type = None
        self.formula1 = ""

    def Add(self, Type: int, AlertStyle: int = 1, Operator: int = 1, Formula1: str = "", Formula2: str = ""):
        self.validation_type = Type
        self.alert_style = AlertStyle
        self.operator = Operator
        self.formula1 = Formula1
        self.formula2 = Formula2


class MockEntireColumn:
    def __init__(self, rng: MockRange):
        self._rng = rng

    def AutoFit(self):
        return True


class MockRange:
    def __init__(self, worksheet: MockWorksheet, start_row: int, start_col: int, end_row: int, end_col: int):
        self.worksheet = worksheet
        self.start_row = start_row
        self.start_col = start_col
        self.end_row = end_row
        self.end_col = end_col
        self.Font = MockRangeFont(self)
        self.Interior = MockRangeInterior(self)
        self.Borders = MockBorders()
        self.Validation = MockValidation()
        self._number_format: str = "General"

    @property
    def NumberFormat(self) -> str:
        if self.start_row == self.end_row and self.start_col == self.end_col:
            cell = self.worksheet._cells.get((self.start_row, self.start_col))
            if cell:
                return cell.number_format
        return self._number_format

    @NumberFormat.setter
    def NumberFormat(self, fmt: str):
        self._number_format = fmt
        for r in range(self.start_row, self.end_row + 1):
            for c in range(self.start_col, self.end_col + 1):
                cell = self.worksheet._get_or_create_cell(r, c)
                cell.number_format = fmt

    @property
    def EntireColumn(self) -> MockEntireColumn:
        return MockEntireColumn(self)

    @property
    def Row(self) -> int:
        return self.start_row

    @property
    def Column(self) -> int:
        return self.start_col

    @property
    def Rows(self):
        return self

    @property
    def Columns(self):
        return self

    @property
    def Count(self) -> int:
        return (self.end_row - self.start_row + 1) * (self.end_col - self.start_col + 1)

    def Select(self):
        if self.worksheet.workbook and self.worksheet.workbook.application:
            self.worksheet.workbook.application.Selection = self
        return self

    def Clear(self):
        for r in range(self.start_row, self.end_row + 1):
            for c in range(self.start_col, self.end_col + 1):
                self.worksheet._cells.pop((r, c), None)

    def ClearContents(self):
        self.Clear()

    def Delete(self, Shift: Optional[int] = None):
        """Delete rows or range."""
        num_rows = self.end_row - self.start_row + 1
        new_cells = {}
        for (r, c), cell in self.worksheet._cells.items():
            if r < self.start_row:
                new_cells[(r, c)] = cell
            elif r > self.end_row:
                new_cells[(r - num_rows, c)] = cell
        self.worksheet._cells = new_cells

    @property
    def Value(self) -> Any:
        if self.start_row == self.end_row and self.start_col == self.end_col:
            cell = self.worksheet._cells.get((self.start_row, self.start_col))
            return cell.value if cell else None
        
        # 2D tuple of values
        rows_data = []
        for r in range(self.start_row, self.end_row + 1):
            row_data = []
            for c in range(self.start_col, self.end_col + 1):
                cell = self.worksheet._cells.get((r, c))
                row_data.append(cell.value if cell else None)
            rows_data.append(tuple(row_data))
        return tuple(rows_data)

    @Value.setter
    def Value(self, val: Any):
        if self.start_row == self.end_row and self.start_col == self.end_col:
            cell = self.worksheet._get_or_create_cell(self.start_row, self.start_col)
            cell.value = val
        elif isinstance(val, (list, tuple)):
            # Setting a 2D or 1D list
            r_idx = self.start_row
            for row in val:
                if isinstance(row, (list, tuple)):
                    c_idx = self.start_col
                    for item in row:
                        cell = self.worksheet._get_or_create_cell(r_idx, c_idx)
                        cell.value = item
                        c_idx += 1
                else:
                    cell = self.worksheet._get_or_create_cell(r_idx, self.start_col)
                    cell.value = row
                r_idx += 1
        else:
            for r in range(self.start_row, self.end_row + 1):
                for c in range(self.start_col, self.end_col + 1):
                    cell = self.worksheet._get_or_create_cell(r, c)
                    cell.value = val

    @property
    def Formula(self) -> str:
        if self.start_row == self.end_row and self.start_col == self.end_col:
            cell = self.worksheet._cells.get((self.start_row, self.start_col))
            return cell.formula if cell else ""
        return ""

    @Formula.setter
    def Formula(self, formula_str: str):
        for r in range(self.start_row, self.end_row + 1):
            for c in range(self.start_col, self.end_col + 1):
                cell = self.worksheet._get_or_create_cell(r, c)
                cell.formula = formula_str
                # Basic mock formula evaluation
                evaluated_val = self.worksheet._evaluate_formula(formula_str)
                cell.value = evaluated_val

    @property
    def Text(self) -> str:
        v = self.Value
        return str(v) if v is not None else ""

    def Cells(self, row: int, col: int) -> MockRange:
        abs_row = self.start_row + row - 1
        abs_col = self.start_col + col - 1
        return self.worksheet.Range(f"{_col_num_to_letter(abs_col)}{abs_row}")

    def Sort(self, Key1: Any = None, Order1: int = 1, Header: int = 1, **kwargs):
        """
        Sort rows in range preserving full-row integrity.
        """
        key_col = self.start_col
        if isinstance(Key1, MockRange):
            key_col = Key1.start_col

        start_r = self.start_row + (1 if Header == 1 else 0)
        end_r = self.end_row

        rows_list = []
        for r in range(start_r, end_r + 1):
            row_cells = {c: self.worksheet._cells.get((r, c)) for c in range(self.start_col, self.end_col + 1)}
            key_cell = row_cells.get(key_col)
            key_val = key_cell.value if key_cell and key_cell.value is not None else ""
            rows_list.append((key_val, row_cells))

        reverse = (Order1 == 2)  # XL_DESCENDING = 2
        try:
            rows_list.sort(key=lambda x: (x[0] is None, x[0]), reverse=reverse)
        except TypeError:
            rows_list.sort(key=lambda x: str(x[0]), reverse=reverse)

        # Re-assign back to worksheet
        cur_r = start_r
        for _, row_cells in rows_list:
            for c, cell in row_cells.items():
                if cell is not None:
                    self.worksheet._cells[(cur_r, c)] = cell
                else:
                    self.worksheet._cells.pop((cur_r, c), None)
            cur_r += 1

    def AutoFilter(self, Field: int = 1, Criteria1: Any = None, **kwargs):
        # Record filter on worksheet
        self.worksheet._active_filter = {"field": Field, "criteria": Criteria1}


class MockCell:
    def __init__(self, row: int, col: int, value: Any = None):
        self.row = row
        self.col = col
        self.value = value
        self.formula: str = ""
        self.number_format: str = "General"
        self.font = MockFont()
        self.interior = MockInterior()


class MockListObject:
    def __init__(self, name: str, rng: MockRange):
        self.Name = name
        self.Range = rng
        self.TableStyle = "TableStyleMedium9"
        self.ShowHeaders = True

    @property
    def HeaderRowRange(self) -> MockRange:
        return self.Range.worksheet.Range(
            f"{_col_num_to_letter(self.Range.start_col)}{self.Range.start_row}:"
            f"{_col_num_to_letter(self.Range.end_col)}{self.Range.start_row}"
        )


class MockListObjects:
    def __init__(self, worksheet: MockWorksheet):
        self.worksheet = worksheet
        self._tables: List[MockListObject] = []

    def Add(self, SourceType: int = 1, Source: Any = None, TargetRange: Any = None,
            TableStyleName: str = "TableStyleMedium9") -> MockListObject:
        rng = Source if isinstance(Source, MockRange) else self.worksheet.UsedRange
        name = f"Table{len(self._tables) + 1}"
        tbl = MockListObject(name, rng)
        tbl.TableStyle = TableStyleName
        self._tables.append(tbl)
        return tbl

    def __len__(self) -> int:
        return len(self._tables)

    def __iter__(self):
        return iter(self._tables)

    def __getitem__(self, idx: Union[int, str]) -> MockListObject:
        if isinstance(idx, int):
            return self._tables[idx - 1]  # COM 1-based
        for t in self._tables:
            if t.Name.lower() == str(idx).lower():
                return t
        raise KeyError(idx)


class MockChartTitle:
    def __init__(self):
        self.Text: str = ""


class MockChart:
    def __init__(self):
        self.ChartType: int = 51  # Column clustered
        self.HasTitle: bool = False
        self.ChartTitle = MockChartTitle()
        self.source_range: Optional[MockRange] = None

    def SetSourceData(self, Source: MockRange, PlotBy: Optional[int] = None):
        self.source_range = Source


class MockChartObject:
    def __init__(self, chart: MockChart):
        self.Chart = chart
        self.Left: int = 100
        self.Top: int = 100
        self.Width: int = 400
        self.Height: int = 250


class MockChartObjects:
    def __init__(self, worksheet: MockWorksheet):
        self.worksheet = worksheet
        self._charts: List[MockChartObject] = []

    def Add(self, Left: int = 100, Top: int = 100, Width: int = 400, Height: int = 250) -> MockChartObject:
        co = MockChartObject(MockChart())
        co.Left = Left
        co.Top = Top
        co.Width = Width
        co.Height = Height
        self._charts.append(co)
        return co

    def __len__(self) -> int:
        return len(self._charts)

    def __iter__(self):
        return iter(self._charts)


class MockWorksheet:
    def __init__(self, name: str, workbook: Optional[MockWorkbook] = None):
        self.Name = name
        self.workbook = workbook
        self._cells: Dict[Tuple[int, int], MockCell] = {}
        self.ListObjects = MockListObjects(self)
        self._chart_objects = MockChartObjects(self)
        self._active_filter: Optional[Dict[str, Any]] = None

    def ChartObjects(self) -> MockChartObjects:
        return self._chart_objects

    def _get_or_create_cell(self, row: int, col: int) -> MockCell:
        if (row, col) not in self._cells:
            self._cells[(row, col)] = MockCell(row, col)
        return self._cells[(row, col)]

    def Cells(self, row: int, col: int) -> MockRange:
        return self.Range(f"{_col_num_to_letter(col)}{row}")

    def Range(self, cell_or_range: str) -> MockRange:
        cell_or_range = cell_or_range.strip().upper()
        if ":" in cell_or_range:
            parts = cell_or_range.split(":")
            r1, c1 = parse_cell_coord(parts[0])
            r2, c2 = parse_cell_coord(parts[1])
            return MockRange(self, min(r1, r2), min(c1, c2), max(r1, r2), max(c1, c2))
        else:
            r, c = parse_cell_coord(cell_or_range)
            return MockRange(self, r, c, r, c)

    @property
    def UsedRange(self) -> MockRange:
        if not self._cells:
            return MockRange(self, 1, 1, 1, 1)
        min_r = min(r for r, c in self._cells.keys())
        max_r = max(r for r, c in self._cells.keys())
        min_c = min(c for r, c in self._cells.keys())
        max_c = max(c for r, c in self._cells.keys())
        return MockRange(self, min_r, min_c, max_r, max_c)

    def Activate(self):
        if self.workbook:
            self.workbook.ActiveSheet = self

    def Delete(self):
        if self.workbook:
            self.workbook._remove_sheet(self)

    def Copy(self, Before: Optional[MockWorksheet] = None, After: Optional[MockWorksheet] = None):
        if not self.workbook:
            return
        new_name = f"{self.Name} (Copy)"
        new_sheet = self.workbook.Worksheets.Add(After=self)
        new_sheet.Name = new_name
        for (r, c), cell in self._cells.items():
            new_cell = new_sheet._get_or_create_cell(r, c)
            new_cell.value = cell.value
            new_cell.formula = cell.formula
            new_cell.number_format = cell.number_format

    def _evaluate_formula(self, formula_str: str) -> Any:
        """Simple evaluator for SUM, AVERAGE, MIN, MAX, COUNT, arithmetic."""
        clean = formula_str.strip()
        if clean.startswith("="):
            clean = clean[1:].strip()
        
        # SUM(A1:A5)
        m = re.match(r"^(SUM|AVERAGE|MIN|MAX|COUNT)\((.+?)\)$", clean, re.I)
        if m:
            fn = m.group(1).upper()
            target_range = m.group(2).strip()
            rng = self.Range(target_range)
            vals = []
            for r in range(rng.start_row, rng.end_row + 1):
                for c in range(rng.start_col, rng.end_col + 1):
                    v = self._cells.get((r, c))
                    if v and v.value is not None:
                        try:
                            vals.append(float(v.value))
                        except (ValueError, TypeError):
                            pass
            if not vals:
                return 0 if fn != "AVERAGE" else "#DIV/0!"
            if fn == "SUM":
                return sum(vals)
            elif fn == "AVERAGE":
                return sum(vals) / len(vals)
            elif fn == "MIN":
                return min(vals)
            elif fn == "MAX":
                return max(vals)
            elif fn == "COUNT":
                return len(vals)

        # Simple arithmetic A1 + B1 or A1 / B1
        m_div = re.match(r"^([A-Z]+\d+)\s*/\s*([A-Z]+\d+)$", clean, re.I)
        if m_div:
            c1_val = self.Range(m_div.group(1)).Value or 0
            c2_val = self.Range(m_div.group(2)).Value or 0
            try:
                denom = float(c2_val)
                if denom == 0:
                    return "#DIV/0!"
                return float(c1_val) / denom
            except Exception:
                return "#VALUE!"

        return formula_str


class MockSheets:
    def __init__(self, workbook: MockWorkbook):
        self.workbook = workbook
        self._sheets: List[MockWorksheet] = []

    def Add(self, Before: Optional[MockWorksheet] = None, After: Optional[MockWorksheet] = None, Count: int = 1) -> MockWorksheet:
        name = f"Sheet{len(self._sheets) + 1}"
        ws = MockWorksheet(name, self.workbook)
        if After and After in self._sheets:
            idx = self._sheets.index(After) + 1
            self._sheets.insert(idx, ws)
        elif Before and Before in self._sheets:
            idx = self._sheets.index(Before)
            self._sheets.insert(idx, ws)
        else:
            self._sheets.append(ws)
        self.workbook.ActiveSheet = ws
        return ws

    @property
    def Count(self) -> int:
        return len(self._sheets)

    def __len__(self) -> int:
        return len(self._sheets)

    def __iter__(self):
        return iter(self._sheets)

    def __getitem__(self, idx: Union[int, str]) -> MockWorksheet:
        if isinstance(idx, int):
            return self._sheets[idx - 1]  # 1-based
        for s in self._sheets:
            if s.Name.lower() == str(idx).lower():
                return s
        raise KeyError(f"Worksheet not found: {idx}")


class MockWorkbook:
    def __init__(self, application: Optional[MockExcelApplication] = None, name: str = "Book1.xlsx"):
        self.application = application
        self.Name = name
        self.FullName = ""
        self.Saved = True
        self.Worksheets = MockSheets(self)
        self.Sheets = self.Worksheets
        # Default sheet
        self.ActiveSheet: MockWorksheet = self.Worksheets.Add()
        self.ActiveSheet.Name = "Sheet1"

    def Activate(self):
        if self.application:
            self.application.ActiveWorkbook = self
            self.application.ActiveSheet = self.ActiveSheet

    def _remove_sheet(self, sheet: MockWorksheet):
        if sheet in self.Worksheets._sheets:
            self.Worksheets._sheets.remove(sheet)
            if self.ActiveSheet == sheet:
                self.ActiveSheet = self.Worksheets._sheets[0] if self.Worksheets._sheets else None

    def Save(self):
        if self.FullName:
            self.SaveAs(self.FullName)
        else:
            raise RuntimeError("Cannot Save workbook without filename; use SaveAs.")

    def SaveAs(self, Filename: str, FileFormat: int = 51, **kwargs):
        path = Path(Filename).resolve()
        path.parent.mkdir(parents=True, exist_ok=True)

        if FileFormat == 6 or str(Filename).lower().endswith(".csv"):
            # Write CSV
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                ws = self.ActiveSheet
                if ws and ws._cells:
                    min_r = min(r for r, c in ws._cells.keys())
                    max_r = max(r for r, c in ws._cells.keys())
                    min_c = min(c for r, c in ws._cells.keys())
                    max_c = max(c for r, c in ws._cells.keys())
                    for r in range(min_r, max_r + 1):
                        row_vals = []
                        for c in range(min_c, max_c + 1):
                            cell = ws._cells.get((r, c))
                            row_vals.append(cell.value if cell and cell.value is not None else "")
                        writer.writerow(row_vals)
                else:
                    writer.writerow([])
        else:
            # Minimal OpenXML .xlsx
            sheets_dict = {}
            for ws in self.Worksheets:
                cell_dict = {(r, c): cell.value for (r, c), cell in ws._cells.items() if cell.value is not None}
                sheets_dict[ws.Name] = cell_dict
            
            xlsx_bytes = create_minimal_xlsx_bytes(sheets_dict)
            with open(path, "wb") as f:
                f.write(xlsx_bytes)

        self.FullName = str(path)
        self.Name = path.name
        self.Saved = True

    def Close(self, SaveChanges: bool = False, Filename: Optional[str] = None):
        if SaveChanges and Filename:
            self.SaveAs(Filename)
        if self.application and self in self.application.Workbooks._workbooks:
            self.application.Workbooks._workbooks.remove(self)
            if self.application.ActiveWorkbook == self:
                self.application.ActiveWorkbook = self.application.Workbooks._workbooks[0] if self.application.Workbooks._workbooks else None


class MockWorkbooks:
    def __init__(self, application: MockExcelApplication):
        self.application = application
        self._workbooks: List[MockWorkbook] = []

    def Add(self) -> MockWorkbook:
        wb = MockWorkbook(self.application, name=f"Book{len(self._workbooks) + 1}.xlsx")
        self._workbooks.append(wb)
        self.application.ActiveWorkbook = wb
        self.application.ActiveSheet = wb.ActiveSheet
        return wb

    def Open(self, Filename: str) -> MockWorkbook:
        wb = self.Add()
        wb.FullName = str(Path(Filename).resolve())
        wb.Name = Path(Filename).name
        # If file exists, try populating cells
        path = Path(Filename)
        if path.is_file() and path.suffix.lower() == ".csv":
            try:
                with open(path, "r", encoding="utf-8", errors="ignore") as f:
                    reader = csv.reader(f)
                    ws = wb.ActiveSheet
                    for r_idx, row in enumerate(reader, start=1):
                        for c_idx, val in enumerate(row, start=1):
                            ws.Cells(r_idx, c_idx).Value = val
            except Exception:
                pass
        return wb

    @property
    def Count(self) -> int:
        return len(self._workbooks)

    def __len__(self) -> int:
        return len(self._workbooks)

    def __iter__(self):
        return iter(self._workbooks)

    def __getitem__(self, idx: Union[int, str]) -> MockWorkbook:
        if isinstance(idx, int):
            return self._workbooks[idx - 1]
        for wb in self._workbooks:
            if wb.Name.lower() == str(idx).lower():
                return wb
        raise KeyError(f"Workbook not found: {idx}")


class MockExcelApplication:
    """Mock Excel.Application object matching win32com client API."""

    def __init__(self):
        self.Visible: bool = False
        self.DisplayAlerts: bool = True
        self.Workbooks = MockWorkbooks(self)
        self.ActiveWorkbook: Optional[MockWorkbook] = None
        self.ActiveSheet: Optional[MockWorksheet] = None
        self.Selection: Optional[MockRange] = None

    def Quit(self):
        self.Workbooks._workbooks.clear()
        self.ActiveWorkbook = None
        self.ActiveSheet = None
        self.Selection = None
