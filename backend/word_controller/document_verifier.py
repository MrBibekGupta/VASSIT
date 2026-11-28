"""
Document Verifier for Microsoft Word Assistant.
Performs physical filesystem checks on saved documents: existence, non-empty size,
and read accessibility to ensure 100% genuine save verification.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Dict, Tuple

logger = logging.getLogger(__name__)


class DocumentVerifier:
    """Verifies physical file persistence and integrity on disk."""

    def verify_saved_file(self, file_path: str) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Check that:
        1. Path is a valid string.
        2. File physically exists on disk.
        3. File size is greater than 0 bytes.
        4. File can be opened for reading.
        Returns: (success: bool, message: str, metadata: dict)
        """
        p = Path(file_path).resolve()

        if not p.exists():
            return False, f"File does not exist on disk: {p}", {}

        if not p.is_file():
            return False, f"Target path is not a file: {p}", {}

        try:
            stat = p.stat()
            size_bytes = stat.st_size
            if size_bytes == 0:
                return False, f"Saved file is 0 bytes (empty): {p}", {}

            # Verify read accessibility
            with open(p, "rb") as f:
                _ = f.read(128)

            meta = {
                "file_path": str(p),
                "filename": p.name,
                "size_bytes": size_bytes,
                "modified_time": stat.st_mtime,
                "parent_dir": str(p.parent),
            }
            logger.info(f"Verified saved file on disk: {p.name} ({size_bytes} bytes)")
            return True, f"File verified successfully at {p}", meta

        except Exception as e:
            logger.error(f"File verification failed for {p}: {e}")
            return False, f"Could not read saved file: {e}", {}


DOCUMENT_VERIFIER = DocumentVerifier()
