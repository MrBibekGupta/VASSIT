"""Real Windows 11/10 Microsoft Notepad desktop automation controller."""

from __future__ import annotations

import ctypes
import os
import re
import shutil
import subprocess
import time
import uuid
from ctypes import wintypes
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import win32api
    import win32con
    import win32gui
    import win32process
    HAS_WIN32 = True
except Exception:
    win32api = None  # type: ignore
    win32con = None  # type: ignore
    win32gui = None  # type: ignore
    win32process = None  # type: ignore
    HAS_WIN32 = False


# Windows Known Folder GUIDs for OS-level folder resolution
_KNOWN_FOLDER_GUIDS = {
    "documents": "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}",
    "desktop": "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}",
    "downloads": "{374DE290-123F-4565-9164-39C4925E467B}",
}


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


def resolve_user_folder(folder_key: str) -> Optional[Path]:
    """Resolve Documents, Desktop, or Downloads using Windows Known Folder APIs."""
    key = (folder_key or "").strip().lower()
    if key not in _KNOWN_FOLDER_GUIDS:
        return None

    # Try SHGetKnownFolderPath on Windows
    if os.name == "nt":
        try:
            guid_obj = uuid.UUID(_KNOWN_FOLDER_GUIDS[key])
            g = _GUID()
            g.Data1, g.Data2, g.Data3 = guid_obj.fields[:3]
            for i, b in enumerate(guid_obj.bytes[8:]):
                g.Data4[i] = b
            p_path = ctypes.c_wchar_p()
            hr = ctypes.windll.shell32.SHGetKnownFolderPath(
                ctypes.byref(g), 0, None, ctypes.byref(p_path)
            )
            if hr == 0 and p_path.value:
                resolved = Path(p_path.value)
                ctypes.windll.ole32.CoTaskMemFree(p_path)
                if resolved.exists():
                    return resolved
        except Exception:
            pass

    fallback_map = {
        "documents": Path.home() / "Documents",
        "desktop": Path.home() / "Desktop",
        "downloads": Path.home() / "Downloads",
    }
    p = fallback_map.get(key)
    if p and p.exists():
        return p
    return p


def sanitize_filename(raw_name: str) -> str:
    """Sanitize a spoken filename for Windows and ensure a .txt extension."""
    cleaned = (raw_name or "").strip()
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    if not cleaned:
        return ""
    if cleaned.lower().endswith(".txt"):
        cleaned = cleaned[:-4].strip(" .")
    if not cleaned:
        return ""
    return f"{cleaned}.txt"


