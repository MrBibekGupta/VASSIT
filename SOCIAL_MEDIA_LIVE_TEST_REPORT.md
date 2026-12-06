# VAssist – Social Media Live Test Report

**Project:** `D:\code test 1\VA Assist`  
**Date:** 2026-12-07  
**Browser:** Existing logged-in Chrome session via `ws://127.0.0.1:8000/api/extension/ws`  
**Command Dispatch:** HTTP `POST http://127.0.0.1:8000/api/command` (Physical Microphone: `NOT TESTED`)

---

## 1. Facebook Live Chrome Tests

| Command | Observed Response | Status |
| :--- | :--- | :--- |
| `go to facebook homepage` | `"Facebook is open. What would you like to do?"` | `LIVE PASS` |
| `check notifications` | `"Opened your Facebook notifications, though no readable notification items were returned from the page."` | `PARTIAL` |
| `open my profile` | `"Opening your Facebook profile."` | `LIVE PASS` |
| `read my previous post` | `"Post by Bibek Gupta (15 second Reel): \"Facebook Dear death...\""` | `LIVE PASS` |
| `open facebook reels` | `"Opening Facebook Reels."` | `LIVE PASS` |
| `pause video` / `play video` | `"Facebook video paused."` / `"Playing Facebook video."` | `LIVE PASS` |
| `mute video` / `unmute video` | `"Video sound is already off."` / `"Video sound is on."` | `LIVE PASS` |
| `next video` | `"Moved to the next video."` | `LIVE PASS` |
| `like video` / `unlike video` | `"Liked the current Facebook video and verified its state."` / `"Removed like from the current Facebook video and verified its state."` | `LIVE PASS` |
| `open comment box` -> `"VAssist live comment verification"` -> `send comment` | `"Your comment has been sent successfully. Commented: \"VAssist live comment verification\"."` | `LIVE PASS` |
| `close comment box` | `"The comment box is closed. What would you like to do next?"` | `LIVE PASS` |
| `share this video` -> `number 1` -> `open message box` -> `cancel message` | Top 3 extracted -> `"Would you like me to send this video to Bibek Gupta?"` -> switched cleanly to Messenger -> cancelled | `LIVE PASS` |
| `open message box` -> `number 1 Bibek Gupta` -> `"Hello, this is a VAssist Messenger test."` -> `yes` | `"Your message has been sent successfully to Bibek Gupta."` | `LIVE PASS` |
| `create a post` -> `"VAssist final verification post."` -> `I'm finished` -> `cancel it` | Draft readback clean -> `"Facebook post discarded..."` | `LIVE PASS` |

---

## 2. YouTube Live Chrome Tests

| Command | Observed Response | Status |
| :--- | :--- | :--- |
| `open youtube` | `"Youtube is open. What would you like to do?"` | `LIVE PASS` |
| `open youtube shorts` | `"Opening YouTube Shorts."` | `LIVE PASS` |
| `pause video` / `play video` | `"YouTube video is already paused."` / `"YouTube video is already playing."` | `LIVE PASS` |
| `mute video` / `unmute video` | `"Video sound is off."` / `"Video sound is on."` | `LIVE PASS` |
| `next video` | `"Moved to the next video."` | `LIVE PASS` |
| `like video` (on Shorts) | `"I could not complete like on Youtube: I couldn't confirm that action worked."` | `FAIL` |
| `unlike video` | `"This video is not currently liked on Youtube; no unlike action was needed."` | `LIVE PASS` |
| `read video info` | Routed to AI fallback | `FAIL` |

---

## 3. Instagram Live Chrome Tests

| Command | Observed Response | Status |
| :--- | :--- | :--- |
| `open instagram` / `open instagram reels` | `"Instagram is open..."` / `"Opening Instagram Reels."` | `LIVE PASS` |
| `pause video` / `play video` | `"Instagram video paused successfully."` / `"Instagram video is playing."` | `LIVE PASS` |
| `mute video` | `"Video sound is already off."` | `LIVE PASS` |
| `unmute video` | `"I couldn't turn on the sound. The video paused."` | `FAIL` |
| `like video` | `"I could not complete like on Instagram: I couldn't confirm that the video was liked."` | `FAIL` |
| `unlike video` | `"Removed like from the video on Instagram."` | `LIVE PASS` |
| `read the caption` | `"Caption: Baddie Dadi ..."` | `LIVE PASS` |
| `next video` | `"Moved to the next video."` | `LIVE PASS` |

---

## 4. TikTok Live Chrome Tests

| Command | Observed Response | Status |
| :--- | :--- | :--- |
| `open tiktok` | `"Tiktok is open. What would you like to do?"` | `LIVE PASS` |
| `pause video` | `"TikTok video is already paused."` | `LIVE PASS` |
| `play video` | `"I couldn't confirm that action worked."` | `FAIL` |
| `mute video` / `unmute video` | `"Video sound is already off."` / `"Video sound is on."` | `LIVE PASS` |
| `like video` / `unlike video` | `"Liked the tiktok post/video and verified its state."` / `"Removed like from the tiktok post/video and verified its state."` | `LIVE PASS` |
| `read the caption` | `"Caption: TikTok - trends start here..."` (`<meta>` fallback) | `PARTIAL` |
| `next video` | `"Moved to the next video."` | `LIVE PASS` |
