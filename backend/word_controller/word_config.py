"""
Word Controller Configuration & Constants.
Defines paths, COM values, supported styles, and service identifiers.
"""

from pathlib import Path
import re

SERVICE_WORD = "microsoft_word"
SERVICE_WORD_SHORT = "Word"
SERVICE_WORD_NAME = "Microsoft Word Assistant"

# Workspace directory
WORKSPACE_DIR = Path(__file__).resolve().parent.parent

# Standard storage locations for documents with safe writability fallback
def _get_writable_dir(candidate: Path, fallback_name: str) -> Path:
    try:
        candidate.mkdir(parents=True, exist_ok=True)
        test_file = candidate / f".perm_{int(time.time())}"
        with open(test_file, "w") as f:
            f.write("ok")
        test_file.unlink(missing_ok=True)
        return candidate
    except Exception:
        fallback = WORKSPACE_DIR / fallback_name
        try:
            fallback.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        return fallback

import time
DOCUMENTS_DIR = _get_writable_dir(Path.home() / "Documents", "documents")
DESKTOP_DIR = _get_writable_dir(Path.home() / "Desktop", "desktop")
DOWNLOADS_DIR = _get_writable_dir(Path.home() / "Downloads", "downloads")

STANDARD_SEARCH_DIRS = [DOCUMENTS_DIR, DESKTOP_DIR, DOWNLOADS_DIR]

# Recovery & Autosave storage inside workspace
RECOVERY_DIR = WORKSPACE_DIR / "word_recovery"

# Ensure recovery directory exists
try:
    RECOVERY_DIR.mkdir(parents=True, exist_ok=True)
except Exception:
    pass

# Windows invalid characters for file names: <>:"/\|?* and control characters
INVALID_FILENAME_CHARS = r'[<>:"/\\|?*\x00-\x1f]'

# Microsoft Word COM Constants
WD_FORMAT_XML_DOCUMENT = 16  # .docx format
WD_STYLE_NORMAL = -1
WD_STYLE_HEADING_1 = -2
WD_STYLE_HEADING_2 = -3
WD_STYLE_HEADING_3 = -4
WD_STYLE_TITLE = -63
WD_STYLE_SUBTITLE = -75

# Spoken Punctuation Mapping
PUNCTUATION_PATTERNS = [
    (r"\bnew paragraph\b", "\n\n"),
    (r"\bnew line\b", "\n"),
    (r"\bcomma\b", ","),
    (r"\bperiod\b", "."),
    (r"\bfull stop\b", "."),
    (r"\bquestion mark\b", "?"),
    (r"\bexclamation mark\b", "!"),
    (r"\bcolon\b", ":"),
    (r"\bsemicolon\b", ";"),
    (r"\bopen quote\b", '"'),
    (r"\bclose quote\b", '"'),
    (r"\bopen parenthesis\b", "("),
    (r"\bclose parenthesis\b", ")"),
    (r"\bhyphen\b", "-"),
    (r"\bdash\b", " - "),
]