class NotepadController:
    """Controls the real Windows Notepad desktop application via Win32 APIs."""

    def __init__(self) -> None:
        self.active_hwnd: Optional[int] = None
        self.active_edit_hwnd: Optional[int] = None
        self.had_existing_content_on_open: bool = False

    def is_installed(self) -> bool:
        if shutil.which("notepad.exe"):
            return True
        sys_notepad = Path(os.environ.get("WINDIR", r"C:\Windows")) / "System32" / "notepad.exe"
        return sys_notepad.exists()

    def find_notepad_windows(self) -> List[int]:
        """Return visible top-level Notepad window handles."""
        if not HAS_WIN32:
            return []
        hwnds: List[int] = []

        def _cb(hwnd: int, _: Any) -> bool:
            try:
                if not (win32gui.IsWindow(hwnd) and win32gui.IsWindowVisible(hwnd)):
                    return True
                if win32gui.GetClassName(hwnd) != "Notepad":
                    return True
                # Skip owned tool/popup windows
                if win32gui.GetWindow(hwnd, win32con.GW_OWNER):
                    return True
                if not win32gui.IsIconic(hwnd):
                    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
                    if (right - left) < 100 or (bottom - top) < 100:
                        return True
                hwnds.append(hwnd)
            except Exception:
                pass
            return True

        try:
            win32gui.EnumWindows(_cb, None)
        except Exception:
            pass
        return hwnds

    def get_edit_controls(self, hwnd: int) -> List[int]:
        """Find RichEditD2DPT (Windows 11) or Edit (Windows 10) child controls."""
        if not HAS_WIN32 or not hwnd:
            return []
        rich_edits: List[int] = []
        classic_edits: List[int] = []

        def _cb(child: int, _: Any) -> bool:
            try:
                cls = win32gui.GetClassName(child)
                if cls == "RichEditD2DPT":
                    rich_edits.append(child)
                elif cls == "Edit":
                    classic_edits.append(child)
            except Exception:
                pass
            return True

        try:
            win32gui.EnumChildWindows(hwnd, _cb, None)
        except Exception:
            pass
        return rich_edits or classic_edits

    def _get_focused_child(self, hwnd: int) -> Optional[int]:
        """Use GetGUIThreadInfo to find the currently focused edit control in Notepad."""
        if not HAS_WIN32 or not hwnd:
            return None
        try:
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            tid, _ = win32process.GetWindowThreadProcessId(hwnd)

            class GUITHREADINFO(ctypes.Structure):
                _fields_ = [
                    ("cbSize", wintypes.DWORD),
                    ("flags", wintypes.DWORD),
                    ("hwndActive", wintypes.HWND),
                    ("hwndFocus", wintypes.HWND),
                    ("hwndCapture", wintypes.HWND),
                    ("hwndMenuOwner", wintypes.HWND),
                    ("hwndMoveSize", wintypes.HWND),
                    ("hwndCaret", wintypes.HWND),
                    ("rcCaret", wintypes.RECT),
                ]

            gti = GUITHREADINFO()
            gti.cbSize = ctypes.sizeof(GUITHREADINFO)
            if ctypes.windll.user32.GetGUIThreadInfo(tid, ctypes.byref(gti)):
                if gti.hwndFocus:
                    cls = win32gui.GetClassName(gti.hwndFocus)
                    if cls in ("RichEditD2DPT", "Edit"):
                        return int(gti.hwndFocus)
        except Exception:
            pass
        return None

    def activate_window(self, hwnd: Optional[int] = None) -> bool:
        """Restore and bring the Notepad window to the foreground when permitted."""
        target = hwnd or self.active_hwnd
        if not HAS_WIN32 or not target or not win32gui.IsWindow(target):
            return False
        try:
            if win32gui.IsIconic(target):
                win32gui.ShowWindow(target, win32con.SW_RESTORE)
                time.sleep(0.15)
            else:
                win32gui.ShowWindow(target, win32con.SW_SHOW)

            fg = win32gui.GetForegroundWindow()
            cur_tid = ctypes.windll.kernel32.GetCurrentThreadId()
            fg_tid = ctypes.windll.user32.GetWindowThreadProcessId(fg, None) if fg else 0
            target_tid = ctypes.windll.user32.GetWindowThreadProcessId(target, None)

            attached_fg = False
            attached_tgt = False
            try:
                if fg_tid and fg_tid != cur_tid:
                    attached_fg = bool(ctypes.windll.user32.AttachThreadInput(cur_tid, fg_tid, True))
                if target_tid and target_tid != cur_tid:
                    attached_tgt = bool(ctypes.windll.user32.AttachThreadInput(cur_tid, target_tid, True))
                win32gui.BringWindowToTop(target)
                win32gui.SetForegroundWindow(target)
            except Exception:
                pass
            finally:
                if attached_fg:
                    ctypes.windll.user32.AttachThreadInput(cur_tid, fg_tid, False)
                if attached_tgt:
                    ctypes.windll.user32.AttachThreadInput(cur_tid, target_tid, False)

            # If Windows foreground lock blocked SetForegroundWindow, retry with Alt-key unlock
            if win32gui.GetForegroundWindow() != target:
                try:
                    win32api.keybd_event(win32con.VK_MENU, 0, 0, 0)
                    win32api.keybd_event(win32con.VK_MENU, 0, win32con.KEYEVENTF_KEYUP, 0)
                    win32gui.SetWindowPos(
                        target,
                        win32con.HWND_TOP,
                        0,
                        0,
                        0,
                        0,
                        win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_SHOWWINDOW,
                    )
                    win32gui.SetForegroundWindow(target)
                except Exception:
                    pass

            return bool(
                win32gui.IsWindow(target)
                and win32gui.IsWindowVisible(target)
                and not win32gui.IsIconic(target)
            )
        except Exception:
            return False

    def verify_visible(self) -> bool:
        if not HAS_WIN32:
            return False
        target = self.active_hwnd
        if not target or not win32gui.IsWindow(target):
            wins = self.find_notepad_windows()
            if wins:
                target = wins[0]
                self.active_hwnd = target
            else:
                return False
        try:
            if not (win32gui.IsWindow(target) and win32gui.IsWindowVisible(target)):
                return False
            if win32gui.IsIconic(target):
                return False
            left, top, right, bottom = win32gui.GetWindowRect(target)
            if (right - left) < 100 or (bottom - top) < 100:
                return False
            return True
        except Exception:
            return False

    def verify_editor_ready(self, hwnd: Optional[int] = None) -> Optional[int]:
        """Verify that a valid Notepad editing control is accessible."""
        target = hwnd or self.active_hwnd
        if not HAS_WIN32 or not target or not win32gui.IsWindow(target):
            return None
        edits = self.get_edit_controls(target)
        focused = self._get_focused_child(target)
        edit_hwnd = focused or (edits[0] if edits else None)
        if edit_hwnd and win32gui.IsWindow(edit_hwnd):
            self.active_edit_hwnd = edit_hwnd
            return edit_hwnd
        return None

    def open_notepad(self) -> Dict[str, Any]:
        """Open or reuse a real visible Windows Notepad window with strict verification gate."""
        if not self.is_installed():
            return {"ok": False, "error": "I couldn't bring Notepad onto your screen. Please check the desktop application and try again."}

        existing = self.find_notepad_windows()
        if existing:
            hwnd = self.active_hwnd if (self.active_hwnd and self.active_hwnd in existing) else existing[0]
            self.active_hwnd = hwnd
            self.activate_window(hwnd)
            if not self.verify_visible():
                return {"ok": False, "error": "I couldn't bring Notepad onto your screen. Please check the desktop application and try again."}
            edit_hwnd = self.verify_editor_ready(hwnd)
            if not edit_hwnd:
                return {"ok": False, "error": "I couldn't bring Notepad onto your screen. Please check the desktop application and try again."}
            existing_text = self.get_text(edit_hwnd)
            title = win32gui.GetWindowText(hwnd) if HAS_WIN32 else "Notepad"
            has_prev = bool(existing_text.strip()) or (len(self.get_edit_controls(hwnd)) > 1) or (
                bool(title) and not title.lower().startswith("untitled") and title.lower() != "notepad"
            )
            self.had_existing_content_on_open = has_prev
            return {
                "ok": True,
                "reused": True,
                "hwnd": hwnd,
                "edit_hwnd": edit_hwnd,
                "title": title,
                "foreground": (win32gui.GetForegroundWindow() == hwnd) if HAS_WIN32 else False,
                "has_previous_document": has_prev,
            }

        try:
            if os.name == "nt":
                ctypes.windll.shell32.ShellExecuteW(None, "open", "notepad.exe", None, None, 1)
            else:
                subprocess.Popen(["notepad.exe"])
        except Exception:
            try:
                subprocess.Popen(["notepad.exe"])
            except Exception:
                return {"ok": False, "error": "I couldn't bring Notepad onto your screen. Please check the desktop application and try again."}

        deadline = time.time() + 6.0
        hwnd = None
        while time.time() < deadline:
            wins = self.find_notepad_windows()
            if wins:
                hwnd = wins[0]
                break
            time.sleep(0.2)

        if not hwnd:
            return {"ok": False, "error": "I couldn't bring Notepad onto your screen. Please check the desktop application and try again."}

        self.active_hwnd = hwnd
        self.activate_window(hwnd)
        if not self.verify_visible():
            return {"ok": False, "error": "I couldn't bring Notepad onto your screen. Please check the desktop application and try again."}
        edit_hwnd = None
        editor_deadline = time.time() + 2.5
        while time.time() < editor_deadline:
            edit_hwnd = self.verify_editor_ready(hwnd)
            if edit_hwnd:
                break
            time.sleep(0.15)
        if not edit_hwnd:
            return {"ok": False, "error": "I couldn't bring Notepad onto your screen. Please check the desktop application and try again."}
        existing_text = self.get_text(edit_hwnd)
        title = win32gui.GetWindowText(hwnd) if HAS_WIN32 else "Notepad"
        has_prev = bool(existing_text.strip()) or (len(self.get_edit_controls(hwnd)) > 1)
        self.had_existing_content_on_open = has_prev
        return {
            "ok": True,
            "reused": False,
            "hwnd": hwnd,
            "edit_hwnd": edit_hwnd,
            "title": title,
            "foreground": (win32gui.GetForegroundWindow() == hwnd) if HAS_WIN32 else False,
            "has_previous_document": has_prev,
        }

    def open_new_tab(self) -> Dict[str, Any]:
        """Create a genuinely new blank tab in the active Notepad window via Ctrl+N."""
        if not self.verify_visible():
            res = self.open_notepad()
            if not res.get("ok"):
                return res

        hwnd = self.active_hwnd
        assert hwnd is not None
        self.activate_window(hwnd)
        before_edits = set(self.get_edit_controls(hwnd))
        before_active = self.active_edit_hwnd

        # Send Ctrl+N if Notepad is foreground, otherwise fallback to launching a new tab via notepad.exe
        if HAS_WIN32 and win32gui.GetForegroundWindow() == hwnd:
            win32api.keybd_event(win32con.VK_CONTROL, 0, 0, 0)
            win32api.keybd_event(ord("N"), 0, 0, 0)
            time.sleep(0.05)
            win32api.keybd_event(ord("N"), 0, win32con.KEYEVENTF_KEYUP, 0)
            win32api.keybd_event(win32con.VK_CONTROL, 0, win32con.KEYEVENTF_KEYUP, 0)

        deadline = time.time() + 1.5
        new_edit: Optional[int] = None
        while time.time() < deadline:
            time.sleep(0.15)
            current_edits = self.get_edit_controls(hwnd)
            added = [e for e in current_edits if e not in before_edits]
            if added:
                new_edit = added[-1]
                break
            focused = self._get_focused_child(hwnd)
            if focused and focused != before_active:
                new_edit = focused
                break

        if not new_edit:
            # Windows 11 Notepad opens a new tab or a new Notepad window when invoked again
            before_wins = set(self.find_notepad_windows())
            try:
                subprocess.Popen(["notepad.exe"])
            except Exception:
                pass
            deadline2 = time.time() + 3.0
            while time.time() < deadline2:
                time.sleep(0.15)
                all_wins = self.find_notepad_windows()
                new_wins = [w for w in all_wins if w not in before_wins]
                if new_wins:
                    w = new_wins[-1]
                    w_edits = self.get_edit_controls(w)
                    w_focused = self._get_focused_child(w)
                    cand = w_focused or (w_edits[-1] if w_edits else None)
                    if cand:
                        self.active_hwnd = w
                        hwnd = w
                        new_edit = cand
                        break
                for w in all_wins:
                    current_edits = self.get_edit_controls(w)
                    added = [e for e in current_edits if e not in before_edits]
                    if added:
                        self.active_hwnd = w
                        hwnd = w
                        new_edit = added[-1]
                        break
                if new_edit:
                    break

        if not new_edit:
            # Fallback: if Notepad only had one empty tab and reused it cleanly
            current_edits = self.get_edit_controls(hwnd)
            focused = self._get_focused_child(hwnd)
            candidate = focused or (current_edits[-1] if current_edits else None)
            if candidate and self.get_text(candidate) == "":
                new_edit = candidate

        if not new_edit:
            return {"ok": False, "error": "Could not verify creation of a new blank Notepad tab."}

        self.active_edit_hwnd = new_edit
        return {
            "ok": True,
            "hwnd": hwnd,
            "edit_hwnd": new_edit,
            "text_length": len(self.get_text(new_edit)),
        }

    def focus_previous_document(self) -> Dict[str, Any]:
        """Focus the existing/previous Notepad document without overwriting it."""
        if not self.verify_visible():
            return {"ok": False, "error": "No open Notepad window was found."}

        hwnd = self.active_hwnd
        assert hwnd is not None
        self.activate_window(hwnd)
        edits = self.get_edit_controls(hwnd)
        if not edits:
            return {"ok": False, "error": "Could not locate a Notepad editing area."}

        # Prefer a non-empty tab if one exists
        chosen = None
        for e in edits:
            if self.get_text(e).strip():
                chosen = e
                break
        if chosen is None:
            chosen = self._get_focused_child(hwnd) or edits[0]

        current_text = self.get_text(chosen)
        if not current_text.strip() and not self.had_existing_content_on_open:
            return {
                "ok": False,
                "no_previous": True,
                "error": "There is no previous document with content open in Notepad.",
            }

        self.active_edit_hwnd = chosen
        return {
            "ok": True,
            "hwnd": hwnd,
            "edit_hwnd": chosen,
            "text_length": len(current_text),
        }

    def get_text(self, edit_hwnd: Optional[int] = None) -> str:
        """Read the exact live Unicode text from the Notepad edit control."""
        target = edit_hwnd or self.active_edit_hwnd
        if not HAS_WIN32 or not target or not win32gui.IsWindow(target):
            return ""
        try:
            length = win32gui.SendMessage(target, win32con.WM_GETTEXTLENGTH, 0, 0)
            if length <= 0:
                return ""
            buf = ctypes.create_unicode_buffer(length + 1)
            ctypes.windll.user32.SendMessageW(target, win32con.WM_GETTEXT, length + 1, buf)
            return buf.value
        except Exception:
            return ""

    def append_text(self, text: str) -> Dict[str, Any]:
        """Insert recognized speech into the active Notepad edit control and verify."""
        if not self.verify_visible():
            return {"ok": False, "error": "Notepad window is not open or visible."}

        target = self.active_edit_hwnd
        if not target or not win32gui.IsWindow(target):
            edits = self.get_edit_controls(self.active_hwnd)  # type: ignore[arg-type]
            target = self._get_focused_child(self.active_hwnd) or (edits[-1] if edits else None)  # type: ignore[arg-type]
            self.active_edit_hwnd = target

        if not target or not win32gui.IsWindow(target):
            return {"ok": False, "error": "Active Notepad editing area could not be found."}

        raw = (text or "").strip()
        if not raw:
            return {"ok": True, "inserted": "", "text": self.get_text(target)}

        before = self.get_text(target)
        to_insert = raw
        if before and not before.endswith((" ", "\n", "\r", "\t")):
            to_insert = " " + raw

        for ch in to_insert:
            if ch == "\n":
                ctypes.windll.user32.PostMessageW(target, win32con.WM_CHAR, 13, 0)
            else:
                ctypes.windll.user32.PostMessageW(target, win32con.WM_CHAR, ord(ch), 0)

        # Wait briefly and verify text appeared in the edit control
        deadline = time.time() + 1.5
        after = before
        while time.time() < deadline:
            time.sleep(0.08)
            after = self.get_text(target)
            if len(after) >= len(before) + len(to_insert.strip()):
                break

        if raw not in after:
            return {
                "ok": False,
                "error": "Text was sent to Notepad, but could not be verified in the editor.",
            }

        return {"ok": True, "inserted": to_insert, "text": after}

    def save_document(
        self,
        folder_key: str,
        filename: str,
        overwrite: bool = False,
    ) -> Dict[str, Any]:
        """Save the active Notepad content to a .txt file and independently verify it."""
        if not self.verify_visible():
            return {"ok": False, "error": "Notepad window is not open or visible."}

        folder = resolve_user_folder(folder_key)
        if not folder or not folder.exists():
            return {"ok": False, "error": f"Save location '{folder_key}' could not be found."}

        safe_name = sanitize_filename(filename)
        if not safe_name:
            return {"ok": False, "error": "Invalid filename provided."}

        content = self.get_text(self.active_edit_hwnd)
        if not content.strip():
            return {"ok": False, "empty": True, "error": "The Notepad document is empty."}

        target_path = folder / safe_name
        if target_path.exists() and not overwrite:
            return {
                "ok": False,
                "conflict": True,
                "path": str(target_path),
                "filename": safe_name,
            }

        normalized_content = content.replace("\r\n", "\n").replace("\r", "\n")
        try:
            target_path.write_bytes(normalized_content.encode("utf-8"))
        except Exception as exc:
            return {"ok": False, "error": f"Could not write file: {exc}"}

        # Independent verification
        if not target_path.exists() or target_path.suffix.lower() != ".txt":
            return {"ok": False, "error": "Saved file verification failed: file missing or wrong extension."}

        size = target_path.stat().st_size
        if size <= 0:
            return {"ok": False, "error": "Saved file verification failed: file size is 0 bytes."}

        try:
            read_back = target_path.read_bytes().decode("utf-8")
        except Exception as exc:
            return {"ok": False, "error": f"Saved file verification failed while reading back: {exc}"}

        if read_back.replace("\r\n", "\n").replace("\r", "\n") != normalized_content:
            return {"ok": False, "error": "Saved file verification failed: content mismatch."}

        return {
            "ok": True,
            "path": str(target_path),
            "filename": safe_name,
            "size": size,
            "content": read_back,
        }


