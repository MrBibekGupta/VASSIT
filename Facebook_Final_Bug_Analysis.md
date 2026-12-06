# VAssist – Facebook Final Bug Analysis

**Project:** `D:\code test 1\VA Assist`  
**Date:** 2026-12-06

---

## Bug 1: Facebook Notifications Routed to Web Search
- **Root Cause:** `backend/intent_engine.py` had no Priority 3 pattern for `"check notifications"`, `"read notifications"`, `"show my notifications"`, `"what are my latest notifications?"`, or `"check my Facebook alerts"`, so they fell through to `web_search` or AI fallback. Additionally, `content.js` had no `read_notifications` DOM handler.
- **Fix:** Added explicit Facebook notification patterns in `intent_engine.py` before `web_search`, wired `read_notifications` in `social_media.py` and `content.js`.
- **Status:** `AUTOMATED PASS ONLY` (7/7 notification phrases route to `social` and read mock items); `PARTIAL` in live Chrome (navigates to `https://www.facebook.com/notifications` without `web_search`, though DOM selector returned 0 items on the live page).

## Bug 2: Previous-Post Retrieval Inconsistent & Duplicated Text
- **Root Cause:**
  1. `extractVisiblePosts()` in `content.js` pushed all matching `[data-ad-preview='message']` / `[data-ad-comet-preview='message']` / `[data-ad-rendering-role='story_message']` elements into `textParts` even when one was a child of another, duplicating captions.
  2. `_discover_facebook_posts()` in `social_media.py` routed `"read my previous post"` to feed cursor decrement instead of opening `/me`.
- **Fix:** Added ancestor/descendant node filtering and substring deduplication in `extractVisiblePosts()`, and routed `"read my previous post"` / `"what did i post last?"` to `https://www.facebook.com/me`.
- **Status:** `LIVE PASS` (returned clean single caption on profile).

## Bug 3: Comment Submission Verification Failure (`nice video` -> `yes`)
- **Root Cause:** In `content.js` `submit_comment`, `threadScope` used `input.closest("[role='dialog'], [role='complementary'], [aria-label*='Comment' i], ...")`. On Facebook Reels, `[aria-label*='Comment' i]` matched the composer container itself, so `threadScope` excluded the comment thread list.
- **Fix:** Removed `[aria-label*='Comment' i]` from `threadScope` and added `countCommentOccurrences() > priorCommentCount` polling up to 5000ms.
- **Status:** `LIVE PASS` (`"Your comment has been sent successfully. Commented: \"VAssist live comment verification\"."`).

## Bug 4: Reel Sharing Trapped `open message box` & Failed on `send the video`
- **Root Cause:**
  1. `is_share_task_switch` in `social_media.py` did not reset `_reel_share_state`, leaving it active to intercept subsequent `"yes"` / `"send it"` commands.
  2. `is_new_share_req` regex matched `"send the video"` / `"send this video"` during `awaiting_send_confirmation`, re-opening the Share dialog instead of sending.
- **Fix:** Cleared `_reel_share_state` and recipient data on `is_share_task_switch`, and excluded `"send the video"` / `"send this video"` from `is_new_share_req` when `awaiting_send_confirmation`.
- **Status:** `LIVE PASS` for task switch (`share this video` -> `number 1` -> `open message box`); `AUTOMATED PASS ONLY` for `send the video` / `send this video` and post-send Reel delivery verification.

## Bug 5: Messenger `"send it"` Intercepted by Comment Handler & `+5` Header Badge
- **Root Cause:**
  1. `_comment_dedup in {..., "send it", "submit it"}` ran before Messenger even when `_comment_state == "idle"`.
  2. `inbox_open_chat` in `content.js` picked the first `[role='main']` header element (`+5` badge) instead of `Bibek Gupta`.
- **Fix:** Guarded `"send it"` / `"submit it"` in comment handler with `_comment_state != "idle"`; filtered `^\+\d+$` badges in `content.js` `inbox_open_chat`, `inbox_send_message`, and `share_verify_in_conversation`.
- **Status:** `LIVE PASS`.

## Bug 6: `close comment box` Routed to AI Fallback When `_comment_state == "idle"`
- **Root Cause:** After `send comment` succeeded, `_comment_state` returned to `"idle"`, and `intent_engine.py` had no Priority 3 rule for `"close comment box"` when idle.
- **Fix:** Added all 15 comment-box closing phrases to `intent_engine.py` Priority 3 and `social_media.py` `_CLOSE_COMMENT_BOX_15`.
- **Status:** `LIVE PASS` (`"The comment box is closed. What would you like to do next?"`).
