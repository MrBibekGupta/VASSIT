"""
Data Validation Manager for Microsoft Excel Assistant.
Applies dropdown list constraints and numeric boundaries to Excel cells.
"""

from __future__ import annotations

import logging
from typing import List, Optional, Tuple, Union

from .excel_controller import ExcelController

logger = logging.getLogger(__name__)


class DataValidationManager:
    """Manages Excel data validation rules."""

    def __init__(self, controller: Optional[ExcelController] = None):
        self.controller = controller

    def _get_controller(self, ec: Optional[ExcelController] = None) -> ExcelController:
        return ec or self.controller or ExcelController()

    def add_dropdown_list(self, range_ref: str, options: Union[List[str], str],
                          ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Apply a dropdown list of allowed options to a range."""
        c = self._get_controller(ec)
        if isinstance(options, list):
            formula = ",".join(str(o).strip() for o in options)
        else:
            formula = str(options).strip()
        return c.add_data_validation(range_ref, validation_type="list", formula1=formula)

    def add_numeric_range(self, range_ref: str, min_val: float, max_val: float,
                          ec: Optional[ExcelController] = None) -> Tuple[bool, str]:
        """Apply minimum/maximum numeric validation constraint."""
        c = self._get_controller(ec)
        c.ensure_workbook()
        try:
            rng = c.sheet.Range(range_ref)
            rng.Validation.Delete()
            # Type 1 = xlValidateWholeNumber / Decimal, AlertStyle 1 = xlValidAlertStop, Operator 1 = xlBetween
            rng.Validation.Add(Type=1, AlertStyle=1, Operator=1, Formula1=str(min_val), Formula2=str(max_val))
            return True, f"Applied numeric range ({min_val} to {max_val}) validation to {range_ref}."
        except Exception as e:
            return False, f"Could not apply numeric validation: {e}"


DATA_VALIDATION_MANAGER = DataValidationManager()
