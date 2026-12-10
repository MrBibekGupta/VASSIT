# Microsoft Word Root Cause Analysis

**Project:** VAssist – Voice Controlled Assistive System  
**Path:** `D:\code test 1\VA Assist`  
**Scope:** Microsoft Word Desktop Visibility, COM Automation, Window Activation, and Command Routing

---

## 1. Executive Summary

Microsoft Word appeared to launch successfully according to VAssist spoken responses, yet no visible Microsoft Word window appeared on the user's Windows desktop. Investigation of `backend/word_controller/word_controller.py`, `backend/word_controller/word_dialogue_manager.py`, `backend/word_controller/word_command_interpreter.py`, `backend/intent_engine.py`, and `backend/dispatcher.py` identified four interlocking root causes.

---

## 2. Root Causes Identified

### 2.1 Headless COM Launch (`DispatchEx("Word.Application")`)
- **Location:** `backend/word_controller/word_controller.py` (`get_or_create_app()`)
- **Cause:** Launching Word via `win32com.client.DispatchEx("Word.Application")` starts `WINWORD.EXE -Automation` as a hidden background COM server with `MainWindowHandle: 0`.
- **Impact:** Setting `app.Visible = True` on a `-Automation` COM server does not reliably create or surface a foreground desktop window with a valid non-zero `MainWindowHandle`.

### 2.2 Missing Win32 Window Discovery & Foreground Activation
- **Location:** `backend/word_controller/word_controller.py`
- **Cause:** There was no Win32 window verification or activation step checking `MainWindowHandle` (`desktop_hwnd != 0`) or calling Win32 foreground/restore APIs (`ShowWindow` with `SW_RESTORE`/`SW_SHOW`, `IsIconic`, `BringWindowToTop`, `SetForegroundWindow`, `AttachThreadInput`).
- **Impact:** Even when a `WINWORD.EXE` process existed, minimized or background windows were not brought to the foreground, and `word_dialogue_manager.py` reported Word as open without verifying visibility (`verify_visible()`).

### 2.3 Unconditional `MockWordApplication` Fallback
- **Location:** `backend/word_controller/word_controller.py`
- **Cause:** Previously, if native COM/Word launch failed, `get_or_create_app()` silently fell back to `MockWordApplication` even in live desktop mode.
- **Impact:** Live failures were masked, causing VAssist to report `"Microsoft Word is open"` while operating against an in-memory mock instead of the real desktop application.

### 2.4 Process Session / Job-Object Boundary (`IsDaemon` vs. Interactive Desktop)
- **Observation:** When `uvicorn` is started inside a detached/daemon tool job (`IsDaemon: true`), child `WINWORD.EXE` processes can inherit the daemon's non-desktop job boundary, causing `GetActiveObject("Word.Application")` or window surfacing to fail across the session boundary (`Operation unavailable`).
- **Requirement:** In production/user usage, the backend must run in the user's interactive desktop session (e.g., via `Start_Backend.bat` or the user's desktop terminal) so `Start-Process 'winword.exe' -ArgumentList '/w' -WindowStyle Normal` attaches to the real interactive desktop and registers in the COM Running Object Table (ROT).

### 2.5 Command Routing & Session Exit Gaps
- **Locations:** `backend/word_controller/word_command_interpreter.py`, `backend/word_controller/word_dialogue_manager.py`, `backend/intent_engine.py`, `backend/dispatcher.py`
- **Causes:**
  - Several natural launch phrases (`"start microsoft word"`, `"open ms word"`, `"launch microsoft word"`, `"open a new word document"`, etc.) were missing from `open_word` / `word_open_new`.
  - After saving a document (`_finalize_save()`), Word mode had no `STATE_DOCUMENT_SAVED` continuation/exit prompt (`"Your document has been saved successfully. Do you want to work in Word anymore?"`) or `exit_word_mode` intent (`"exit word mode"`, `"stop working in word"`, `"i don't want to work in word anymore"`, `"leave word mode"`).
  - `dispatcher.py` only reset `SERVICE_AI_ASSISTANT` and `GLOBAL_CONTEXT.set_active_platform("")` on `word_closed`, not on `word_exited`.
