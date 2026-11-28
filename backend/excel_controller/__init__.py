"""
Microsoft Excel Voice Assistant Package for VA Assist.
Provides complete conversational spreadsheet management:
multi-sheet workbooks, arbitrary requirements, leading zero format preservation,
formulas, charts, tables, styling, sorting, filtering, validation, autosave, and disk verification.
"""

from .excel_config import (
    DESKTOP_DIR,
    DOCUMENTS_DIR,
    DOWNLOADS_DIR,
    FMT_CURRENCY,
    FMT_DATE,
    FMT_PERCENT,
    FMT_TEXT,
    RECOVERY_DIR,
    SERVICE_EXCEL,
    SERVICE_EXCEL_NAME,
    SERVICE_EXCEL_SHORT,
    STANDARD_SEARCH_DIRS,
    XL_CSV,
    XL_OPEN_XML_WORKBOOK,
    XL_WORKBOOK_MACRO_ENABLED,
)
from .excel_controller import ExcelController
from .mock_excel_com import MockExcelApplication
from .worksheet_manager import WORKSHEET_MANAGER, WorksheetManager
from .cell_manager import CELL_MANAGER, CellManager
from .data_entry_manager import DATA_ENTRY_MANAGER, DataEntryManager
from .formula_manager import FORMULA_MANAGER, FormulaManager
from .formatting_manager import FORMATTING_MANAGER, FormattingManager
from .table_manager import TABLE_MANAGER, TableManager
from .chart_manager import CHART_MANAGER, ChartManager
from .data_analysis_manager import DATA_ANALYSIS_MANAGER, DataAnalysisManager
from .sorting_filtering_manager import SORTING_FILTERING_MANAGER, SortingFilteringManager
from .data_validation_manager import DATA_VALIDATION_MANAGER, DataValidationManager
from .workbook_analyser import WORKBOOK_ANALYSER, WorkbookAnalyser
from .workbook_summariser import WORKBOOK_SUMMARISER, WorkbookSummariser
from .workbook_editor import WORKBOOK_EDITOR, WorkbookEditor
from .excel_autosave import EXCEL_AUTOSAVE, ExcelAutosave
from .workbook_saver import WORKBOOK_SAVER, WorkbookSaver
from .workbook_verifier import WORKBOOK_VERIFIER, WorkbookVerifier
from .excel_context_manager import EXCEL_CONTEXT_MANAGER, ExcelContextManager
from .excel_session_manager import (
    EXCEL_SESSION_MANAGER,
    ExcelSessionManager,
    STATE_DATA_ANALYSIS,
    STATE_DATA_ENTRY,
    STATE_FILENAME_SELECTION,
    STATE_FORMATTING,
    STATE_FORMULA_CREATION,
    STATE_CHART_CREATION,
    STATE_IDLE,
    STATE_PAUSED_FOR_OTHER_SERVICE,
    STATE_REQUIREMENTS_GATHERING,
    STATE_SAVE_CONFIRMATION,
    STATE_SAVE_LOCATION_SELECTION,
    STATE_WORKBOOK_SAVED,
    STATE_WORKBOOK_TYPE_SELECTION,
)
from .excel_command_interpreter import EXCEL_COMMAND_INTERPRETER, ExcelCommandInterpreter
from .excel_dialogue_manager import EXCEL_DIALOGUE_MANAGER, ExcelDialogueManager
from .excel_response_manager import EXCEL_RESPONSE_MANAGER, ExcelResponseManager

__all__ = [
    "SERVICE_EXCEL",
    "SERVICE_EXCEL_SHORT",
    "SERVICE_EXCEL_NAME",
    "DOCUMENTS_DIR",
    "DESKTOP_DIR",
    "DOWNLOADS_DIR",
    "RECOVERY_DIR",
    "STANDARD_SEARCH_DIRS",
    "ExcelController",
    "MockExcelApplication",
    "WORKSHEET_MANAGER",
    "WorksheetManager",
    "CELL_MANAGER",
    "CellManager",
    "DATA_ENTRY_MANAGER",
    "DataEntryManager",
    "FORMULA_MANAGER",
    "FormulaManager",
    "FORMATTING_MANAGER",
    "FormattingManager",
    "TABLE_MANAGER",
    "TableManager",
    "CHART_MANAGER",
    "ChartManager",
    "DATA_ANALYSIS_MANAGER",
    "DataAnalysisManager",
    "SORTING_FILTERING_MANAGER",
    "SortingFilteringManager",
    "DATA_VALIDATION_MANAGER",
    "DataValidationManager",
    "WORKBOOK_ANALYSER",
    "WorkbookAnalyser",
    "WORKBOOK_SUMMARISER",
    "WorkbookSummariser",
    "WORKBOOK_EDITOR",
    "WorkbookEditor",
    "EXCEL_AUTOSAVE",
    "ExcelAutosave",
    "WORKBOOK_SAVER",
    "WorkbookSaver",
    "WORKBOOK_VERIFIER",
    "WorkbookVerifier",
    "EXCEL_CONTEXT_MANAGER",
    "ExcelContextManager",
    "EXCEL_SESSION_MANAGER",
    "ExcelSessionManager",
    "STATE_IDLE",
    "STATE_WORKBOOK_TYPE_SELECTION",
    "STATE_REQUIREMENTS_GATHERING",
    "STATE_DATA_ENTRY",
    "STATE_FORMULA_CREATION",
    "STATE_FORMATTING",
    "STATE_CHART_CREATION",
    "STATE_DATA_ANALYSIS",
    "STATE_SAVE_LOCATION_SELECTION",
    "STATE_FILENAME_SELECTION",
    "STATE_WORKBOOK_SAVED",
    "STATE_PAUSED_FOR_OTHER_SERVICE",
    "EXCEL_COMMAND_INTERPRETER",
    "ExcelCommandInterpreter",
    "EXCEL_DIALOGUE_MANAGER",
    "ExcelDialogueManager",
    "EXCEL_RESPONSE_MANAGER",
    "ExcelResponseManager",
]
