"""
Core Microsoft Word Automation Controller.
Provides robust win32com automation for Microsoft Word, managing documents,
typing, headings, paragraphs, bullet lists, formatting, reading, and saving.
"""

from __future__ import annotations

import logging
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import win32com.client
try:
    import pythoncom
except ImportError:
    pythoncom = None

from .word_config import (
    DOCUMENTS_DIR,
    INVALID_FILENAME_CHARS,
    PUNCTUATION_PATTERNS,
    WD_FORMAT_XML_DOCUMENT,
)

logger = logging.getLogger(__name__)


def _get_winword_desktop_windows() -> List[Dict[str, Any]]:
    """Query live WINWORD.EXE processes and their desktop MainWindowHandle."""
    try:
        import subprocess, json
        out = subprocess.check_output(
            [
                "powershell", "-NoProfile", "-Command",
                "Get-Process WINWORD -ErrorAction SilentlyContinue | Select-Object Id, MainWindowHandle, MainWindowTitle | ConvertTo-Json -Compress",
            ],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=5,
        ).strip()
        if not out:
            return []
        parsed = json.loads(out)
        if isinstance(parsed, dict):
            parsed = [parsed]
        return [
            {
                "pid": int(item.get("Id") or 0),
                "hwnd": int(item.get("MainWindowHandle") or 0),
                "title": str(item.get("MainWindowTitle") or ""),
            }
            for item in parsed
        ]
    except Exception:
        return []


def _find_word_hwnd(app: Any = None) -> int:
    """Locate the main Win32 window handle (HWND) for Microsoft Word."""
    for w in _get_winword_desktop_windows():
        if w.get("hwnd"):
            return int(w["hwnd"])
    if app is not None:
        try:
            if getattr(app, "Documents", None) and app.Documents.Count > 0 and getattr(app, "ActiveWindow", None):
                hwnd = int(app.ActiveWindow.Hwnd)
                if hwnd:
                    return hwnd
        except Exception:
            pass
    try:
        import win32gui
        opus = win32gui.FindWindow("OpusApp", None)
        if opus:
            return int(opus)
    except Exception:
        pass
    return 0


def activate_word_window(app: Any = None) -> Tuple[bool, Dict[str, Any]]:
    """
    Ensure Microsoft Word is visible, restored (not minimized), and brought to the foreground.
    Returns (verified, details_dict).
    """
    if os.environ.get("VA_ASSIST_TEST_MODE") == "1" or (app is not None and type(app).__name__ == "MockWordApplication"):
        return True, {"hwnd": 1, "visible": True, "minimized": False, "foreground_attempted": True, "mock": True}

    if app is None:
        return False, {"hwnd": 0, "visible": False, "minimized": False, "error": "Word COM application is None"}

    try:
        app.Visible = True
        try:
            # wdWindowStateMaximize = 1, wdWindowStateNormal = 0, wdWindowStateMinimize = 2
            if int(getattr(app, "WindowState", 1)) == 2:
                app.WindowState = 1
            else:
                app.WindowState = 1
        except Exception:
            pass
        try:
            if app.Documents.Count > 0:
                app.ActiveDocument.Activate()
                if getattr(app, "ActiveWindow", None):
                    app.ActiveWindow.Visible = True
                    if int(getattr(app.ActiveWindow, "WindowState", 1)) == 2:
                        app.ActiveWindow.WindowState = 1
        except Exception:
            pass
        try:
            app.Activate()
        except Exception:
            pass
    except Exception as e:
        return False, {"hwnd": 0, "visible": False, "minimized": False, "error": str(e)}

    try:
        import win32api
        import win32con
        import win32gui
        import win32process
        import psutil

        hwnd = _find_word_hwnd(app)
        desktop_wins = _get_winword_desktop_windows()
        proc_alive = bool(desktop_wins) or any(
            (p.info.get("name") or "").lower() == "winword.exe"
            for p in psutil.process_iter(["name"])
        )
        desktop_hwnd = next((w["hwnd"] for w in desktop_wins if w.get("hwnd")), 0)
        if not desktop_hwnd:
            return False, {"hwnd": 0, "visible": False, "minimized": False, "process_alive": proc_alive, "error": "Word process has no visible desktop MainWindowHandle"}
        target_hwnd = desktop_hwnd

        foreground_ok = False
        is_vis = bool(desktop_hwnd)
        is_min = False
        if win32gui.IsWindow(target_hwnd):
            if win32gui.IsIconic(target_hwnd):
                win32gui.ShowWindow(target_hwnd, win32con.SW_RESTORE)
            win32gui.ShowWindow(target_hwnd, win32con.SW_MAXIMIZE)

            try:
                win32gui.BringWindowToTop(target_hwnd)
                win32gui.SetForegroundWindow(target_hwnd)
                foreground_ok = True
            except Exception:
                try:
                    fg_hwnd = win32gui.GetForegroundWindow()
                    fg_tid = win32process.GetWindowThreadProcessId(fg_hwnd)[0] if fg_hwnd else 0
                    cur_tid = win32api.GetCurrentThreadId()
                    attached = False
                    if fg_tid and fg_tid != cur_tid:
                        win32process.AttachThreadInput(fg_tid, cur_tid, True)
                        attached = True
                    try:
                        win32gui.BringWindowToTop(target_hwnd)
                        win32gui.SetForegroundWindow(target_hwnd)
                        foreground_ok = True
                    finally:
                        if attached:
                            win32process.AttachThreadInput(fg_tid, cur_tid, False)
                except Exception:
                    foreground_ok = False
            is_vis = bool(win32gui.IsWindowVisible(target_hwnd))
            is_min = bool(win32gui.IsIconic(target_hwnd))

        verified = bool(proc_alive and target_hwnd and is_vis and not is_min)
        return verified, {
            "hwnd": target_hwnd,
            "visible": is_vis,
            "minimized": is_min,
            "process_alive": proc_alive,
            "foreground_attempted": True,
            "foreground_ok": foreground_ok,
        }
    except Exception as e:
        return False, {"hwnd": 0, "visible": False, "minimized": False, "error": str(e)}


