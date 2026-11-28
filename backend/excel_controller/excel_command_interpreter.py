"""
Excel Command Interpreter for Microsoft Excel Assistant.
Classifies natural language user turns into structured Excel intents and parameters.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict

logger = logging.getLogger(__name__)


class ExcelCommandInterpreter:
    """Classifies spoken commands into structured Excel operations."""

    def interpret(self, command: str) -> Dict[str, Any]:
        """Classify user text into an action dictionary."""
        cmd = command.strip().lower()

        # 1. Open / New Workbook
        if cmd in {"open excel", "launch excel", "open microsoft excel", "एक्सेल खोल्नुहोस्", "create spreadsheet", "create new spreadsheet", "new excel file", "new workbook"}:
            return {"action": "open_new"}

        m_open_existing = re.search(r"^(?:open\s+(?:existing\s+)?(?:spreadsheet|workbook|excel\s+file)\s+|open\s+file\s+)(.+)", cmd)
        if m_open_existing:
            return {"action": "open_existing", "filename": m_open_existing.group(1).strip()}

        # 2. Worksheets
        m_add_sheet = re.search(r"^(?:add\s+(?:new\s+)?sheet|create\s+(?:new\s+)?sheet|new\s+worksheet)(?:\s+(?:named|called)\s+(.+))?", cmd)
        if m_add_sheet:
            return {"action": "add_sheet", "name": m_add_sheet.group(1).strip() if m_add_sheet.group(1) else None}

        m_switch_sheet = re.search(r"^(?:switch\s+to\s+sheet|go\s+to\s+sheet|open\s+sheet)\s+(.+)", cmd)
        if m_switch_sheet:
            return {"action": "switch_sheet", "name": m_switch_sheet.group(1).strip()}

        m_rename_sheet = re.search(r"^rename\s+sheet\s+(.+?)\s+to\s+(.+)", cmd)
        if m_rename_sheet:
            return {"action": "rename_sheet", "old_name": m_rename_sheet.group(1).strip(), "new_name": m_rename_sheet.group(2).strip()}

        m_del_sheet = re.search(r"^delete\s+sheet\s+(.+)", cmd)
        if m_del_sheet:
            return {"action": "delete_sheet", "name": m_del_sheet.group(1).strip()}

        # 3. Headers & Data Entry
        m_headers = re.search(r"^(?:add\s+headers?|insert\s+headers?|headers?\s+are|create\s+headers?)\s+(.+)", command, flags=re.I)
        if m_headers:
            return {"action": "insert_headers", "raw": m_headers.group(1).strip()}

        m_row = re.search(r"^(?:add\s+row|insert\s+row|append\s+row|add\s+record|enter\s+row)\s+(.+)", command, flags=re.I)
        if m_row:
            return {"action": "append_row", "raw": m_row.group(1).strip()}

        # 4. Cell Entry / Reading
        m_set_cell = re.search(r"^(?:set\s+cell|put|enter|write)\s+(?:cell\s+)?([a-z]{1,3}\d{1,7})\s+(?:to|with|value)?\s*(.+)", command, flags=re.I)
        if m_set_cell:
            return {"action": "set_cell", "cell": m_set_cell.group(1).upper(), "value": m_set_cell.group(2).strip()}

        m_set_val = re.search(r"^(?:put|enter|write)\s+(.+?)\s+in(?:to)?\s+cell\s+([a-z]{1,3}\d{1,7})", command, flags=re.I)
        if m_set_val:
            return {"action": "set_cell", "cell": m_set_val.group(2).upper(), "value": m_set_val.group(1).strip()}

        m_read_cell = re.search(r"^(?:read\s+cell|what\s+is\s+in\s+cell|get\s+cell)\s+([a-z]{1,3}\d{1,7})", cmd)
        if m_read_cell:
            return {"action": "get_cell", "cell": m_read_cell.group(1).upper()}

        if cmd in {"read selected cells", "what is selected in excel", "read selection"}:
            return {"action": "read_selected"}

        # 5. Formulas
        if any(w in cmd for w in ("formula", "calculate", "sum of", "average of", "total of", "min of", "max of", "percentage change")):
            return {"action": "insert_formula", "text": command}

        # 6. Formatting & Layout
        if any(w in cmd for w in ("autofit", "auto-fit", "fit column")):
            return {"action": "autofit_columns"}

        if any(w in cmd for w in ("freeze pane", "freeze top row", "freeze header")):
            return {"action": "freeze_panes"}

        m_fmt = re.search(r"^(?:format|make|style)\s+(.+?)\s+(?:as\s+|with\s+)?(currency|percent|bold|italic|border|header)", cmd)
        if m_fmt:
            return {"action": "format_range", "range": m_fmt.group(1).strip(), "style": m_fmt.group(2).strip()}

        # 7. Tables
        if any(w in cmd for w in ("create table", "convert to table", "make a table", "format as table")):
            return {"action": "create_table", "text": command}

        # 8. Charts
        if any(w in cmd for w in ("create chart", "make a chart", "bar chart", "pie chart", "line chart", "column chart")):
            return {"action": "create_chart", "text": command}

        # 9. Sorting & Filtering
        m_sort = re.search(r"^(?:sort|order)\s+(?:by\s+)?(?:column\s+)?([a-z0-9]+)(?:\s+(ascending|descending))?", cmd)
        if m_sort:
            desc = (m_sort.group(2) == "descending") if m_sort.group(2) else False
            return {"action": "sort_data", "key": m_sort.group(1).strip(), "descending": desc}

        m_filter = re.search(r"^filter\s+(?:column\s+)?([a-z0-9]+)\s+(?:by|with)\s+(.+)", cmd)
        if m_filter:
            return {"action": "filter_data", "column": m_filter.group(1).strip(), "criteria": m_filter.group(2).strip()}

        if cmd in {"clear filter", "clear filters", "remove filter"}:
            return {"action": "clear_filter"}

        # 10. Data Analysis & Queries
        if any(cmd.startswith(p) for p in ("what is the total", "what is the average", "what is the highest", "what is the lowest", "how many rows", "how many columns", "summarize sheet", "summarize workbook")):
            return {"action": "analyze_data", "query": command}

        # 11. Saving
        m_save_as = re.search(r"^(?:save\s+(?:excel|spreadsheet|workbook)\s+as|save\s+as)\s+(.+)", cmd)
        if m_save_as:
            return {"action": "save_as", "filename": m_save_as.group(1).strip()}

        if cmd in {"save spreadsheet", "save excel file", "save workbook", "save file", "save document", "save", "सेभ गर्नुहोस्"}:
            return {"action": "save"}

        # 12. Fallback conversational turn
        return {"action": "conversational_turn", "text": command}


EXCEL_COMMAND_INTERPRETER = ExcelCommandInterpreter()
