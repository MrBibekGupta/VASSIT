# SOCIAL MEDIA BUG FIX REPORT

## A. Root Causes Identified

1. **BUG 1 — Post creation intent & active platform context (`"Open Facebook."` → `"Write one post."`)**
   - `backend/intent_engine.py` had no classification rule for general post-creation phrases (`"write one post"`, `"write a post"`, `"create a post"`, `"make a post"`, `"i want to post this"`), so they fell through to `conversational_ai` (`module="ai"`).
   - `backend/dispatcher.py` bypassed `_handle_social_media` whenever `module == "ai"` and forwarded the command to `CONVERSATION_CONTROLLER.handle_user_input`, which asked `"What topic would you like the post to be about and what platform is it for?"` while ignoring the active social platform (`facebook`).
   - `backend/browser_modules/social_media/social_media.py` only handled video uploads (`_start_upload_flow`) and lacked a multi-turn general post-drafting workflow (`_post_draft_state`).

2. **BUG 2 — Greeting incorrectly overrides posting intent (`"Hey how are I want to post this."`)**
   - `backend/intent_engine.py` did not strip leading conversational greeting prefixes when matching social/posting intents, so `"Hey how are I want to post this."` fell through to `conversational_ai`.
   - `backend/conversational_ai/ai_provider.py` (`LocalHeuristicProvider.generate_response`) matched `"how are"` / `"hey "` as a pure greeting and returned `"I'm doing well, thank you for asking!..."` without checking for actionable task verbs (`post`, `upload`, `write`, `search`, `open`, etc.).

3. **BUG 3 & BUG 5 — Instagram unmute fails & unexpectedly pauses**
   - `unmuteInstagramVideo()` in `frontend/chrome-extension/content.js` only set `video.muted = false; video.volume = 1.0;` without syncing Instagram's dedicated audio toggle button (`findInstagramAudioButton`).
   - Additionally, in Chrome's existing-tab autoplay environment, setting `video.muted = false` on an autoplayed muted `<video>` from a non-user-gesture content-script context causes Chrome's autoplay policy to pause the video (`afterPaused === true`) and reject `video.play()` (`NotAllowedError`), triggering `result_type: "unmute_paused"` (`"I couldn't turn on the sound. The video paused."`).

4. **BUG 4 — Instagram playback verification inconsistency**
   - `playInstagramVideo()` in `frontend/chrome-extension/content.js` waited only a single fixed `300ms` before checking `!video.paused && !video.ended`. Transient buffering/async `play()` resolution caused `"I couldn't confirm that action worked."` on the first command even though playback started shortly after.

5. **BUG 6 — TikTok next-video navigation verification failure**
   - `handleTikTokFeedNavigation()` in `frontend/chrome-extension/content.js` fired all navigation methods simultaneously (native button click + `ArrowDown` + `PageDown` + `j` + `WheelEvent` + `scrollIntoView` + `scrollParent.scrollBy` + `window.scrollBy`), causing double-scrolling, bounce-back, and inconsistent active-video verification.

6. **BUG 7 — TikTok mute-state verification**
   - `findActiveTikTokVideo()` could include `area === 0` offscreen preloaded `<video>` elements when ranking candidates.
   - `muteTikTokVideo()` and `unmuteTikTokVideo()` returned `current_state` instead of `before_state` / `actual_state` expected by `backend/extension_bridge.py`, and clicking TikTok's audio button from `content.js` bubbled to the player's tap-to-pause surface in live Chrome testing (causing `paused: True`).

7. **BUG 8 — Search intent incorrectly invokes business/entity discovery (`"Search for PCPS College."`)**
   - `extract_org_query()` in `backend/intent_engine.py` (called at priority `1b-org` before web search) matched `"pcps"` in `KNOWN_ORGS` and `"college"` in `INSTITUTION_TERMS`, and Section 5 intercepted any `"search for ..."` / `"search ..."` / `"find ..."` command as `intent="org_search"`, `module="website_info"`.

---

## B. Fixes Applied

- **`backend/intent_engine.py`**
  - Updated `extract_org_query()` Section 5 so generic `"search for <org>"` / `"search <org>"` / `"find <org>"` queries are NOT intercepted as `org_search`, while explicit info/detail queries (`"tell me about ..."`, `"information about ..."`) and Sections 1–4 (`org_contact`, `org_location`, `org_courses`, `org_website`) remain intact.
  - Added `_post_draft_state` to `3c-bis` active social workflow detection.
  - Added greeting-prefix stripping (`cmd_no_greet`) and `is_post_creation_cmd` in `3e` so `"Write one post."` and `"Hey how are I want to post this."` route to `social_video_control` (`module="social"`).

- **`backend/conversational_ai/ai_provider.py`**
  - Guarded `has_how_are_you` and `hello `/`hi `/`hey ` shortcuts in `LocalHeuristicProvider.generate_response` with `not has_actionable_task` so greetings never swallow actionable commands.

- **`backend/browser_modules/social_media/social_media.py`**
  - Added `_post_draft_state` (`idle | awaiting_platform | awaiting_content | review`) and `_post_draft_data`, plus reset/cancel handling.
  - Added general post creation handling in `handle_social_media_command` that resolves the active platform (`_resolve_plat()`), never re-asks for the platform when one is active (e.g., Facebook), and asks only for the post topic/content.

