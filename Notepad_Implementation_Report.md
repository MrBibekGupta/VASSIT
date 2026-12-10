# Microsoft Notepad – Implementation Report

**Project:** `D:\code test 1\VA Assist`  
**Verification:** `py_compile` exited `0` on all created and modified Python modules.

---

## 1. Architecture & Created / Modified Files

### 1.1 New Package: `backend/notepad_controller/`
- **[`backend/notepad_controller/__init__.py`](file:///d:/code%20test%201/VA%20Assist/backend/notepad_controller/__init__.py):** Exports `NotepadController`, `MockNotepadController`, `NOTEPAD_CONTROLLER`, `NotepadDialogueManager`, `NOTEPAD_DIALOGUE_MANAGER`, `resolve_user_folder`, `sanitize_filename`, and all workflow state constants.
- **[`backend/notepad_controller/notepad_controller.py`](file:///d:/code%20test%201/VA%20Assist/backend/notepad_controller/notepad_controller.py):**
  - `NotepadController`: Discovers real `'Notepad'` windows and `'RichEditD2DPT'` (or `'Edit'`) controls via Win32 `EnumWindows` / `EnumChildWindows` / `GetGUIThreadInfo`; restores minimized windows (`SW_RESTORE`), brings to foreground (`AttachThreadInput` + `BringWindowToTop` + `SetForegroundWindow`), and verifies visibility (`verify_visible()`).
  - `open_new_tab()` & `focus_previous_document()`: Opens a blank tab (`Ctrl+N` when foreground, or `notepad.exe` multi-tab/window fallback) or focuses an existing non-empty tab without overwriting its contents.
  - `append_text()` & `get_text()`: Inserts English and Nepali Unicode via `PostMessageW(..., WM_CHAR, ...)` and reads back live editor text via `WM_GETTEXTLENGTH` / `SendMessageW(WM_GETTEXT)` to verify insertion.
  - `resolve_user_folder()` & `save_document()`: Resolves `Documents`, `Desktop`, and `Downloads` via Windows Known Folder API (`SHGetKnownFolderPath`) with `Path.home()` fallback, sanitizes filenames (`sanitize_filename`), detects existing-file conflicts, writes UTF-8 `.txt`, and independently verifies existence, `.txt` extension, non-zero size, and content match.
  - `MockNotepadController`: Used only when `VA_ASSIST_TEST_MODE == "1"` or injected in unit tests.
- **[`backend/notepad_controller/notepad_dialogue_manager.py`](file:///d:/code%20test%201/VA%20Assist/backend/notepad_controller/notepad_dialogue_manager.py):**
  - Implements the conversational state machine: `STATE_IDLE`, `STATE_NOTEPAD_OPENING`, `STATE_AWAITING_DOCUMENT_CHOICE`, `STATE_NEW_TAB_CREATING`, `STATE_READY_FOR_DICTATION`, `STATE_DICTATING`, `STATE_DICTATION_PAUSED`, `STATE_AWAITING_SAVE_LOCATION`, `STATE_AWAITING_FILENAME`, `STATE_AWAITING_OVERWRITE_CONFIRM`, `STATE_SAVING`, `STATE_DOCUMENT_SAVED`, `STATE_EXITING`, `STATE_FAILED`.
  - Prevents duplicate segments (within `2.5s`) and prevents command phrases (`Save this file`, `Stop dictation`, `Open a new tab`, `Exit Notepad mode`, etc.) from being typed as content.

### 1.2 Routing & Service Integration
- **[`backend/service_manager.py`](file:///d:/code%20test%201/VA%20Assist/backend/service_manager.py):** Added `SERVICE_NOTEPAD = "microsoft_notepad"`, `SERVICE_METADATA[SERVICE_NOTEPAD]`, `alias_map["notepad"]`, `_is_notepad_active()`, Notepad detection in `_detect_explicit_service_request()`, and continuation/mapping support.
- **[`backend/intent_engine.py`](file:///d:/code%20test%201/VA%20Assist/backend/intent_engine.py):** Added `notepad_open`, `notepad_exit_mode`, and active-platform `notepad_command` isolation (preventing Notepad utterances from falling through to Google Search or Word).
- **[`backend/dispatcher.py`](file:///d:/code%20test%201/VA%20Assist/backend/dispatcher.py):** Added `# 4b. Microsoft Notepad` delegating to `NOTEPAD_DIALOGUE_MANAGER.handle_user_input(clean_cmd)` and restoring `SERVICE_AI_ASSISTANT` on `notepad_exited` / `notepad_closed`.