def _co_init():
    """Defensive COM thread initialization."""
    if pythoncom is not None:
        try:
            pythoncom.CoInitialize()
        except Exception:
            pass


class WordController:
    """Control Microsoft Word via COM automation."""

    def __init__(self):
        self.word = None
        self.document = None
        self.active_file_path: Optional[str] = None

    def _ensure_com_init(self):
        _co_init()

    def get_or_create_app(self):
        """Obtain active Word application or launch a new instance."""
        self._ensure_com_init()

        # Check explicit test mode override
        if os.environ.get("VA_ASSIST_TEST_MODE") == "1":
            if self.word is None:
                from .mock_word_com import MockWordApplication
                self.word = MockWordApplication()
            return self.word

        if self.word is not None:
            try:
                # Test whether reference is alive
                _ = self.word.Visible
                return self.word
            except Exception:
                self.word = None

        # 1. Try to connect to existing Word instance
        try:
            self.word = win32com.client.GetActiveObject("Word.Application")
        except Exception:
            # 2. Launch visible desktop Word via winword.exe /w if not already running with a desktop window
            import subprocess, time
            desktop_wins = _get_winword_desktop_windows()
            if not any(w.get("hwnd") for w in desktop_wins):
                try:
                    subprocess.Popen(
                        ["powershell", "-NoProfile", "-Command", "Start-Process 'winword.exe' -ArgumentList '/w' -WindowStyle Normal"],
                        shell=False,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                except Exception:
                    pass
                deadline = time.time() + 8.0
                while time.time() < deadline:
                    time.sleep(0.5)
                    try:
                        self.word = win32com.client.GetActiveObject("Word.Application")
                        if any(w.get("hwnd") for w in _get_winword_desktop_windows()):
                            break
                    except Exception:
                        pass
            if self.word is None:
                try:
                    self.word = win32com.client.GetActiveObject("Word.Application")
                except Exception:
                    try:
                        self.word = win32com.client.DispatchEx("Word.Application")
                    except Exception as e:
                        raise RuntimeError(f"Failed to launch native Word.Application: {e}")

        try:
            self.word.Visible = True
            self.word.WindowState = 1
        except Exception:
            pass

        return self.word

    def verify_visible(self) -> Tuple[bool, Dict[str, Any]]:
        """Ensure Word has an active document and verify its desktop window is visible."""
        if self.word is None:
            return False, {"hwnd": 0, "visible": False, "error": "Word is not initialized"}
        return activate_word_window(self.word)

    def open_new_document(self) -> bool:
        """Launch Word and create a new blank document, ensuring desktop visibility."""
        app = self.get_or_create_app()
        try:
            self.document = app.Documents.Add()
            self.document.Activate()
            app.Visible = True
            try:
                app.WindowState = 1
            except Exception:
                pass
            self.active_file_path = None
            ok_vis, vis_info = activate_word_window(app)
            if not ok_vis:
                raise RuntimeError(f"Word window is not visible: {vis_info}")
            logger.info("New Microsoft Word blank document created and activated.")
            return True
        except Exception as e:
            logger.error(f"Error opening new document: {e}")
            raise

    def ensure_document(self) -> bool:
        """Ensure an active Word document exists and is visibly activated; reuse existing if open."""
        self._ensure_com_init()
        app = self.get_or_create_app()
        if self.document is not None:
            try:
                self.document.Activate()
                app.Visible = True
                ok_vis, _ = activate_word_window(app)
                if ok_vis:
                    return True
            except Exception:
                self.document = None

        # Check if Word already has any open documents
        try:
            if app.Documents.Count > 0:
                self.document = app.ActiveDocument
                self.document.Activate()
                try:
                    self.active_file_path = self.document.FullName
                except Exception:
                    self.active_file_path = None
                ok_vis, _ = activate_word_window(app)
                if ok_vis:
                    return True
        except Exception:
            pass

        return self.open_new_document()

    def is_document_open(self) -> bool:
        """Check if an active document COM object is alive."""
        if self.word is None or self.document is None:
            return False
        try:
            _ = self.document.Name
            return True
        except Exception:
            return False

    def type_text(self, text: str) -> None:
        """
        Type recognized speech into the active Word document with
        punctuation translation and paragraph support.
        """
        if not text or not text.strip():
            return

        self.ensure_document()
        self.document.Activate()

        spoken_command = text.strip().lower().rstrip(".!?")

        if spoken_command in ("new paragraph", "next paragraph"):
            self.word.Selection.TypeParagraph()
            return

        if spoken_command in ("new line", "next line"):
            self.word.Selection.TypeParagraph()
            return

        processed = text
        for pattern, replacement in PUNCTUATION_PATTERNS:
            processed = re.sub(pattern, replacement, processed, flags=re.IGNORECASE)

        # Split on explicit new paragraphs if created during punctuation conversion
        if "\n\n" in processed:
            parts = processed.split("\n\n")
            for i, part in enumerate(parts):
                clean_part = part.strip()
                if clean_part:
                    self.word.Selection.TypeText(clean_part + " ")
                if i < len(parts) - 1:
                    self.word.Selection.TypeParagraph()
        elif "\n" in processed:
            parts = processed.split("\n")
            for i, part in enumerate(parts):
                clean_part = part.strip()
                if clean_part:
                    self.word.Selection.TypeText(clean_part + " ")
                if i < len(parts) - 1:
                    self.word.Selection.TypeParagraph()
        else:
            self.word.Selection.TypeText(processed + " ")

        logger.debug(f"Typed into Word: {processed[:50]}...")

    def insert_heading(self, heading_text: str, level: int = 1) -> str:
        """
        Insert an actual Microsoft Word heading style, type heading text,
        insert a paragraph break, and return style to Normal.
        """
        if not heading_text or not heading_text.strip():
            return "No heading text provided."

        self.ensure_document()
        self.document.Activate()
        sel = self.word.Selection

        clean_text = heading_text.strip()
        style_name = f"Heading {level}" if level in (1, 2, 3) else "Title"

        try:
            sel.Style = style_name
        except Exception:
            # Fallback if localized style names differ
            sel.Font.Bold = True
            sel.Font.Size = 16 if level == 1 else 14

        sel.TypeText(clean_text)
        sel.TypeParagraph()

        # Reset subsequent text to Normal style
        try:
            sel.Style = "Normal"
            sel.Font.Bold = False
            sel.Font.Size = 11
        except Exception:
            sel.Font.Bold = False

        return f"Inserted {style_name}: {clean_text}"

    def insert_paragraph(self, text: str, style: str = "Normal") -> str:
        """Insert a distinct paragraph followed by a genuine paragraph break."""
        if not text or not text.strip():
            return "Empty text."

        self.ensure_document()
        self.document.Activate()
        sel = self.word.Selection

        try:
            sel.Style = style
        except Exception:
            pass

        sel.TypeText(text.strip())
        sel.TypeParagraph()

        return "Paragraph inserted."

    def insert_bullet_item(self, text: str) -> str:
        """Insert a bulleted list item."""
        self.ensure_document()
        self.document.Activate()
        sel = self.word.Selection
        try:
            sel.Range.ListFormat.ApplyBulletDefault()
        except Exception:
            pass
        sel.TypeText(text.strip())
        sel.TypeParagraph()
        return f"Added bullet: {text.strip()}"

    def insert_numbered_item(self, text: str) -> str:
        """Insert a numbered list item."""
        self.ensure_document()
        self.document.Activate()
        sel = self.word.Selection
        try:
            sel.Range.ListFormat.ApplyNumberDefault()
        except Exception:
            pass
        sel.TypeText(text.strip())
        sel.TypeParagraph()
        return f"Added numbered item: {text.strip()}"

    def get_full_document_text(self) -> str:
        """Extract full plain text content of the active document."""
        self.ensure_document()
        try:
            return str(self.document.Content.Text or "").strip()
        except Exception as err:
            logger.error(f"Failed to read document content: {err}")
            return ""

    def get_paragraphs(self) -> List[str]:
        """Return all non-empty paragraphs as a list of strings."""
        self.ensure_document()
        paragraphs = []
        try:
            for p in self.document.Paragraphs:
                t = str(p.Range.Text or "").strip()
                if t:
                    paragraphs.append(t)
        except Exception as e:
            logger.warning(f"Error enumerating paragraphs: {e}")
        return paragraphs

    def get_tables_data(self) -> List[List[List[str]]]:
        """Extract table contents as nested lists [tables[rows[cells]]]."""
        self.ensure_document()
        tables_data = []
        try:
            for tbl in self.document.Tables:
                table_rows = []
                for row in tbl.Rows:
                    row_cells = []
                    for cell in row.Cells:
                        text = str(cell.Range.Text or "").strip().rstrip("\r\x07")
                        row_cells.append(text)
                    table_rows.append(row_cells)
                tables_data.append(table_rows)
        except Exception as e:
            logger.debug(f"Table extraction error or no tables: {e}")
        return tables_data

    def replace_paragraph(self, index: int, new_text: str) -> bool:
        """Replace the content of a specific 1-based paragraph index."""
        self.ensure_document()
        try:
            count = self.document.Paragraphs.Count
            if 1 <= index <= count:
                p = self.document.Paragraphs(index)
                p.Range.Text = new_text.strip() + "\r"
                return True
            return False
        except Exception as e:
            logger.error(f"Failed to replace paragraph {index}: {e}")
            return False

    def replace_text(self, target: str, replacement: str) -> int:
        """Find and replace all occurrences of target string."""
        self.ensure_document()
        try:
            find = self.document.Content.Find
            find.ClearFormatting()
            find.Replacement.ClearFormatting()
            find.Execute(
                FindText=target,
                ReplaceWith=replacement,
                Replace=2,  # wdReplaceAll
                Forward=True,
                Wrap=1,      # wdFindContinue
            )
            return 1
        except Exception as e:
            logger.error(f"Find & replace failed: {e}")
            return 0

    def read_document_content(self, max_paragraphs: int = 5) -> str:
        """Extract and return text from the active document to read aloud."""
        self.ensure_document()
        try:
            paragraphs = self.get_paragraphs()
            if not paragraphs:
                return "The Word document is currently empty."
            sample = " ".join(paragraphs[:max_paragraphs])
            return sample
        except Exception as err:
            return f"Could not read document content: {err}"

    def apply_formatting(self, format_type: str) -> str:
        """Apply bold, italics, underline, heading, or bullet formatting to selection."""
        self.ensure_document()
        sel = self.word.Selection
        fmt = format_type.lower().strip()
        if "bold" in fmt:
            sel.Font.Bold = not sel.Font.Bold
            state = "on" if sel.Font.Bold else "off"
            return f"Bold formatting is {state}."
        elif "italic" in fmt:
            sel.Font.Italic = not sel.Font.Italic
            state = "on" if sel.Font.Italic else "off"
            return f"Italic formatting is {state}."
        elif "underline" in fmt:
            sel.Font.Underline = 1 if not sel.Font.Underline else 0
            state = "on" if sel.Font.Underline else "off"
            return f"Underline formatting is {state}."
        elif "heading 1" in fmt:
            try:
                sel.Style = "Heading 1"
            except Exception:
                sel.Font.Size = 16
                sel.Font.Bold = True
            return "Applied Heading 1 style."
        elif "heading 2" in fmt:
            try:
                sel.Style = "Heading 2"
            except Exception:
                sel.Font.Size = 14
                sel.Font.Bold = True
            return "Applied Heading 2 style."
        elif "heading" in fmt or "title" in fmt:
            try:
                sel.Style = "Heading 1"
            except Exception:
                sel.Font.Size = 18
                sel.Font.Bold = True
            return "Formatted selection as heading."
        elif "bullet" in fmt:
            sel.Range.ListFormat.ApplyBulletDefault()
            return "Applied bullet points."
        elif "number" in fmt:
            sel.Range.ListFormat.ApplyNumberDefault()
            return "Applied numbered list."
        elif "clear" in fmt:
            sel.ClearFormatting()
            try:
                sel.Style = "Normal"
            except Exception:
                pass
            return "Cleared formatting."
        return "Applied formatting."

    def open_existing_document(self, file_path_or_name: str) -> str:
        """Open an existing Word document by name or path."""
        app = self.get_or_create_app()
        target = Path(file_path_or_name).expanduser()
        if not target.is_file():
            search_dirs = [
                DOCUMENTS_DIR,
                Path.home() / "Desktop",
                Path.home() / "Downloads",
            ]
            found = False
            for sdir in search_dirs:
                candidate = sdir / target.name
                if not candidate.suffix:
                    candidate = candidate.with_suffix(".docx")
                if candidate.is_file():
                    target = candidate
                    found = True
                    break
            if not found:
                raise FileNotFoundError(f"Document not found: {file_path_or_name}")

        resolved_path = str(target.resolve())
        self.document = app.Documents.Open(resolved_path)
        self.document.Activate()
        self.active_file_path = resolved_path
        app.Visible = True
        return resolved_path

    def save_as_path(self, full_path: str) -> str:
        """Save the document to an exact verified path."""
        self.ensure_document()
        target_path = Path(full_path).resolve()
        target_path.parent.mkdir(parents=True, exist_ok=True)

        self.document.Activate()
        self.document.SaveAs2(
            str(target_path),
            FileFormat=WD_FORMAT_XML_DOCUMENT,
        )
        self.active_file_path = str(target_path)
        logger.info(f"Document saved to: {target_path}")
        return str(target_path)

    def save_document(self, save_folder=None, filename=None) -> str:
        """
        Save the current document to a specified folder and filename.
        Preserves existing signature and adds numbered filename fallback to avoid
        accidental overwrite if duplicate exists.
        """
        self.ensure_document()

        if save_folder is None:
            save_folder = DOCUMENTS_DIR

        folder = Path(save_folder).expanduser()
        folder.mkdir(parents=True, exist_ok=True)

        if not filename or not str(filename).strip():
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"VA_Assist_Document_{timestamp}"

        clean_filename = re.sub(INVALID_FILENAME_CHARS, "", str(filename)).strip().rstrip(".")
        if not clean_filename:
            raise ValueError("Please provide a valid file name.")

        if not clean_filename.lower().endswith(".docx"):
            clean_filename += ".docx"

        file_path = folder / clean_filename

        if file_path.exists():
            stem = file_path.stem
            suffix = file_path.suffix
            counter = 2
            while (folder / f"{stem} ({counter}){suffix}").exists():
                counter += 1
            file_path = folder / f"{stem} ({counter}){suffix}"

        return self.save_as_path(str(file_path))

    def close_document(self, save_changes: bool = False) -> None:
        """Safely close active document."""
        if self.document is not None:
            try:
                self.document.Close(SaveChanges=save_changes)
            except Exception as e:
                logger.warning(f"Error closing document: {e}")
            finally:
                self.document = None
                self.active_file_path = None
