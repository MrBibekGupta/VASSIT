# Microsoft Notepad – Live Desktop Test Report

**Project:** `D:\code test 1\VA Assist`  
**Test Script:** `test_notepad_e2e_live.py` (`BypassSandbox: true`, exit code `0`, `VA_ASSIST_TEST_MODE` unset)  
**Target Application:** Real Windows 11 Notepad (`Microsoft.WindowsNotepad` / `notepad.exe`)

---

## 1. Live Desktop Test Results (Tests A–H)

| Test | Utterance / Action | Classification | Observed Result |
|---|---|---|---|
| **Test A** | `"Open Notepad."` | **LIVE PASS** | Real Notepad opened visibly (`HWND: 67782`, `Edit HWND: 67816`); Maya responded: `"Would you like to open a new tab or continue working on your previous document?"` |
| **Test B** | `"Open a new one."` | **LIVE PASS** | Maya responded: `"Your new document is ready. Start speaking, and I'll type for you."` |
| **Test C** | Dictated 3 sentences (`"My project is VAssist."`, `"This document is created using the Maya voice assistant."`, `"I am testing voice-controlled Notepad."`) | **LIVE PASS** | Verified live text in `RichEditD2DPT`: `'My project is VAssist. This document is created using the Maya voice assistant. I am testing voice-controlled Notepad.'` |
| **Test D** | `"Save this file."` → `"Save in Documents."` → `"VAssist Notepad Test"` | **LIVE PASS** | Maya responded: `"Your file has been saved successfully. What would you like to do next?"`; verified `C:\Users\dhropati\Documents\VAssist Notepad Test.txt` (`118` bytes) |
| **Test E** | `"Continue writing."` → `"Appended after saving."` | **LIVE PASS** | Appended cleanly; live text preserved previous content + `"Appended after saving."` |
| **Test F** | `"Open a new tab."` | **LIVE PASS** | Opened new blank tab (`"Your new document is ready. Start speaking, and I'll type for you."`) |
| **Test G** | `"Exit Notepad mode."` → `"What is 2 plus 2?"` | **LIVE PASS** | Exited to `"Okay. What would you like me to do next?"` (Notepad remained open); `"What is 2 plus 2?"` answered `"Here's what I found. Two plus two equals four."` (`CONVERSATIONAL_AI`) |
| **Test H** | Physical microphone end-to-end spoken test | **NOT TESTED** | Live desktop E2E ran via `dispatcher.execute_command()`, not physical microphone audio capture |
