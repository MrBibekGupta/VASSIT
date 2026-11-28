"""
Excel Autosave & Recovery Manager.
Maintains automatic recovery copies in the excel_recovery directory, ensuring
in-progress work is never lost when switching services or encountering crashes.
"""

from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .excel_config import RECOVERY_DIR
from .excel_controller import ExcelController

logger = logging.getLogger(__name__)


class ExcelAutosave:
    """Handles automatic saving and recovery of spreadsheet drafts."""

    def __init__(self, recovery_dir: Optional[Path] = None):
        self.recovery_dir = recovery_dir or RECOVERY_DIR
        try:
            self.recovery_dir.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass

    def save_recovery_draft(self, ec: ExcelController, topic: str = "",
                            workflow_state: str = "IN_PROGRESS") -> Optional[str]:
        """Save a timestamped recovery workbook and metadata sidecar."""
        if not ec.workbook:
            return None

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_topic = "".join(c for c in (topic or "spreadsheet") if c.isalnum() or c in ("-", "_"))[:30]
        base_name = f"excel_recovery_{safe_topic}_{timestamp}"
        draft_path = self.recovery_dir / f"{base_name}.xlsx"

        try:
            saved_path = ec.save_workbook(save_folder=self.recovery_dir, filename=f"{base_name}.xlsx")
            
            # Save JSON metadata sidecar
            meta_path = self.recovery_dir / f"{base_name}.json"
            meta_data = {
                "topic": topic,
                "workflow_state": workflow_state,
                "timestamp": time.time(),
                "created_at": datetime.now().isoformat(),
                "draft_path": str(saved_path),
                "original_file": ec.active_file_path,
            }
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump(meta_data, f, indent=2)

            logger.info(f"[ExcelAutosave] Saved recovery draft: {saved_path}")
            return str(saved_path)
        except Exception as e:
            logger.error(f"[ExcelAutosave] Failed to save recovery draft: {e}")
            return None

    def list_recovery_drafts(self) -> List[Dict[str, Any]]:
        """List all available recovery drafts ordered by recency."""
        drafts = []
        if not self.recovery_dir.is_dir():
            return drafts

        for meta_file in sorted(self.recovery_dir.glob("excel_recovery_*.json"), key=os.path.getmtime, reverse=True):
            try:
                with open(meta_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    drafts.append(data)
            except Exception:
                pass
        return drafts

    def restore_recovery_draft(self, draft_path: str, ec: ExcelController) -> Tuple[bool, str]:
        """Restore workbook from a recovery draft file."""
        p = Path(draft_path)
        if not p.is_file():
            return False, f"Recovery draft not found: {draft_path}"
        try:
            ec.open_existing_workbook(str(p.resolve()))
            return True, f"Restored recovery draft from {p.name}."
        except Exception as e:
            return False, f"Could not restore draft: {e}"


EXCEL_AUTOSAVE = ExcelAutosave()
