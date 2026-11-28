"""
Workbook Verifier for Microsoft Excel Assistant.
Physically inspects files on disk to confirm successful creation, non-zero size,
and file readability before announcing completion to the user.
"""

from __future__ import annotations

import logging
import os
import zipfile
from pathlib import Path
from typing import Dict, Tuple

logger = logging.getLogger(__name__)


class WorkbookVerifier:
    """Verifies that saved Excel workbooks physically exist, are non-empty, and valid."""

    def verify_file(self, file_path: str) -> Tuple[bool, Dict[str, Any], str]:
        """
        Verify physical existence, size, and integrity.
        Returns: (is_valid, details_dict, error_message)
        """
        path = Path(file_path).resolve()

        if not path.exists():
            return False, {}, f"File does not exist on disk: {path}"

        if not path.is_file():
            return False, {}, f"Path is not a regular file: {path}"

        size_bytes = os.path.getsize(path)
        if size_bytes == 0:
            return False, {"path": str(path), "size": 0}, f"File is empty (0 bytes): {path}"

        suffix = path.suffix.lower()

        # Check .xlsx or .xlsm zip integrity
        if suffix in (".xlsx", ".xlsm"):
            try:
                with zipfile.ZipFile(path, "r") as zf:
                    bad_file = zf.testzip()
                    if bad_file:
                        return False, {"path": str(path), "size": size_bytes}, f"Corrupt OpenXML package: bad file {bad_file}"
            except Exception as e:
                return False, {"path": str(path), "size": size_bytes}, f"Invalid OpenXML archive: {e}"

        # Check .csv readability
        elif suffix == ".csv":
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    _ = f.read(1024)
            except Exception as e:
                return False, {"path": str(path), "size": size_bytes}, f"Cannot read CSV file: {e}"

        details = {
            "path": str(path),
            "filename": path.name,
            "size_bytes": size_bytes,
            "size_kb": round(size_bytes / 1024, 2),
            "extension": suffix,
        }
        return True, details, "Workbook verified successfully."


WORKBOOK_VERIFIER = WorkbookVerifier()
