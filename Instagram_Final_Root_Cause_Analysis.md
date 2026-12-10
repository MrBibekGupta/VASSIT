# VAssist – Instagram Final Root-Cause Analysis

**Project:** `D:\code test 1\VA Assist`  
**Date:** 2026-12-07

---

## 1. Unmute Video Pausing (`unmuteInstagramVideo`)
- **Original Problem:** Saying `unmute video` on an autoplaying muted Instagram Reel caused the video to pause (`"I couldn't turn on the sound. The video paused."`).
- **Root Cause:** Chrome's autoplay security policy blocks unmuting an autoplaying `<video>` via extension JavaScript without a trusted user click (`NotAllowedError` on `video.play()`), causing Chrome to pause the `<video>`.
- **Source File & Function:** `frontend/chrome-extension/content.js` (`unmuteInstagramVideo()`).
- **Exact Fix:** When `autoplayBlocked && !beforeState.paused && video.paused`, restored `video.muted = true; await video.play()` so playback never stays unexpectedly paused, and returned an honest explanation requesting a direct click on the audio icon.
- **Live Chrome Result:** `PARTIAL` (`"Chrome's autoplay policy blocked unmuting without a direct click on the Instagram tab. Playback was kept running muted; please click the audio icon once to enable sound."`).

## 2. React Comment Input & `NoneType has no attribute 'contexts'`
- **Original Problem:** `_type_comment()` fell back to CDP Playwright (`'NoneType' object has no attribute 'contexts'`) and `setReactInputValue()` checked `role === "textbox"` before `INPUT`/`TEXTAREA`, failing to set `.value` on native inputs with `role="textbox"`.
- **Source File & Function:** `backend/browser_modules/social_media/social_media.py` (`_type_comment()`), `frontend/chrome-extension/content.js` (`setReactInputValue()`, `write_comment`).
- **Exact Fix:** Guarded `_type_comment()` when `extension_bridge.BRIDGE.is_connected()`, updated `setReactInputValue()` to check `!isNativeInput` before `role === "textbox"`, and read `.value` directly for `INPUT`/`TEXTAREA` in `write_comment`.

## 3. Instagram Reel Sharing (`See All` & Send Button State)
- **Original Problem:** `share this reel` returned `See All` as recipient #1; `share_verify_in_conversation` only ran for Facebook.
- **Source File & Function:** `frontend/chrome-extension/content.js` (`handleSocialShare()`), `backend/browser_modules/social_media/social_media.py`.
- **Exact Fix:** Filtered `see all` in `excludedNames`, added `[aria-label='Thread list'] [role='button']` to `share_verify_in_conversation`, and wired `https://www.instagram.com/direct/inbox/` verification for Instagram in `social_media.py`.
- **Live Chrome Result:** `share this reel` extracted `1. ABK, 2. Aalok Giri, 3. K_a_j_a_l` (`LIVE PASS`), `number 1` selected `ABK`, and `yes` honestly reported `"Selected 'ABK', but the Send button is not enabled"` without false-claiming delivery.

## 4. Instagram Direct Messages (`/direct/inbox/` `Thread list`)
- **Original Problem:** `open message box` could not extract conversation names from `/direct/inbox/`.
- **Source File & Function:** `frontend/chrome-extension/content.js` (`handleSocialInbox()` `inbox_list_chats`, `inbox_open_chat`, `diagnose_dom`).
- **Exact Fix:** Inspected live `/direct/inbox/` DOM via `diagnose_dom` and added `[aria-label='Thread list'] [role='button']` to `inbox_list_chats` and `inbox_open_chat`.
- **Live Chrome Result:** Extracted `1: vivek.gupta29; 2: Drop a song…` when `/direct/inbox/` was already rendered; timed out on 4s wait when navigating fresh from `instagram.com` (`PARTIAL`).
