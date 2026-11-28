"""
Document Saver for Microsoft Word Assistant.
Coordinates destination resolution, filename sanitization, overwrite protection,
Word COM save execution, and physical file verification.
"""

from __future__ import annotations

import logging
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from .document_verifier import DOCUMENT_VERIFIER
from .word_config import (
    DESKTOP_DIR,
    DOCUMENTS_DIR,
    DOWNLOADS_DIR,
    INVALID_FILENAME_CHARS,
)
from .word_controller import WordController

logger = logging.getLogger(__name__)


class DocumentSaver:
    """Manages conversational final saving with overwrite protection and verification."""

    def resolve_destination_folder(self, destination_phrase: str) -> Path:
        """
        Map conversational destination request to a valid filesystem Path.
        Defaults to Documents.
        """
        p = str(destination_phrase or "").strip().lower()

        if "desktop" in p:
            return DESKTOP_DIR
        if "download" in p:
            return DOWNLOADS_DIR
        if "document" in p:
            return DOCUMENTS_DIR

        # Check if user provided an explicit folder path
        try:
            cand = Path(destination_phrase).expanduser()
            if cand.is_dir():
                return cand
        except Exception:
            pass

        return DOCUMENTS_DIR

    def sanitize_filename(self, filename: str) -> str:
        """
        Remove invalid Windows filename characters and ensure .docx extension.
        """
        clean = re.sub(INVALID_FILENAME_CHARS, "", str(filename or "")).strip().rstrip(".")
        # Strip common trailing conversational periods or words
        clean = re.sub(r"\s+(?:please|thanks|thank you)$", "", clean, flags=re.I).strip()

        if not clean:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            clean = f"VA_Assist_Document_{timestamp}"

        if not clean.lower().endswith(".docx"):
            clean += ".docx"

        return clean

    def check_file_exists(self, folder: Path, filename: str) -> Tuple[bool, Path]:
        """Check if target file already exists in folder."""
        target = folder / filename
        return target.exists(), target

    def generate_unique_filename(self, folder: Path, filename: str) -> Path:
        """Generate numbered filename like 'Report (2).docx' if file exists."""
        target = folder / filename
        if not target.exists():
            return target

        stem = target.stem
        suffix = target.suffix
        counter = 2
        while (folder / f"{stem} ({counter}){suffix}").exists():
            counter += 1

        return folder / f"{stem} ({counter}){suffix}"

    def execute_final_save(
        self,
        wc: WordController,
        folder: Path,
        filename: str,
        allow_overwrite: bool = False,
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Save the active document to target folder and filename, verify physical file,
        and return result.
        """
        wc.ensure_document()
        folder.mkdir(parents=True, exist_ok=True)
        clean_name = self.sanitize_filename(filename)
        target_path = folder / clean_name

        if target_path.exists() and not allow_overwrite:
            # Overwrite protection check: prompt caller that confirmation is needed or use numbered
            return (
                False,
                f"A file named '{clean_name}' already exists in {folder.name}. Would you like to overwrite it or choose a different name?",
                {"exists": True, "target_path": str(target_path.resolve()), "filename": clean_name},
            )

        try:
            saved_str = wc.save_as_path(str(target_path.resolve()))
            verified_ok, v_msg, meta = DOCUMENT_VERIFIER.verify_saved_file(saved_str)

            if verified_ok:
                return (
                    True,
                    f"Document saved and verified successfully as '{clean_name}' in {folder.name}.",
                    meta,
                )
            else:
                return False, f"Save completed but file verification failed: {v_msg}", meta

        except Exception as e:
            logger.error(f"Error during Word final save: {e}")
            return False, f"Could not save document: {e}", {}


DOCUMENT_SAVER = DocumentSaver()
