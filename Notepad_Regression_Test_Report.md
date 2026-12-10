# Microsoft Notepad – Regression Test Report

**Project:** `D:\code test 1\VA Assist`  
**Execution Timing:** Run **after** all final edits to `notepad_controller`, `service_manager.py`, `intent_engine.py`, and `dispatcher.py`.

---

## 1. Test & Regression Summary

| Suite / Check | Classification | Observed Result |
|---|---|---|
| `py_compile` (`notepad_controller/*`, `service_manager.py`, `intent_engine.py`, `dispatcher.py`) | **AUTOMATED PASS ONLY** | Exited `0` |
| `backend.notepad_controller.test_notepad_assistant_complete` | **AUTOMATED PASS ONLY** | **9/9 passed** (`1.392s`): new tab, previous doc, no-previous fallback, English+Nepali & duplicate prevention, stop/resume dictation, save verification, overwrite conflict, empty-save & sanitization, exit + normal AI + Word isolation |
| `test_word_assistant_complete.py` | **AUTOMATED PASS ONLY** | **17/17 PASSED (100% SUCCESS)** — Word integration preserved with zero regressions |
| `test_notepad_e2e_live.py` (real Windows 11 Notepad desktop) | **LIVE PASS** | Exited `0` (`16s`) — Tests A, B, C, D, E, F, and G all passed against real `notepad.exe` (`HWND: 67782`, `Edit HWND: 67816`) and `C:\Users\dhropati\Documents\VAssist Notepad Test.txt` (`118` bytes) |
| Physical microphone E2E (Test H) | **NOT TESTED** | Not run with physical microphone hardware |
