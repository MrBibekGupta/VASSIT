"""
Excel Dialogue Manager for Microsoft Excel Assistant.
Coordinates multi-turn conversational interactions: opening, arbitrary requirement gathering,
data entry, formulas, styling, charts, data queries, and guided saving.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Callable, Optional, Tuple

from .chart_manager import CHART_MANAGER, ChartManager
from .data_analysis_manager import DATA_ANALYSIS_MANAGER, DataAnalysisManager
from .data_entry_manager import DATA_ENTRY_MANAGER, DataEntryManager
from .excel_command_interpreter import EXCEL_COMMAND_INTERPRETER, ExcelCommandInterpreter
from .excel_config import DOCUMENTS_DIR
from .excel_controller import ExcelController
from .excel_response_manager import EXCEL_RESPONSE_MANAGER, ExcelResponseManager
from .excel_session_manager import (
    EXCEL_SESSION_MANAGER,
    ExcelSessionManager,
    STATE_DATA_ANALYSIS,
    STATE_DATA_ENTRY,
    STATE_FILENAME_SELECTION,
    STATE_FORMATTING,
    STATE_FORMULA_CREATION,
    STATE_IDLE,
    STATE_REQUIREMENTS_GATHERING,
    STATE_SAVE_LOCATION_SELECTION,
    STATE_WORKBOOK_SAVED,
    STATE_WORKBOOK_TYPE_SELECTION,
)
from .formatting_manager import FORMATTING_MANAGER, FormattingManager
from .formula_manager import FORMULA_MANAGER, FormulaManager
from .table_manager import TABLE_MANAGER, TableManager
from .workbook_analyser import WORKBOOK_ANALYSER, WorkbookAnalyser
from .workbook_editor import WORKBOOK_EDITOR, WorkbookEditor
from .workbook_saver import WORKBOOK_SAVER, WorkbookSaver
from .worksheet_manager import WORKSHEET_MANAGER, WorksheetManager

logger = logging.getLogger(__name__)


class ExcelDialogueManager:
    """Orchestrates natural voice conversation for Microsoft Excel."""

    def __init__(
        self,
        controller: Optional[ExcelController] = None,
        session: Optional[ExcelSessionManager] = None,
        interpreter: Optional[ExcelCommandInterpreter] = None,
        saver: Optional[WorkbookSaver] = None,
        data_entry: Optional[DataEntryManager] = None,
        formulas: Optional[FormulaManager] = None,
        formatting: Optional[FormattingManager] = None,
        charts: Optional[ChartManager] = None,
        analysis: Optional[DataAnalysisManager] = None,
        tables: Optional[TableManager] = None,
        editor: Optional[WorkbookEditor] = None,
        worksheets: Optional[WorksheetManager] = None,
        analyser: Optional[WorkbookAnalyser] = None,
        response_mgr: Optional[ExcelResponseManager] = None,
    ):
        self.controller = controller or ExcelController()
        self.session = session or EXCEL_SESSION_MANAGER
        self.interpreter = interpreter or EXCEL_COMMAND_INTERPRETER
        self.saver = saver or WORKBOOK_SAVER
        self.data_entry = data_entry or DATA_ENTRY_MANAGER
        self.formulas = formulas or FORMULA_MANAGER
        self.formatting = formatting or FORMATTING_MANAGER
        self.charts = charts or CHART_MANAGER
        self.analysis = analysis or DATA_ANALYSIS_MANAGER
        self.tables = tables or TABLE_MANAGER
        self.editor = editor or WORKBOOK_EDITOR
        self.worksheets = worksheets or WORKSHEET_MANAGER
        self.analyser = analyser or WORKBOOK_ANALYSER
        self.response_mgr = response_mgr or EXCEL_RESPONSE_MANAGER

    def handle_user_input(self, user_text: str, broadcast_fn: Optional[Callable] = None) -> Tuple[bool, str]:
        """Main conversational entry point for Excel turns."""
        clean_text = user_text.strip()
        state = self.session.state

        logger.info(f"[ExcelDialogue] Turn in state '{state}': '{clean_text}'")

        # 1. State-specific handlers
        if state == STATE_SAVE_LOCATION_SELECTION:
            return self._handle_save_location(clean_text, broadcast_fn)

        if state == STATE_FILENAME_SELECTION:
            return self._handle_filename_selection(clean_text, broadcast_fn)

        if state == STATE_WORKBOOK_TYPE_SELECTION:
            return self._handle_type_selection(clean_text, broadcast_fn)

        if state == STATE_REQUIREMENTS_GATHERING:
            return self._handle_requirements(clean_text, broadcast_fn)

        # 2. General Intent Interpretation
        parsed = self.interpreter.interpret(clean_text)
        action = parsed.get("action")

        # Open / New
        if action == "open_new":
            self.controller.open_new_workbook()
            self.session.set_state(
                STATE_WORKBOOK_TYPE_SELECTION,
                pending_question="What kind of spreadsheet would you like to create or work on today?",
            )
            msg = "Microsoft Excel is open with a new workbook. What would you like to create or work on today?"
            return True, msg

        if action == "open_existing":
            filename = parsed.get("filename", "")
            try:
                full_path = self.controller.open_existing_workbook(filename)
                self.session.set_state(STATE_DATA_ENTRY)
                self.session.context.active_file_path = full_path
                self.session.context.workbook_name = Path(full_path).name
                msg = f"Opened spreadsheet {Path(full_path).name}. What would you like to do next?"
                return True, msg
            except Exception as e:
                return False, f"Could not open spreadsheet: {e}"

        # Worksheets
        if action == "add_sheet":
            ok, msg = self.worksheets.add_sheet(name=parsed.get("name"), ec=self.controller)
            return ok, msg

        if action == "switch_sheet":
            ok, msg = self.worksheets.switch_sheet(sheet_name=parsed.get("name", "Sheet1"), ec=self.controller)
            return ok, msg

        if action == "rename_sheet":
            ok, msg = self.worksheets.rename_sheet(
                old_name=parsed.get("old_name", ""),
                new_name=parsed.get("new_name", ""),
                ec=self.controller,
            )
            return ok, msg

        if action == "delete_sheet":
            ok, msg = self.worksheets.delete_sheet(
                sheet_name=parsed.get("name", ""),
                confirmed=True,
                ec=self.controller,
            )
            return ok, msg

        # Headers
        if action == "insert_headers":
            headers_list = self.data_entry.parse_spoken_row(parsed.get("raw", ""))
            ok, msg = self.data_entry.insert_headers(headers_list, ec=self.controller)
            if ok:
                self.session.context.headers = headers_list
                self.session.set_state(STATE_DATA_ENTRY)
            return ok, msg

        # Row entry
        if action == "append_row":
            row_items = self.data_entry.parse_spoken_row(parsed.get("raw", ""))
            ok, msg = self.data_entry.append_record(row_items, ec=self.controller)
            return ok, msg

        # Cell entry / reading
        if action == "set_cell":
            cell = parsed.get("cell", "A1")
            val = parsed.get("value", "")
            is_id = self.data_entry.is_identifier(val)
            ok, msg = self.controller.set_cell_value(cell, val, is_identifier=is_id)
            return ok, msg

        if action == "get_cell":
            cell = parsed.get("cell", "A1")
            ok, msg = self.controller.get_cell_value(cell)
            return ok, msg

        if action == "read_selected":
            ok, msg = self.controller.read_selected_cells()
            return ok, msg

        # Formulas
        if action == "insert_formula":
            ok, msg = self.formulas.insert_and_evaluate("A1", parsed.get("text", clean_text), ec=self.controller)
            return ok, msg

        # Formatting
        if action == "autofit_columns":
            ok, msg = self.formatting.autofit_columns(ec=self.controller)
            return ok, msg

        if action == "freeze_panes":
            ok, msg = self.formatting.freeze_panes(ec=self.controller)
            return ok, msg

        if action == "format_range":
            rng = parsed.get("range", "A1")
            st = parsed.get("style", "bold")
            ok, msg = self.formatting.format_range(rng, st, ec=self.controller)
            return ok, msg

        # Tables
        if action == "create_table":
            ok, msg = self.tables.create_table(ec=self.controller)
            return ok, msg

        # Charts
        if action == "create_chart":
            c_type, c_range, c_title = self.charts.interpret_chart_command(clean_text)
            ok, msg = self.charts.create_chart(chart_type=c_type, data_range=c_range, title=c_title, ec=self.controller)
            if ok:
                self.response_mgr.format_chart_created(c_type, c_title or "Chart", c_range or "all data", broadcast_fn)
            return ok, msg

        # Sorting & Filtering
        if action == "sort_data":
            ok, msg = self.controller.sort_range("A1:Z100", parsed.get("key", "A"), descending=parsed.get("descending", False))
            return ok, msg

        if action == "filter_data":
            ok, msg = self.controller.filter_range("A1:Z100", int(parsed.get("column", 1)) if parsed.get("column", "1").isdigit() else 1, parsed.get("criteria", ""))
            return ok, msg

        if action == "clear_filter":
            return True, "Filters cleared."

        # Analysis
        if action == "analyze_data":
            ans = self.analysis.answer_question(parsed.get("query", clean_text), ec=self.controller)
            return True, ans

        # Saving
        if action == "save_as":
            raw_fn = parsed.get("filename", "")
            # Check if folder mentioned
            folder = DOCUMENTS_DIR
            if "desktop" in raw_fn.lower():
                folder = self.saver.resolve_destination_folder("desktop")
                raw_fn = re.sub(r"\bin\s+desktop\b", "", raw_fn, flags=re.I).strip()
            elif "downloads" in raw_fn.lower():
                folder = self.saver.resolve_destination_folder("downloads")
                raw_fn = re.sub(r"\bin\s+downloads\b", "", raw_fn, flags=re.I).strip()

            ok, path, msg = self.saver.save_and_verify(self.controller, filename=raw_fn, folder=folder)
            if ok:
                self.session.set_state(STATE_WORKBOOK_SAVED)
                self.session.context.active_file_path = path
                self.response_mgr.format_save_success(path, Path(path).name, "verified", broadcast_fn)
            return ok, msg

        if action == "save":
            self.session.set_state(
                STATE_SAVE_LOCATION_SELECTION,
                pending_question="Where would you like to save it? You can choose Documents, Desktop, or Downloads.",
            )
            return True, "Where would you like to save the spreadsheet? You can choose Documents, Desktop, or Downloads."

        # Fallback requirement or entry
        if "column" in clean_text or "header" in clean_text or "," in clean_text:
            return self._handle_requirements(clean_text, broadcast_fn)

        return True, "Excel is ready. You can add headers, append rows, insert formulas, create charts, or save."

    def _handle_save_location(self, text: str, broadcast_fn: Optional[Callable]) -> Tuple[bool, str]:
        """Process user's folder choice."""
        folder = self.saver.resolve_destination_folder(text)
        self.session.pending_save_folder = folder
        self.session.set_state(
            STATE_FILENAME_SELECTION,
            pending_question="What filename would you like to give to this workbook?",
        )
        return True, f"Selected {folder.name}. What filename would you like to give to this workbook?"

    def _handle_filename_selection(self, text: str, broadcast_fn: Optional[Callable]) -> Tuple[bool, str]:
        """Process user's filename choice, execute save, and verify."""
        filename = text.strip()
        folder = self.session.pending_save_folder or DOCUMENTS_DIR
        fmt = self.session.pending_save_format or "xlsx"

        ok, path, msg = self.saver.save_and_verify(self.controller, filename=filename, folder=folder, format_type=fmt)
        if ok:
            self.session.set_state(STATE_WORKBOOK_SAVED)
            self.session.context.active_file_path = path
            self.response_mgr.format_save_success(path, Path(path).name, "verified", broadcast_fn)
        return ok, msg

    def _handle_type_selection(self, text: str, broadcast_fn: Optional[Callable]) -> Tuple[bool, str]:
        """Process spreadsheet topic / type requirement."""
        clean = text.strip()
        # If the user already specified columns in this turn (e.g. "Monthly Budget with columns Date, Category, Amount")
        if any(w in clean.lower() for w in ("with columns", "with headers", "columns:", "headers:")):
            parts = re.split(r"\bwith\s+columns?\b|\bwith\s+headers?\b|\bcolumns?:\b|\bheaders?:\b", clean, flags=re.I)
            topic = parts[0].strip()
            cols_part = parts[1].strip() if len(parts) > 1 else ""
            self.session.context.spreadsheet_topic = topic or clean
            return self._handle_requirements(cols_part, broadcast_fn)

        self.session.context.spreadsheet_topic = clean
        self.session.set_state(
            STATE_REQUIREMENTS_GATHERING,
            pending_question="What columns or data would you like to include in this spreadsheet?",
        )
        return True, f"Great! Working on {clean}. What column headers would you like to include?"

    def _handle_requirements(self, text: str, broadcast_fn: Optional[Callable]) -> Tuple[bool, str]:
        """Extract columns from arbitrary user requirements and insert them."""
        # Find column items
        clean = re.sub(r"^(?:columns?\s+(?:are|of)?|headers?\s+(?:are|of)?|with\s+columns?)\s*", "", text, flags=re.I).strip()
        headers = self.data_entry.parse_spoken_row(clean)
        if not headers or len(headers) < 1:
            headers = [item.strip() for item in text.split() if item.strip()]

        ok, msg = self.data_entry.insert_headers(headers, ec=self.controller)
        if ok:
            self.session.context.headers = headers
            self.session.set_state(STATE_DATA_ENTRY)
            h_str = ", ".join(headers)
            return True, f"Created columns: {h_str}. You can now start adding data rows."
        return False, "Could not set up headers. Please specify the column names."


EXCEL_DIALOGUE_MANAGER = ExcelDialogueManager()
