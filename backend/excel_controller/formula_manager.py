"""
Formula Manager for Microsoft Excel Assistant.
Interprets natural language into Excel formulas (SUM, AVERAGE, MIN, MAX, COUNT, %, difference),
validates formula references, detects errors like #REF! and #DIV/0!, and reads evaluated results.
"""

from __future__ import annotations

import logging
import re
from typing import Optional, Tuple

from .excel_controller import ExcelController

logger = logging.getLogger(__name__)

EXCEL_ERRORS = ["#REF!", "#DIV/0!", "#VALUE!", "#NAME?", "#N/A", "#NUM!", "#NULL!"]


class FormulaManager:
    """Manages Excel formula creation, natural language interpretation, and validation."""

    def __init__(self, controller: Optional[ExcelController] = None):
        self.controller = controller

    def _get_controller(self, ec: Optional[ExcelController] = None) -> ExcelController:
        return ec or self.controller or ExcelController()

    def interpret_formula(self, text: str) -> Tuple[Optional[str], Optional[str]]:
        """
        Convert spoken calculation into (target_cell, formula_string).
        E.g. 'sum of B2 to B10 in B11' -> ('B11', '=SUM(B2:B10)')
        E.g. 'calculate average of C2 to C20 in C21' -> ('C21', '=AVERAGE(C2:C20)')
        """
        clean = text.strip()
        # Direct formula '=SUM(A1:A5)'
        m_direct = re.search(r"(=[A-Z0-9_]+\([^)]*\))", clean, re.I)
        target_cell = None
        m_target = re.search(r"\bin(?:to)?\s+cell\s+([A-Z]{1,3}\d+)\b", clean, re.I) or re.search(r"\bin\s+([A-Z]{1,3}\d+)\b", clean, re.I)
        if m_target:
            target_cell = m_target.group(1).upper()

        if m_direct:
            return target_cell, m_direct.group(1).upper()

        # Natural language patterns
        m_sum = re.search(r"(?:sum|total|add)\s+(?:of\s+)?([A-Z]{1,3}\d+)\s*(?:to|through|-|:)\s*([A-Z]{1,3}\d+)", clean, re.I)
        if m_sum:
            return target_cell, f"=SUM({m_sum.group(1).upper()}:{m_sum.group(2).upper()})"

        m_avg = re.search(r"(?:average|mean)\s+(?:of\s+)?([A-Z]{1,3}\d+)\s*(?:to|through|-|:)\s*([A-Z]{1,3}\d+)", clean, re.I)
        if m_avg:
            return target_cell, f"=AVERAGE({m_avg.group(1).upper()}:{m_avg.group(2).upper()})"

        m_min = re.search(r"(?:min|minimum|lowest)\s+(?:of\s+)?([A-Z]{1,3}\d+)\s*(?:to|through|-|:)\s*([A-Z]{1,3}\d+)", clean, re.I)
        if m_min:
            return target_cell, f"=MIN({m_min.group(1).upper()}:{m_min.group(2).upper()})"

        m_max = re.search(r"(?:max|maximum|highest)\s+(?:of\s+)?([A-Z]{1,3}\d+)\s*(?:to|through|-|:)\s*([A-Z]{1,3}\d+)", clean, re.I)
        if m_max:
            return target_cell, f"=MAX({m_max.group(1).upper()}:{m_max.group(2).upper()})"

        m_cnt = re.search(r"(?:count|number\s+of)\s+(?:of\s+)?([A-Z]{1,3}\d+)\s*(?:to|through|-|:)\s*([A-Z]{1,3}\d+)", clean, re.I)
        if m_cnt:
            return target_cell, f"=COUNT({m_cnt.group(1).upper()}:{m_cnt.group(2).upper()})"

        # Percentage or difference
        m_diff = re.search(r"difference\s+between\s+([A-Z]{1,3}\d+)\s+and\s+([A-Z]{1,3}\d+)", clean, re.I)
        if m_diff:
            return target_cell, f"={m_diff.group(1).upper()}-{m_diff.group(2).upper()}"

        m_pct = re.search(r"percentage\s+change\s+(?:between\s+)?([A-Z]{1,3}\d+)\s+and\s+([A-Z]{1,3}\d+)", clean, re.I)
        if m_pct:
            c1, c2 = m_pct.group(1).upper(), m_pct.group(2).upper()
            return target_cell, f"=({c1}-{c2})/{c2}"

        return target_cell, None

    def insert_and_evaluate(self, cell_ref: str, formula_or_speech: str,
                            ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Insert formula, verify evaluated result, and check for errors."""
        c = self._get_controller(ec)
        target, parsed_formula = self.interpret_formula(formula_or_speech)
        final_cell = target or cell_ref or "A1"
        final_formula = parsed_formula or (formula_or_speech if formula_or_speech.startswith("=") else f"={formula_or_speech}")

        ok, msg = c.insert_formula(final_cell, final_formula)
        if not ok:
            return False, msg

        # Check evaluated value for errors
        _, val_str = c.get_cell_value(final_cell)
        for err in EXCEL_ERRORS:
            if err in str(val_str):
                return False, f"Formula resulted in an Excel calculation error: {err} in cell {final_cell}."

        return True, f"Inserted formula {final_formula} into {final_cell}. Result is {val_str.replace('Cell ' + final_cell + ' has value ', '')}."


FORMULA_MANAGER = FormulaManager()
