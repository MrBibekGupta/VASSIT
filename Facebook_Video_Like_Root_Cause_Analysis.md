# Facebook Video Like – Root Cause Analysis

**Project:** `D:\code test 1\VA Assist`  
**Feature:** Facebook Like Current Video  
**Priority:** Critical

---

## 1. Exact Problem Statement

When watching an unliked Facebook video and saying **"Like the video."**, Maya responded:

> `"This video is already liked on Facebook; I did not click it again."`

while the actual Facebook video Like button remained unliked in Chrome.

---

## 2. Root Causes Identified

### 2.1 Primary Root Cause — Stale Cached `like_state` Short-Circuit in `social_media.py`
- **File:** `backend/browser_modules/social_media/social_media.py` (`SocialPlatformAdapter.like_video()`, line 599; `SocialPlatformAdapter.unlike_video()`, line 610)
- **Cause:** `like_video()` checked `if self.manager.state.like_state == "liked":` and immediately returned `"This video is already liked on Facebook; I did not click it again."` **without calling `_click_video_control()` or querying the live Chrome extension**.
- **Impact:** Any time a previous video had been liked, or the user unliked or navigated to a different video in Chrome manually/automatically, `SOCIAL_STATE_MANAGER.state.like_state` remained `"liked"` and blocked every subsequent `"Like the video."` command with a false `"already liked"` response.
- **Secondary Cache Bug:** `_click_video_control()` unconditionally updated `SOCIAL_STATE_MANAGER.update_like("liked")` / `"unliked"` on any non-raising `dom.video_action()` return, and wrapped explicit verification failure messages in `"I could not complete like on Facebook: ..."`.

### 2.2 `findActiveFacebookVideo()` Container Boundary Flaw in `content.js`
- **File:** `frontend/chrome-extension/content.js` (line 2722)
- **Cause:** `hasActionControls(cur)` matched any `[aria-label*='Like' i], [aria-label*='Unlike' i], [aria-label*='Comment' i]` without checking visibility, `role="button"`, or excluding reaction-summary/comment elements. On Facebook Reels split-column layouts, `depth < 16` and `vidCount > 1` could also stop before reaching the Reel's Like action rail.

### 2.3 Overly Broad Like-Button & State Matching in `getLikeButtonAndState()`
- **File:** `frontend/chrome-extension/content.js` (line 4413)
- **Cause:** `getLikeButtonAndState("facebook", root)` matched `/\b(like|unlike)\b/i.test(aria)` on any visible `[role='button'], button` and returned the first DOM match. Reaction summaries (e.g. `"You and 5 others liked this"` or `"12 people like this"`) or comment-level Like buttons could match first and trigger `/\b(unlike|remove like|liked)\b/i` -> false `liked: true`. Multiple conflicting candidates were not treated as `UNVERIFIED`.

### 2.4 Non-Polling Post-Click Verification & Missing Video-Change Check
- **File:** `frontend/chrome-extension/content.js` (`handleSocialLike("facebook", action)`, line 4457)
- **Cause:** After `simulateUserClick(info.button)`, `handleSocialLike()` waited a single fixed `450ms` without polling, did not re-query `findActiveFacebookVideo()` to ensure the active video had not changed, and returned generic phrasing instead of the required voice responses.
