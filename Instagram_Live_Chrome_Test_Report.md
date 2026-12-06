# VAssist – Instagram Live Chrome Test Report

**Project:** `D:\code test 1\VA Assist`  
**Date:** 2026-12-07  
**Browser:** Existing logged-in Chrome via `ws://127.0.0.1:8000/api/extension/ws`  
**Command Dispatch:** HTTP `POST http://127.0.0.1:8000/api/command` (Physical Microphone: `NOT TESTED`)

| Test | Command | Observed Response | Status |
| :--- | :--- | :--- | :--- |
| A1 | `open instagram` | `"Instagram is open. What would you like to do?"` | `LIVE PASS` |
| A2 | `open instagram reels` | `"Opening Instagram Reels."` | `LIVE PASS` |
| A3 | `play video` / `pause video` / `resume video` | `"Instagram video is already playing."` / `"Instagram video paused successfully."` / `"Instagram video is playing."` | `LIVE PASS` |
| A4 | `mute video` | `"Video sound is already off."` | `LIVE PASS` |
| A5 | `unmute video` | `"I couldn't turn on the sound. The video paused."` | `FAIL` |
| A6 | `next video` | `"Moved to the next video."` | `LIVE PASS` |
| A7 | `read the caption` | `"Caption: Baddie Dadi ..."` | `LIVE PASS` |
| B1 | `like video` | `"Liked the video on Instagram."` | `LIVE PASS` |
| B2 | `unlike video` | `"Removed like from the video on Instagram."` | `LIVE PASS` |
| C1 | `open comment box` | `"The comment box is open. What would you like to comment? ..."` | `LIVE PASS` |
| C2 | `Nice Reel!` | `"Entered text, but could not verify it in the comment composer."` | `PARTIAL` |
| D1 | `cancel comment` | `"Your comment draft has been cancelled. What else would you like to do on Instagram?"` | `LIVE PASS` |
| D2 | `close comment box` | `"The comment box is closed. What would you like to do next?"` | `LIVE PASS` |
| E1 | `share this reel` | `"The video is ready to share. Which person would you like to send it to?\nNumber 1, ABK.\nNumber 2, Aalok Giri.\nNumber 3, K_a_j_a_l."` | `LIVE PASS` |
| F1/G1 | `open message box` (after Reel share) | `"I opened Instagram messages, but could not reliably read the recent conversation names..."` | `PARTIAL` |
| F2 | `cancel message` | `"Message drafting cancelled. Nothing was sent."` | `LIVE PASS` |
