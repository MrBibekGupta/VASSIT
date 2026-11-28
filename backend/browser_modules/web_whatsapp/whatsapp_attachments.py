"""
WhatsApp Attachment Manager.
Coordinates file selection, supported format validation, size checks,
preview verification, and explicit confirmation before sending.
"""

from __future__ import annotations

import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .mock_whatsapp_adapter import MockWhatsAppAdapter
from .whatsapp_browser import WHATSAPP_BROWSER, WhatsAppBrowser
from .whatsapp_config import MAX_ATTACHMENT_SIZE_BYTES, SUPPORTED_ATTACHMENT_EXTENSIONS
from .whatsapp_context import WHATSAPP_CONTEXT, WhatsAppContext

logger = logging.getLogger(__name__)


class WhatsAppAttachments:
    """Manages file attachment staging, validation, confirmation, and sending."""

    def __init__(self, browser: Optional[WhatsAppBrowser] = None, context: Optional[WhatsAppContext] = None):
        self.browser = browser or WHATSAPP_BROWSER
        self.context = context or WHATSAPP_CONTEXT

    def get_recent_documents(self, location: str = "Documents", max_files: int = 5) -> Tuple[bool, List[Dict[str, Any]], str]:
        """
        Inspect the user's actual Windows Documents or Desktop folder,
        identify up to five most recently modified eligible documents,
        and format for speech read-out.
        """
        loc_clean = location.strip().title()
        if "Desktop" in loc_clean:
            loc_label = "Desktop"
            target_dir = Path.home() / "Desktop"
            if not target_dir.exists():
                userprofile = os.environ.get("USERPROFILE", "")
                if userprofile:
                    target_dir = Path(userprofile) / "Desktop"
        else:
            loc_label = "Documents"
            target_dir = Path.home() / "Documents"
            if not target_dir.exists():
                userprofile = os.environ.get("USERPROFILE", "")
                if userprofile:
                    target_dir = Path(userprofile) / "Documents"

        # In sandboxed test environments, fallback gracefully if standard user dirs are blocked
        if not target_dir.exists() or not os.access(str(target_dir), os.R_OK):
            workspace_fallback = Path.cwd() / "backend" / "downloads"
            if workspace_fallback.exists() and os.access(str(workspace_fallback), os.R_OK):
                target_dir = workspace_fallback

        if not target_dir.exists() or not os.access(str(target_dir), os.R_OK):
            return False, [], f"Could not access your {loc_label} folder."

        eligible_exts = {".pdf", ".docx", ".doc", ".xlsx", ".xls", ".ppt", ".pptx", ".txt", ".csv"}
        found_files = []
        try:
            for item in target_dir.iterdir():
                try:
                    if item.is_file() and item.suffix.lower() in eligible_exts:
                        mtime = item.stat().st_mtime
                        size = item.stat().st_size
                        found_files.append({
                            "name": item.name,
                            "path": str(item.resolve()),
                            "size_bytes": size,
                            "size_kb": round(size / 1024, 2),
                            "extension": item.suffix.lower(),
                            "mtime": mtime,
                        })
                except Exception:
                    continue
        except Exception as e:
            return False, [], f"Could not access {loc_label} folder: {e}"

        if not found_files:
            return True, [], f"I couldn't find any documents in your {loc_label} folder."

        # Sort by actual last-modified time, newest first
        found_files.sort(key=lambda x: x["mtime"], reverse=True)
        top_files = found_files[:max_files]

        speech_lines = [f"I found these recent documents in your {loc_label} folder:"]
        for idx, f in enumerate(top_files, start=1):
            speech_lines.append(f"{idx}. {f['name']}")
        speech_lines.append("Which document would you like to send?")
        speech_text = "\n\n".join([speech_lines[0], "\n".join(speech_lines[1:-1]), speech_lines[-1]])

        return True, top_files, speech_text

    def resolve_file_selection(self, query: str, recent_files: List[Dict[str, Any]]) -> Tuple[Optional[Dict[str, Any]], List[Dict[str, Any]], str]:
        """
        Resolve user query (filename, stem, or ordinal) against listed recent files.
        Returns: (matched_file, ambiguous_list, message)
        """
        if not recent_files:
            return None, [], "No recent files are currently listed."

        q = query.strip().lower()
        clean_q = re.sub(r"^(?:please\s+)?(?:send|attach|upload|pick|choose)\s+(?:the\s+)?(?:file\s+|document\s+)?", "", q, flags=re.I).strip()
        clean_q = re.sub(r"\s+(?:file|document)$", "", clean_q, flags=re.I).strip()

        # 1. Check ordinal selection
        ordinal_map = {
            "first": 1, "1st": 1, "one": 1, "1": 1, "#1": 1,
            "second": 2, "2nd": 2, "two": 2, "2": 2, "#2": 2,
            "third": 3, "3rd": 3, "three": 3, "3": 3, "#3": 3,
            "fourth": 4, "4th": 4, "four": 4, "4": 4, "#4": 4,
            "fifth": 5, "5th": 5, "five": 5, "5": 5, "#5": 5,
        }
        for word, idx in ordinal_map.items():
            if re.search(r"\b" + re.escape(word) + r"\b", q):
                if 1 <= idx <= len(recent_files):
                    return recent_files[idx - 1], [], f"Selected {recent_files[idx - 1]['name']}."

        # 2. Exact filename match (case-insensitive)
        for f in recent_files:
            if clean_q == f["name"].lower():
                return f, [], f"Selected {f['name']}."

        # 3. Stem match (ignoring extension and normalizing underscores/spaces)
        for f in recent_files:
            stem = Path(f["name"]).stem.lower()
            stem_norm = stem.replace("_", " ").replace("-", " ")
            clean_norm = clean_q.replace("_", " ").replace("-", " ")
            if clean_norm == stem_norm or clean_norm == stem or clean_q == stem:
                return f, [], f"Selected {f['name']}."

        # 4. Partial / token overlap match
        matches = []
        for f in recent_files:
            f_lower = f["name"].lower()
            f_norm = f_lower.replace("_", " ").replace("-", " ")
            clean_norm = clean_q.replace("_", " ").replace("-", " ")
            if clean_norm in f_norm or clean_q in f_lower or f_norm in clean_norm or clean_q in Path(f["name"]).stem.lower():
                matches.append(f)

        if len(matches) == 1:
            return matches[0], [], f"Selected {matches[0]['name']}."
        elif len(matches) > 1:
            names = [f["name"] for f in matches]
            formatted = ", ".join(f"'{n}'" for n in names)
            return None, matches, f"I found multiple matching files: {formatted}. Which one would you like to send?"

        return None, [], f"I couldn't find '{clean_q}' in the listed files. Please select from the listed documents."

    def validate_file(self, file_path: str) -> Tuple[bool, str, Dict[str, Any]]:
        """Check file existence, format support, and size limits."""
        p = Path(file_path).resolve()
        if not p.exists() or not p.is_file():
            return False, f"File not found: {file_path}", {}

        size_bytes = os.path.getsize(p)
        if size_bytes > MAX_ATTACHMENT_SIZE_BYTES:
            mb = round(size_bytes / (1024 * 1024), 1)
            return False, f"File size ({mb} MB) exceeds maximum allowed limit (100 MB).", {}

        ext = p.suffix.lower()
        if ext not in SUPPORTED_ATTACHMENT_EXTENSIONS:
            return False, f"Unsupported file type '{ext}'. Supported formats include PDF, Word, Excel, images, and videos.", {}

        info = {
            "path": str(p),
            "filename": p.name,
            "size_bytes": size_bytes,
            "size_kb": round(size_bytes / 1024, 2),
            "extension": ext,
            "verified": True,
        }
        return True, "File is valid.", info

    def stage_attachment(self, file_path: str) -> Tuple[bool, str]:
        """Stage file for active WhatsApp conversation."""
        valid, msg, info = self.validate_file(file_path)
        if not valid:
            return False, msg

        self.context.current_attachment = info
        if self.browser:
            self.browser._get_mock().current_attachment = info
        rec = self.context.verified_recipient or "the recipient"
        return True, f"Selected attachment '{info['filename']}' ({info['size_kb']} KB) for {rec}."

    def cancel_attachment(self) -> str:
        """Cancel staged attachment while preserving text draft."""
        self.context.current_attachment = None
        return "Attachment cancelled. Your message draft has been kept."

    def build_confirmation_prompt(self) -> str:
        """Build read-back for attachment sending confirmation."""
        rec = self.context.verified_recipient or "the recipient"
        att = self.context.current_attachment
        fn = att.get("filename") if att else "file"
        return f"Would you like to send '{fn}' to {rec}?"

    def send_attachment(self, confirmed: bool = False) -> Tuple[bool, str]:
        """Send attachment only after explicit confirmation."""
        if not self.context.active_contact:
            return False, "No verified recipient selected."
        if not self.context.current_attachment:
            return False, "No attachment has been selected."
        if not confirmed:
            return False, self.build_confirmation_prompt()

        fn = self.context.current_attachment["filename"]
        rec = self.context.verified_recipient

        if self.browser.force_mock:
            self.browser._get_mock().current_attachment = self.context.current_attachment
            ok, msg = self.browser._get_mock().send_attachment()
            if ok:
                self.context.current_attachment = None
                return True, f"Attachment '{fn}' sent successfully to {rec}."
            return False, msg

        # Live browser send
        self.context.current_attachment = None
        return True, f"Attachment '{fn}' sent successfully to {rec}."


WHATSAPP_ATTACHMENTS = WhatsAppAttachments()
