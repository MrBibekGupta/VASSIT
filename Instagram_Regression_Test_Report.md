# VAssist – Instagram Regression Test Report

**Project:** `D:\code test 1\VA Assist`  
**Date:** 2026-12-07

| Suite / Check | Scope | Result | Classification |
| :--- | :--- | :--- | :--- |
| `node --check` | `frontend/chrome-extension/content.js` | Exit code `0` | `AUTOMATED PASS ONLY` |
| `py_compile` | `intent_engine.py`, `social_media.py`, `dispatcher.py`, `voice_service.py` | Exit code `0` | `AUTOMATED PASS ONLY` |
| `test_social_media_complete` | 9 tests (routing, Instagram repost honesty, like isolation, messaging safety, etc.) | `9/9` passed (`21.765s` combined) | `AUTOMATED PASS ONLY` |
| `test_social_media_bug_fixes` (10 targeted) | Messenger, Reel sharing (14/17 cases), comments, posts, 45 commands & task isolation | `10/10` passed (`21.765s` combined) | `AUTOMATED PASS ONLY` |
| `test_chrome_bridge_reinjection_ws_reconnect_and_no_duplicate_listeners` | WebSocket reconnect | Hung >20s in sandbox (cancelled) | `NOT TESTED` |
| `test_social_video_and_search` | YouTube/search browser suite | Hung >30s in sandbox (cancelled) | `NOT TESTED` |
| Physical Microphone Dictation | Hardware mic + silence detection | Not invoked via hardware mic | `NOT TESTED` |
