"""
Document Autosave and Crash Recovery for Microsoft Word Assistant.
Periodically maintains separate recovery drafts in ~/.va_assist/word_recovery/
without overwriting user original files, enabling seamless session restoration.
"""

from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .word_config import RECOVERY_DIR
from .word_controller import WordController

logger = logging.getLogger(__name__)


class DocumentAutosave:
    """Manages separate recovery snapshots and draft restoration."""

    def __init__(self, recovery_dir: Path = RECOVERY_DIR):
        self.recovery_dir = recovery_dir
        try:
            self.recovery_dir.mkdir(parents=True, exist_ok=True)
        except Exception:
            # Fallback to local recovery inside current directory
            self.recovery_dir = Path("word_recovery")
            try:
                self.recovery_dir.mkdir(parents=True, exist_ok=True)
            except Exception:
                pass
        self.last_save_time: float = 0.0
        self.has_unsaved_changes: bool = False
        self.current_draft_id: Optional[str] = None

    def mark_dirty(self):
        """Record that document has new uncommitted changes."""
        self.has_unsaved_changes = True

    def mark_clean(self):
        """Record that document is synchronized and saved."""
        self.has_unsaved_changes = False

    def save_recovery_draft(
        self,
        wc: WordController,
        topic: str = "",
        workflow_state: str = "",
        paragraphs: Optional[List[str]] = None,
    ) -> Optional[str]:
        """
        Create a dedicated recovery copy of the current document state
        and metadata. Does NOT modify the user's working document path.
        """
        if not wc.is_document_open():
            return None

        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            if not self.current_draft_id:
                self.current_draft_id = f"draft_{int(time.time())}"

            draft_docx = self.recovery_dir / f"{self.current_draft_id}_{timestamp}.docx"
            draft_meta = self.recovery_dir / f"{self.current_draft_id}_meta.json"

            # 1. Save document copy via Word COM SaveCopyAs if supported, or extract content
            try:
                # SaveCopyAs creates a separate copy without changing the active document
                wc.document.SaveCopyAs(str(draft_docx.resolve()))
            except Exception as e:
                logger.debug(f"SaveCopyAs not available: {e}; saving text backup.")
                content_text = "\n\n".join(paragraphs or wc.get_paragraphs())
                with open(draft_docx.with_suffix(".txt"), "w", encoding="utf-8") as f:
                    f.write(content_text)

            # 2. Write metadata
            meta_data = {
                "draft_id": self.current_draft_id,
                "timestamp": time.time(),
                "created_str": timestamp,
                "topic": topic,
                "workflow_state": workflow_state,
                "active_file_path": wc.active_file_path,
                "paragraphs_count": len(paragraphs or wc.get_paragraphs()),
                "draft_file": str(draft_docx.resolve()),
            }
            with open(draft_meta, "w", encoding="utf-8") as mf:
                json.dump(meta_data, mf, indent=2)

            self.last_save_time = time.time()
            self.has_unsaved_changes = False
            logger.info(f"Autosave: Recovery draft created at {draft_docx}")
            return str(draft_docx.resolve())

        except Exception as e:
            logger.error(f"Autosave recovery draft failed: {e}")
            return None

    def get_latest_recovery_draft(self) -> Optional[Dict[str, Any]]:
        """Find the newest recovery metadata file."""
        meta_files = list(self.recovery_dir.glob("*_meta.json"))
        if not meta_files:
            return None

        meta_files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        latest_meta_path = meta_files[0]
        try:
            with open(latest_meta_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to read recovery metadata {latest_meta_path}: {e}")
            return None

    def cleanup_old_drafts(self, max_age_days: int = 7):
        """Remove recovery files older than max_age_days."""
        now = time.time()
        for p in self.recovery_dir.iterdir():
            if p.is_file():
                try:
                    if now - p.stat().st_mtime > (max_age_days * 86400):
                        p.unlink(missing_ok=True)
                except Exception:
                    pass


DOCUMENT_AUTOSAVE = DocumentAutosave()
