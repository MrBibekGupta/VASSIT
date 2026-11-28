"""
Workbook Saver for Microsoft Excel Assistant.
Coordinates destination selection, filename sanitization, collision renaming,
and post-save physical verification.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple

from .excel_config import (
    DESKTOP_DIR,
    DOCUMENTS_DIR,
    DOWNLOADS_DIR,
    INVALID_FILENAME_CHARS,
    XL_CSV,
    XL_OPEN_XML_WORKBOOK,
    XL_WORKBOOK_MACRO_ENABLED,
)
from .excel_controller import ExcelController
from .workbook_verifier import WORKBOOK_VERIFIER, WorkbookVerifier

logger = logging.getLogger(__name__)


class WorkbookSaver:
    """Handles conversational save destinations, format selection, and verification."""

    def __init__(self, verifier: Optional[WorkbookVerifier] = None):
        self.verifier = verifier or WORKBOOK_VERIFIER

    def resolve_destination_folder(self, text: str) -> Path:
        """Resolve spoken folder preferences."""
        clean = text.lower()
        if "desktop" in clean:
            return DESKTOP_DIR
        elif "download" in clean:
            return DOWNLOADS_DIR
        return DOCUMENTS_DIR

    def sanitize_filename(self, filename: str, format_type: str = "xlsx") -> str:
        """Strip illegal characters and attach proper extension."""
        clean = re.sub(INVALID_FILENAME_CHARS, "", str(filename)).strip().rstrip(".")
        if not clean:
            clean = f"Spreadsheet_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        ext = f".{format_type.lower().lstrip('.')}"
        if not clean.lower().endswith(ext):
            clean += ext
        return clean

    def save_and_verify(self, ec: ExcelController, filename: Optional[str] = None,
                        folder: Optional[Path] = None, format_type: str = "xlsx") -> Tuple[bool, str, str]:
        """
        Save the workbook and verify its physical file on disk.
        Returns: (success, file_path, message)
        """
        dest_folder = folder or DOCUMENTS_DIR
        clean_name = self.sanitize_filename(filename or "", format_type=format_type)

        com_format = XL_OPEN_XML_WORKBOOK
        if format_type.lower() == "csv":
            com_format = XL_CSV
        elif format_type.lower() == "xlsm":
            com_format = XL_WORKBOOK_MACRO_ENABLED

        try:
            saved_path = ec.save_workbook(save_folder=dest_folder, filename=clean_name, file_format=com_format)
            ok, details, err = self.verifier.verify_file(saved_path)
            if not ok:
                return False, saved_path, f"Saved file verification failed: {err}"

            size_str = f"{details.get('size_kb', 0)} KB"
            msg = f"Workbook saved successfully as {details.get('filename')} in {dest_folder.name} ({size_str})."
            return True, saved_path, msg
        except Exception as e:
            return False, "", f"Failed to save workbook: {e}"


WORKBOOK_SAVER = WorkbookSaver()
