# Microsoft Word Regression Test Report

**Project:** VAssist – Voice Controlled Assistive System  
**Execution Timing:** Run **after** all final edits to Word controller, dialogue manager, command interpreter, intent engine, and dispatcher.

---

## 1. Regression Check Summary

| Check | Command / Suite | Status | Observed Result |
|---|---|---|---|
| Python Syntax Compilation | `py_compile` (`word_controller.py`, `word_dialogue_manager.py`, `word_command_interpreter.py`, `dispatcher.py`, `intent_engine.py`) | **AUTOMATED PASS ONLY** | Exited `0` |
| Word Assistant Complete Suite | `test_word_assistant_complete.py` (`BypassSandbox: true`) | **AUTOMATED PASS ONLY** | **17/17 PASSED (100% SUCCESS)** (`Test 1` through `Test 17`, including `Test 15` Google/Gmail/YouTube/Calculator switching, `Test 16` Word resumption, and `Test 17` help/stop speech/AI) |
| Social Media Complete Suite | `test_social_media_complete` | **AUTOMATED PASS ONLY** | **9/9 passed** (`1.797s`) |
| Live Desktop Word E2E | `test_word_e2e_live.py` (`BypassSandbox: true`) | **LIVE PASS** | Exited `0`; real `WINWORD.EXE` (`Id: 13916, MainWindowHandle: 3409790, MainWindowTitle: 'Document1 - Word'`), blank document, dictation, save to Desktop (`13436` bytes), `Yes`, `Exit Word mode`, and post-exit `What is 2 plus 2?` (`CONVERSATIONAL_AI`) all passed |

---

## 2. Constraints & Boundaries

- Automated suites (`test_word_assistant_complete.py`, `test_social_media_complete`) validate routing and dialogue logic in test mode (`AUTOMATED PASS ONLY`) and do not substitute for live desktop tests.
- No git commit or push was performed.
