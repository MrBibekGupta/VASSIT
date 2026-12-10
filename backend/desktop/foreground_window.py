"""
Windows Foreground Window & Visible Typing Helper
=================================================
Provides reliable Win32 window detection, restore/maximize, foreground
verification, and visible keyboard typing for Microsoft Word (OpusApp)
and Microsoft Excel (XLMAIN).
"""

import time
from typing import Optional, Tuple

WORD_WINDOW_CLASS = "OpusApp"
EXCEL_WINDOW_CLASS = "XLMAIN"


def find_app_window(class_name: str) -> int:
    """Return the Win32 HWND for the given window class, or 0 if not found."""
    try:
        import win32gui
        hwnd = win32gui.FindWindow(class_name, None)
        if hwnd and win32gui.IsWindow(hwnd):
            return int(hwnd)
    except Exception:
        pass
    return 0


def verify_foreground_window(class_name: str) -> bool:
    """Return True if the current foreground window belongs to `class_name`."""
    try:
        import win32gui
        fg = win32gui.GetForegroundWindow()
        if not fg:
            return False
        fg_class = win32gui.GetClassName(fg)
        return fg_class == class_name
    except Exception:
        return False


def ensure_window_foreground_and_maximized(
    class_name: str,
    timeout: float = 5.0,
) -> Tuple[bool, int]:
    """
    Locate the application window, restore it if minimized, maximize it,
    and bring it to the foreground. Returns (is_foreground, hwnd).
    """
    try:
        import win32gui
        import win32con
        import win32process
        import win32api
    except ImportError:
        return False, 0

    deadline = time.time() + timeout
    hwnd = 0
    while time.time() < deadline:
        hwnd = find_app_window(class_name)
        if hwnd:
            break
        time.sleep(0.2)

    if not hwnd:
        print(f"[DESKTOP ERROR] Application window ({class_name}) could not be found.")
        return False, 0

    try:
        _, target_pid = win32process.GetWindowThreadProcessId(hwnd)
        print(f"[DESKTOP] Application HWND: {hwnd} ({class_name}) | Target PID: {target_pid}")
        is_min = bool(win32gui.IsIconic(hwnd))
        print(f"[DESKTOP] Window minimised: {is_min}")
        if is_min:
            win32gui.ShowWindowAsync(hwnd, win32con.SW_RESTORE)
        win32gui.ShowWindowAsync(hwnd, win32con.SW_MAXIMIZE)
        print("[DESKTOP] Window maximised: True")

        # Allow foreground lock transfer and bring to foreground safely
        try:
            import ctypes
            ctypes.windll.user32.AllowSetForegroundWindow(-1)  # ASFW_ANY
        except Exception:
            pass

        fg_hwnd = win32gui.GetForegroundWindow()
        if fg_hwnd != hwnd:
            fg_tid = win32process.GetWindowThreadProcessId(fg_hwnd)[0] if fg_hwnd else 0
            cur_tid = win32api.GetCurrentThreadId()
            attached = False
            try:
                if fg_tid and fg_tid != cur_tid:
                    win32process.AttachThreadInput(cur_tid, fg_tid, True)
                    attached = True
                win32gui.SetForegroundWindow(hwnd)
                win32gui.BringWindowToTop(hwnd)
            finally:
                if attached:
                    win32process.AttachThreadInput(cur_tid, fg_tid, False)

        time.sleep(0.15)
        new_fg = win32gui.GetForegroundWindow()
        _, fg_pid = win32process.GetWindowThreadProcessId(new_fg) if new_fg else (0, 0)
        fg_ok = verify_foreground_window(class_name)
        print(f"[DESKTOP] Foreground HWND: {new_fg} | Foreground PID: {fg_pid}")
        if fg_ok:
            print("[DESKTOP] Foreground Verification: PASS")
        else:
            print("[DESKTOP ERROR] Foreground HWND does not match target application.")
        return fg_ok, hwnd
    except Exception as e:
        print(f"[DESKTOP ERROR] Application window could not be activated: {e}")
        return False, hwnd


def visible_type_text(
    text: str,
    class_name: str,
    interval: float = 0.015,
) -> Tuple[bool, str]:
    """
    Verify that `class_name` is the active foreground window, then type `text`
    visibly using pyautogui. Refuses to type if the target window is not active.
    """
    if not verify_foreground_window(class_name):
        ok, _ = ensure_window_foreground_and_maximized(class_name, timeout=2.0)
        if not ok:
            print(f"[DESKTOP ERROR] Typing cancelled because the target window ({class_name}) is not active.")
            return False, f"Target window ({class_name}) is not active in foreground."

    try:
        import pyautogui
        pyautogui.write(str(text), interval=interval)
        return True, "Typed visibly."
    except Exception as e:
        return False, str(e)