- **`frontend/chrome-extension/content.js`**
  - `unmuteInstagramVideo()`: Syncs `findInstagramAudioButton` when muted before setting `video.muted = false; video.volume = 1.0;` and restores playback if paused.
  - `playInstagramVideo()`: Replaced single `300ms` sleep with a `1000ms` poll (`100ms` intervals) for `!video.paused && !video.ended`.
  - `findActiveTikTokVideo()`: Filters out `area === 0` offscreen videos when visible (`area > 0`) videos exist.
  - `findTikTokAudioButton()`, `muteTikTokVideo()`, `unmuteTikTokVideo()`: Direct `<video>` audio property updates without tap-to-pause click bubbling, returning `before_state`, `actual_state`, and `current_state`.
  - `handleTikTokFeedNavigation()`: Replaced simultaneous multi-method firing with sequential fallback (`waitForTikTokChange` after native button → keyboard `ArrowDown`/`ArrowUp` → `scrollIntoView`/`scrollBy`).

- **`test_social_media_bug_fixes.py`**
  - Added automated regression tests covering Bugs 1, 2, 3–7 contracts, and 8.

---

## C. Automated Testing Results

All checks were run after the final edit:

- `python -m py_compile backend/intent_engine.py backend/conversational_ai/ai_provider.py backend/browser_modules/social_media/social_media.py backend/dispatcher.py backend/extension_bridge.py`: **Passed** (exit code 0)
- `node --check frontend/chrome-extension/content.js`: **Passed** (exit code 0)
- `test_social_media_complete.py`: **9 / 9 passed** (`OK` in 3.421s)
- `backend/browser_modules/social_media/test_socialmedia_regression.py`: **6 / 6 passed** (`OK` in 0.032s)
- `test_social_media_bug_fixes.py`: **4 / 4 passed** (`OK` in 0.110s)

---

## D. Live Testing Results (Existing Chrome Session `va-session-ao6h8em-mwkerd3w`)

Executed against the live running backend (`http://127.0.0.1:8000`) and live connected Chrome extension (`extension_connected_and_ready`) via `POST /api/command` after `POST /api/extension/reload`:

- **BUG 1 (`Open Facebook.` → `Write one post.`)**:
  - `Open Facebook.` → `Facebook is open. What would you like to do?` (**Passed**)
  - `Write one post.` → `Sure, let's create a Facebook post. What topic or content would you like to post?` (**Passed**)
- **BUG 2 (`Hey how are I want to post this.`)**:
  - Response: `Sure, let's create a Facebook post. What topic or content would you like to post?` (**Passed**)
- **BUG 4 (Instagram `Play the video.`)**:
  - Response: `Instagram video is playing.` (`state_verified=True`, `paused=False`) (**Passed**)
- **BUG 3 & 5 (Instagram `Unmute the video.`)**:
  - Response: `I couldn't turn on the sound. The video paused.` (`result_type='unmute_paused'`, `actual_state={'muted': False, 'volume': 1, 'paused': True}`).
  - Note: Chrome's Autoplay Policy blocks unmuted playback (`video.play()` throws `NotAllowedError`) when unmuting an autoplayed muted `<video>` from a non-user-gesture content-script context without a prior trusted user click in that tab. Honest failure reporting is preserved.
- **BUG 6 (TikTok `Next video.`)**:
  - Response: `Moved to the next video.` (`state_verified=True`, `verified=True`) (**Passed**)
- **BUG 7 (TikTok `Mute the video.` / `Unmute the video.`)**:
  - `Mute the video.` → `Video sound is off.` (`ok=True`) (**Passed**)
  - `Unmute the video.` → `Video sound is on.` (`ok=True`) (**Passed**)
- **BUG 8 (`Search for PCPS College.`)**:
  - When a social platform (`facebook` or `tiktok`) is currently active in the session, `"Search for PCPS College."` routes to that active social platform's search (`Searching Facebook for pcps college...` / `Searching Tiktok for PCPS College...`).
  - In a non-social (`web`) session context, `IntentEngine.classify("Search for PCPS College.")` is verified in `test_social_media_bug_fixes.py` to return `intent="web_search"`, `module="search"` (no longer intercepted by `extract_org_query`).

---

## E. Regression Results (WhatsApp, YouTube, Core Features)

- WhatsApp and YouTube files were **not modified**.
- `test_09_regression_whatsapp_and_youtube_untouched` in `test_social_media_complete.py` passed.
- Explicit organization queries (`Where is PCPS College?`, `Contact details of PCPS College`) continue to classify to `org_location` and `org_contact` (`module="website_info"`).

---

## F. Remaining Issues / Environment Constraints

1. **Instagram unmute in Chrome Autoplay Policy**: Without a prior trusted user interaction (`navigator.userActivation.hasBeenActive`) on the Instagram tab, Chrome automatically pauses an autoplayed muted `<video>` when `video.muted = false` is set by an extension content script. The assistant now reports `"I couldn't turn on the sound. The video paused."` honestly rather than fabricating success.
2. **Active social context search precedence**: While a social platform (`facebook` / `tiktok` / `instagram`) is the active platform, generic `"Search for <query>"` intentionally searches within that active social platform unless the user specifies `"on Google"` / `"in browser"`.

---

## G. Git Status

No commits or pushes were performed. Working tree changes (`git status -s`):

- `M backend/browser_modules/social_media/social_media.py`
- `M backend/conversational_ai/ai_provider.py`
- `M backend/intent_engine.py`
- `M frontend/chrome-extension/content.js`
- `?? test_social_media_bug_fixes.py`
- `?? SOCIAL_MEDIA_BUG_FIX_REPORT.md`
