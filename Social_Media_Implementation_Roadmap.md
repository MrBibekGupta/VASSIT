# VAssist – Cross-Platform Social Media Implementation Roadmap

**Project:** `D:\code test 1\VA Assist`  
**Date:** 2026-12-07

---

## 1. Reusable Shared Services vs. Platform-Specific Handlers

- **Shared Services (Backend):** Unified intent routing (`intent_engine.py`), central active-task isolation & transaction manager (`social_media.py`), 15 send / 15 cancel / 15 close-comment command sets, and `SpeechTranscriptionCoordinator` (`voice_service.py`).
- **Platform-Specific Handlers (Extension `content.js`):** Per-platform video containers, Like/Follow/Subscribe selectors, comment form/thread verification, inbox/DM DOM interactions, and share dialogs.

---

## 2. Recommended Implementation & Stabilization Order

1. **Stabilize Live Failures Discovered in Testing:**
   - **Facebook Notifications DOM Extractor:** Refine `read_notifications` selector on `https://www.facebook.com/notifications` (`[role='main']` notification row text) so items are read aloud reliably.
   - **YouTube Shorts Like & `read video info` Intent:** Add `"read video info"` to `intent_engine.py` `SOCIAL_EXTENDED_PHRASES` and add `#like-button yt-button-shape button` to `getLikeButtonAndState("youtube")` in `content.js`.
   - **Instagram Reels Unmute & Like Timing:** Fix `unmuteInstagramVideo()` button targeting so unmuting does not pause the Reel, and increase post-click wait in `handleInstagramLikeAction`.
   - **TikTok Play & Caption Selectors:** Fix `playTikTokVideo()` click target and update `extractSocialMetadata("tiktok")` caption selectors.
2. **Extend Cross-Platform Comments, Messaging & Notifications:**
   - Live-test `handleSocialComments` and `handleSocialInbox` on Instagram, TikTok, and YouTube (comments).
   - Add platform-specific notifications URLs/extractors for Instagram (`/accounts/activity/`), TikTok, and YouTube (`/feed/subscriptions`).
3. **Add Missing Platform-Specific Features:**
   - YouTube: Fullscreen, playback speed, playlist save/create, live verification of Subscribe/Unsubscribe.
   - Instagram: Stories navigation, Post composer.
   - TikTok: Following feed, TikTok Studio upload.
   - Facebook: Groups/Events navigation if needed.
4. **Physical Microphone & Sandbox Test Fixes:**
   - Isolate `TestClient` lifespan in `test_chrome_bridge_reinjection_ws_reconnect_and_no_duplicate_listeners` so it runs cleanly without MongoDB/background thread hangs, and verify end-to-end physical microphone dictation + silence detection in Chrome.
