# VAssist – Social Media Deep Technical Audit

**Project:** `D:\code test 1\VA Assist`  
**Date:** 2026-12-07

---

## 1. System Architecture & Execution Path

```
Voice / HTTP POST /api/command
  -> backend/intent_engine.py (IntentEngine.classify_intent)
  -> backend/dispatcher.py (execute_command -> central _has_active_social router)
  -> backend/browser_modules/social_media/social_media.py (handle_social_media_command + BasePlatformAdapter)
  -> backend/browser_modules/social_media/browser_dom.py (social_action)
  -> backend/extension_bridge.py (WebSocket ws://127.0.0.1:8000/api/extension/ws)
  -> frontend/chrome-extension/background.js (MV3 service worker + reinjection)
  -> frontend/chrome-extension/content.js (DOM inspection, action execution, state verification)
```

---

## 2. Root-Cause Findings Across Platforms

### Facebook
1. **Notifications Routed to Web Search:** Missing Priority 3 patterns in `intent_engine.py` + missing `read_notifications` in `content.js`. Fixed in `intent_engine.py`, `social_media.py`, and `content.js`; live Chrome navigated to `/notifications` (`PARTIAL` — DOM selector returned 0 items).
2. **Previous-Post Duplication:** Nested `[data-ad-*='message']` elements in `extractVisiblePosts()` caused duplicated text. Fixed via ancestor/descendant containment checks + `/me` routing (`LIVE PASS`).
3. **Comment Submission Verification:** `threadScope` matched `[aria-label*='Comment' i]` on the composer wrapper itself, excluding the comment thread list. Fixed by scoping `threadScope` outside the composer + occurrence-count polling (`LIVE PASS`).
4. **Reel Sharing Task Trap & `send the video`:** `is_share_task_switch` did not clear `_reel_share_state`, and `is_new_share_req` matched `"send the video"`. Fixed (`LIVE PASS` for task switch; `AUTOMATED PASS ONLY` for post-send delivery).
5. **Messenger `+5` Badge & `"send it"` Interception:** Fixed `+N` badge filtering in `content.js` and `_comment_state != "idle"` guard in `social_media.py` (`LIVE PASS`).
6. **`close comment box` When Idle:** Added all 15 comment-box closing phrases to `intent_engine.py` Priority 3 (`LIVE PASS`).

### Instagram
- **Unmute on Reels (`FAIL`):** `unmuteInstagramVideo()` clicked a control that paused the video (`"I couldn't turn on the sound. The video paused."`).
- **Like Verification (`FAIL` on `like`, `PASS` on `unlike`):** `handleInstagramLikeAction("like")` returned `"couldn't confirm that the video was liked"` even though the subsequent `"unlike video"` succeeded, indicating a DOM state-refresh timing mismatch after clicking Like.

### TikTok
- **Play Video (`FAIL`):** `playTikTokVideo()` returned `"I couldn't confirm that action worked."`, likely due to browser autoplay/gesture policy or `<video>` container overlay interception.
- **Caption Extraction (`PARTIAL`):** `extractSocialMetadata("tiktok")` fell back to `<meta name="description">` because `[data-e2e='video-desc']` was absent on that live TikTok layout.

### YouTube
- **Added Extension Bridge Support:** Added `youtube` branches to `extractSocialMetadata()` and `getLikeButtonAndState()`, plus `subscribe`/`subscribed` to `getFollowButtonAndState()` in `content.js`.
- **Remaining Gaps Found Live:**
  1. YouTube Shorts Like button uses `#like-button yt-button-shape button` inside `ytd-reel-video-renderer[is-active]`, so `like video` on Shorts returned `"couldn't confirm that action worked"`.
  2. `"read video info"` is not in `intent_engine.py` `SOCIAL_EXTENDED_PHRASES` for YouTube, so it routed to AI fallback instead of `extractSocialMetadata("youtube")`.

---

## 3. Shared vs. Platform-Specific Architecture Analysis

- **Genuinely Reusable (Shared in `social_media.py` / `BasePlatformAdapter`):**
  - Central task & transaction lifecycle manager (`_reel_share_state`, `_comment_state`, `_message_state`, `_post_draft_state`), cross-task switching cleanup, confirmation isolation, 15 send / 15 cancel / 15 close-comment command sets, and `SpeechTranscriptionCoordinator` speech-end finalization.
- **Must Remain Platform-Specific (in `content.js`):**
  - DOM selectors, video container discovery (`findActiveFacebookVideo`, `findActiveInstagramReel`, `findActiveTikTokVideo`, `findActiveYouTubeVideo`), Like/Follow/Comment/Inbox/Share verification logic.
