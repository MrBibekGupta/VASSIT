# VAssist – Instagram Deep Technical Bug Analysis

**Project:** `D:\code test 1\VA Assist`  
**Date:** 2026-12-07

---

## 1. Unmute Video Paused the Reel (`unmuteInstagramVideo`)
- **Root Cause:**
  1. `unmuteInstagramVideo()` in `frontend/chrome-extension/content.js` previously clicked `audioBtn` (`simulateUserClick(audioBtn)`) *before* setting `video.muted = false`, risking click propagation to the Reel play/pause overlay.
  2. Even after moving `video.muted = false` first, Chrome's autoplay policy blocks unmuted `<video>` playback triggered from extension scripts without a trusted user gesture (`NotAllowedError` on `video.play()`), causing the video to pause (`"I couldn't turn on the sound. The video paused."`).
- **Fix Applied:** Removed the premature `audioBtn` click before `video.muted = false; video.volume = 1.0`.
- **Remaining Limitation:** Chrome's autoplay security policy requires a trusted user click on the page before unmuting an autoplaying Instagram Reel; this is a browser-enforced restriction (`FAIL` in live headless/scripted unmute).

## 2. Like Video Failed Verification While Unlike Succeeded (`handleInstagramLikeAction`)
- **Root Cause:** `state.btnLike` was located via `document` fallback when `active.container` didn't wrap the side action bar, but the post-click polling loop only checked `findLikeElements(latestRoot)` (and `afterDoc` only when `latestRoot === document`).
- **Fix Applied:** Added case-insensitive `Unlike` matching, SVG fill color fallback (`#ff3040`/`#ed4956`), 2000ms polling (`8 * 250ms`), `state.btnLike.parentElement` check, and `afterDoc.liked` fallback when `!hadContainerBtn`.
- **Result:** `like video` (`"Liked the video on Instagram."`) and `unlike video` (`"Removed like from the video on Instagram."`) both achieved `LIVE PASS`.

## 3. Open Comment Box & Comment Input (`handleSocialComments` + `_type_comment`)
- **Root Causes:**
  1. `open_comments` only waited `550ms` and checked `commentInputSelectors` once.
  2. `findCommentInput()` lacked `input[placeholder*='comment' i]` / `input[aria-label*='comment' i]`.
  3. When `write_comment` returned `success: false`, `_type_comment()` in `social_media.py` fell through to `dom.type_text()` (CDP Playwright), crashing with `'NoneType' object has no attribute 'contexts'`.
- **Fixes Applied:** Added 2500ms polling in `open_comments`, added `input` selectors to `findCommentInput()`, and guarded `_type_comment()` so it returns the extension's honest error instead of falling back to CDP when `extension_bridge.BRIDGE.is_connected()` is True.
- **Result:** `open comment box`, `cancel comment`, and `close comment box` all achieved `LIVE PASS`. Typing into Instagram's comment input reached `content.js` cleanly without crashing, though React input value verification returned `Entered text, but could not verify it in the comment composer.` (`PARTIAL`).

## 4. Reel Share Recipient List (`"See All"`) & DM Inbox
- **Root Cause:** `excludedNames` in `handleSocialShare()` did not exclude `"see all"`, causing `Number 1, See All.` to be extracted as a recipient.
- **Fix Applied:** Added `see all` to `excludedNames`. Live Chrome then extracted `Number 1, ABK. Number 2, Aalok Giri. Number 3, K_a_j_a_l.` (`LIVE PASS`).
- **Instagram DM Inbox (`PARTIAL`):** `open message box` navigated to `/direct/inbox/` cleanly without Reel-share hijacking, though `inbox_list_chats` could not extract conversation names from Instagram's `/direct/inbox/` virtualized list.