class MockNotepadController:
    """In-memory test controller used ONLY in automated unit tests."""

    def __init__(self, tmp_root: Optional[Path] = None) -> None:
        self.visible = False
        self.tabs: List[Dict[str, Any]] = []
        self.active_tab_idx: int = -1
        self.tmp_root = tmp_root
        self.installed = True

    def is_installed(self) -> bool:
        return self.installed

    def verify_visible(self) -> bool:
        return self.visible

    def open_notepad(self) -> Dict[str, Any]:
        if not self.installed:
            return {"ok": False, "error": "Microsoft Notepad is not installed on this system."}
        self.visible = True
        if not self.tabs:
            self.tabs.append({"title": "Untitled", "text": ""})
            self.active_tab_idx = 0
        has_prev = any(t["text"].strip() for t in self.tabs)
        return {"ok": True, "reused": len(self.tabs) > 1, "has_previous_document": has_prev}

    def open_new_tab(self) -> Dict[str, Any]:
        if not self.visible:
            self.open_notepad()
        self.tabs.append({"title": "Untitled", "text": ""})
        self.active_tab_idx = len(self.tabs) - 1
        return {"ok": True, "tab_index": self.active_tab_idx, "text_length": 0}

    def focus_previous_document(self) -> Dict[str, Any]:
        for idx, t in enumerate(self.tabs):
            if t["text"].strip():
                self.active_tab_idx = idx
                return {"ok": True, "tab_index": idx, "text_length": len(t["text"])}
        return {"ok": False, "no_previous": True, "error": "There is no previous document with content open in Notepad."}

    def get_text(self, edit_hwnd: Optional[int] = None) -> str:
        if 0 <= self.active_tab_idx < len(self.tabs):
            return self.tabs[self.active_tab_idx]["text"]
        return ""

    def append_text(self, text: str) -> Dict[str, Any]:
        if not self.visible or self.active_tab_idx < 0:
            return {"ok": False, "error": "Notepad window is not open or visible."}
        raw = (text or "").strip()
        if not raw:
            return {"ok": True, "inserted": "", "text": self.get_text()}
        before = self.tabs[self.active_tab_idx]["text"]
        to_insert = (" " + raw) if (before and not before.endswith((" ", "\n"))) else raw
        self.tabs[self.active_tab_idx]["text"] = before + to_insert
        return {"ok": True, "inserted": to_insert, "text": self.get_text()}

    def save_document(self, folder_key: str, filename: str, overwrite: bool = False) -> Dict[str, Any]:
        if not self.visible:
            return {"ok": False, "error": "Notepad window is not open or visible."}
        folder = (self.tmp_root / folder_key) if self.tmp_root else resolve_user_folder(folder_key)
        if not folder:
            return {"ok": False, "error": f"Save location '{folder_key}' could not be found."}
        folder.mkdir(parents=True, exist_ok=True)
        safe_name = sanitize_filename(filename)
        if not safe_name:
            return {"ok": False, "error": "Invalid filename provided."}
        content = self.get_text()
        if not content.strip():
            return {"ok": False, "empty": True, "error": "The Notepad document is empty."}
        target_path = folder / safe_name
        if target_path.exists() and not overwrite:
            return {"ok": False, "conflict": True, "path": str(target_path), "filename": safe_name}
        target_path.write_text(content, encoding="utf-8")
        read_back = target_path.read_text(encoding="utf-8")
        if read_back != content:
            return {"ok": False, "error": "Saved file verification failed: content mismatch."}
        self.tabs[self.active_tab_idx]["title"] = safe_name
        return {"ok": True, "path": str(target_path), "filename": safe_name, "size": target_path.stat().st_size, "content": read_back}


NOTEPAD_CONTROLLER = (
    MockNotepadController()
    if os.environ.get("VA_ASSIST_TEST_MODE") == "1"
    else NotepadController()
)
