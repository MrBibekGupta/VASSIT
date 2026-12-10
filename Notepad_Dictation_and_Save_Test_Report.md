# Microsoft Notepad – Dictation and Save Test Report

**Project:** `D:\code test 1\VA Assist`  
**Live Target File:** `C:\Users\dhropati\Documents\VAssist Notepad Test.txt`

---

## 1. Live Dictation & Save Verification

| Step | Input | Classification | Observed Output / Evidence |
|---|---|---|---|
| Dictation 1 | `"My project is VAssist."` | **LIVE PASS** | Inserted into `RichEditD2DPT` (`Edit HWND: 67816`) |
| Dictation 2 | `"This document is created using the Maya voice assistant."` | **LIVE PASS** | Appended cleanly with spacing preserved |
| Dictation 3 | `"I am testing voice-controlled Notepad."` | **LIVE PASS** | Full live text read back from Notepad: `'My project is VAssist. This document is created using the Maya voice assistant. I am testing voice-controlled Notepad.'` |
| Save Trigger | `"Save this file."` | **LIVE PASS** | `"Where would you like to save your document?"` |
| Location | `"Save in Documents."` | **LIVE PASS** | `"What would you like to name your file?"` |
| Filename | `"VAssist Notepad Test"` | **LIVE PASS** | `"Your file has been saved successfully. What would you like to do next?"` |
| Disk Verification | `Path.exists()`, `stat().st_size`, `read_text("utf-8")` | **LIVE PASS** | `SAVED_EXISTS: True`, `SIZE: 118` bytes, `.txt` extension, exact content match |
| Continue Writing | `"Continue writing."` → `"Appended after saving."` | **LIVE PASS** | Live text verified: `'My project is VAssist. This document is created using the Maya voice assistant. I am testing voice-controlled Notepad. Appended after saving.'` |

---

## 2. Automated Dictation & Save Edge Cases (`test_notepad_assistant_complete.py`)

- Duplicate segment suppression, English + Nepali Unicode (`"मेरो नाम माया हो।"`), pause/resume dictation, overwrite conflict prompt (`"already exists"` + `"Yes, replace it."`), empty-document save rejection, and filename sanitization (`sanitize_filename('My:Project*Notes?.txt') == 'My Project Notes.txt'`): **AUTOMATED PASS ONLY** (9/9 passed).
- Physical microphone hardware audio capture: **NOT TESTED**.
