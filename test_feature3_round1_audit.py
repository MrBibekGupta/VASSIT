"""
Round 1 Audit: Code, Routing, State Management & Ambiguity Verification
----------------------------------------------------------------------
Tests Feature 3: Universal Social Media Control & Voice Automation
Verifies:
1. State Manager tracking & synchronization.
2. Ambiguity handling (no platform active -> AMBIGUITY_PROMPT, never Google).
3. Active platform context persistence across all subsequent social actions.
4. Smooth platform switching (Facebook -> Instagram -> YouTube -> TikTok).
5. Temporary explicit web searches preserve active social context.
6. Recognition and correct routing of 80+ natural language command variations (Categories A-G).
"""

import sys
import unittest
from unittest.mock import patch, MagicMock

from backend.browser_modules.social_media.social_media import (
    SOCIAL_STATE_MANAGER,
    AMBIGUITY_PROMPT,
    handle_social_media_command,
    get_adapter,
    set_active_platform,
    get_active_platform,
)
from backend import dispatcher
from backend.intent_engine import IntentEngine, GLOBAL_CONTEXT


class TestFeature3Round1Audit(unittest.TestCase):

    def setUp(self):
        SOCIAL_STATE_MANAGER.reset()
        dispatcher.set_active_social_platform("")
        GLOBAL_CONTEXT.set_active_platform("web")
        self.intent_engine = IntentEngine(GLOBAL_CONTEXT)
        
        self.mock_bridge = MagicMock()
        self.mock_bridge.is_connected.return_value = True
        self.mock_bridge.open_or_switch_tab.return_value = (True, "https://mock.com")
        def _mock_video_action(plat, act):
            if act == "pause": return True, f"Paused video on {plat}."
            if act == "play": return True, f"Resumed playback on {plat}."
            if act == "mute": return True, f"Muted video sound on {plat}."
            if act == "unmute": return True, f"Unmuted video sound on {plat}."
            if act == "audio_status": return True, "Live player state: sound is enabled."
            if act == "like": return True, f"Liked video on {plat}."
            if act == "unlike": return True, f"Unliked video on {plat}."
            if act == "like_status": return True, f"The video is currently liked on {plat}."
            return True, f"Successfully executed {act} on {plat}."

        self.mock_bridge.video_action.side_effect = _mock_video_action
        self.mock_bridge.next_video.return_value = (True, "Moved to next video.")
        self.mock_bridge.previous_video.return_value = (True, "Moved to previous video.")
        self.patcher = patch("backend.extension_bridge.BRIDGE", self.mock_bridge)
        self.patcher.start()

    def tearDown(self):
        self.patcher.stop()
        SOCIAL_STATE_MANAGER.reset()
        dispatcher.set_active_social_platform("")
        GLOBAL_CONTEXT.set_active_platform("web")

    # -------------------------------------------------------------
    # 1. State Manager Tests
    # -------------------------------------------------------------
    def test_state_manager_lifecycle(self):
        self.assertEqual(SOCIAL_STATE_MANAGER.active_platform, "")
        
        SOCIAL_STATE_MANAGER.set_active_platform("facebook")
        self.assertEqual(SOCIAL_STATE_MANAGER.active_platform, "facebook")
        self.assertEqual(SOCIAL_STATE_MANAGER.state.canonical_host, "www.facebook.com")
        self.assertEqual(SOCIAL_STATE_MANAGER.state.playback_state, "stopped")

        SOCIAL_STATE_MANAGER.update_playback("playing", video_url="https://facebook.com/watch/123")
        self.assertEqual(SOCIAL_STATE_MANAGER.state.playback_state, "playing")
        self.assertEqual(SOCIAL_STATE_MANAGER.state.video_url, "https://facebook.com/watch/123")

        SOCIAL_STATE_MANAGER.update_audio("muted")
        self.assertEqual(SOCIAL_STATE_MANAGER.state.audio_state, "muted")

        SOCIAL_STATE_MANAGER.update_like("liked")
        self.assertEqual(SOCIAL_STATE_MANAGER.state.like_state, "liked")

        st = SOCIAL_STATE_MANAGER.get_state()
        self.assertEqual(st["activePlatform"], "facebook")
        self.assertEqual(st["playbackState"], "playing")
        self.assertEqual(st["audioState"], "muted")
        self.assertEqual(st["likeState"], "liked")

        SOCIAL_STATE_MANAGER.reset()
        self.assertEqual(SOCIAL_STATE_MANAGER.active_platform, "")

    # -------------------------------------------------------------
    # 2. Ambiguity Handling (Clean startup, no active platform)
    # -------------------------------------------------------------
    def test_ambiguity_handling_no_active_platform(self):
        ambiguous_cmds = [
            "open video",
            "play video",
            "pause video",
            "mute video",
            "unmute video",
            "next video",
            "previous video",
            "like video",
            "unlike video",
            "check like status",
            "what is the video title",
            "open reels",
            "open shorts",
            "first video",
            "play",
            "pause",
            "mute",
            "unmute",
        ]
        for cmd in ambiguous_cmds:
            handled, resp = handle_social_media_command(cmd, current_site="")
            self.assertTrue(handled, f"Command '{cmd}' should be handled by social media ambiguity check")
            self.assertEqual(resp, AMBIGUITY_PROMPT, f"Command '{cmd}' should return exact AMBIGUITY_PROMPT")

            # Also check via dispatcher to guarantee it NEVER searches Google
            ok, disp_resp = dispatcher.execute_command(cmd)
            self.assertTrue(ok)
            self.assertEqual(disp_resp, AMBIGUITY_PROMPT, f"Dispatcher for '{cmd}' should return AMBIGUITY_PROMPT and not Google search")

    # -------------------------------------------------------------
    # 3. Active Platform Context & Continuity (Facebook)
    # -------------------------------------------------------------
    def test_facebook_context_continuity(self):
        # 1. Open Facebook
        ok, resp = dispatcher.execute_command("Open Facebook")
        self.assertTrue(ok)
        self.assertEqual(dispatcher.get_active_social_platform(), "facebook")
        self.assertIn("Facebook is open", resp)

        # 2. Search Balen Shah -> must search Facebook, NOT Google
        ok, resp = dispatcher.execute_command("Search Balen Shah")
        self.assertTrue(ok)
        self.assertIn("Searching Facebook for Balen Shah", resp)
        self.assertEqual(dispatcher.get_active_social_platform(), "facebook")

        # 3. Open Video
        ok, resp = dispatcher.execute_command("Open video")
        self.assertTrue(ok)
        self.assertIn("Facebook", resp)
        self.assertEqual(dispatcher.get_active_social_platform(), "facebook")

        # 4. Pause Video
        ok, resp = dispatcher.execute_command("Pause video")
        self.assertTrue(ok)
        self.assertIn("Paused", resp)

        # 5. Play Video
        ok, resp = dispatcher.execute_command("Play video")
        self.assertTrue(ok)
        self.assertIn("play", resp.lower())

        # 6. Mute Video
        ok, resp = dispatcher.execute_command("Mute video")
        self.assertTrue(ok)
        self.assertIn("muted", resp.lower())

        # 6b. Mute Video Again -> Already muted protection
        ok, resp = dispatcher.execute_command("Mute video")
        self.assertTrue(ok)
        self.assertIn("already muted", resp.lower())

        # 7. Unmute Video
        ok, resp = dispatcher.execute_command("Unmute video")
        self.assertTrue(ok)
        self.assertIn("unmuted", resp.lower())

        # 7b. Unmute Video Again -> Already unmuted protection
        ok, resp = dispatcher.execute_command("Unmute video")
        self.assertTrue(ok)
        self.assertIn("already unmuted", resp.lower())

        # 8. Next Video
        ok, resp = dispatcher.execute_command("Next video")
        self.assertTrue(ok)
        self.assertIn("next video", resp.lower())

        # 9. Like Video
        ok, resp = dispatcher.execute_command("Like this video")
        self.assertTrue(ok)
        self.assertIn("like", resp.lower())

        # 9b. Like Video Again -> Must NOT toggle off!
        ok, resp = dispatcher.execute_command("Like this video")
        self.assertTrue(ok)
        self.assertIn("already liked", resp.lower())

        # 10. Check Like Status
        ok, resp = dispatcher.execute_command("Check like status")
        self.assertTrue(ok)
        self.assertIn("liked", resp.lower())

        # 11. Unlike Video
        ok, resp = dispatcher.execute_command("Unlike video")
        self.assertTrue(ok)
        self.assertIn("like", resp.lower())

        # 11b. Unlike Video Again -> Must NOT toggle on!
        ok, resp = dispatcher.execute_command("Unlike video")
        self.assertTrue(ok)
        self.assertIn("not currently liked", resp.lower())

    # -------------------------------------------------------------
    # 4. Smooth Platform Switching (Facebook -> Instagram -> YouTube -> TikTok)
    # -------------------------------------------------------------
    def test_smooth_platform_switching(self):
        # Open Facebook
        dispatcher.execute_command("Open Facebook")
        self.assertEqual(dispatcher.get_active_social_platform(), "facebook")

        # Switch to Instagram
        ok, resp = dispatcher.execute_command("Switch to Instagram")
        self.assertTrue(ok)
        self.assertEqual(dispatcher.get_active_social_platform(), "instagram")
        self.assertIn("Instagram is open", resp)

        # Search Bibek on Instagram
        ok, resp = dispatcher.execute_command("Search Bibek")
        self.assertTrue(ok)
        self.assertIn("Searching Instagram for Bibek", resp)
        self.assertEqual(dispatcher.get_active_social_platform(), "instagram")

        # Video controls on Instagram
        ok, resp = dispatcher.execute_command("Next reel")
        self.assertTrue(ok)
        self.assertIn("next video", resp.lower())
        self.assertEqual(dispatcher.get_active_social_platform(), "instagram")

        # Switch to YouTube
        ok, resp = dispatcher.execute_command("Switch to YouTube")
        self.assertTrue(ok)
        self.assertEqual(dispatcher.get_active_social_platform(), "youtube")
        self.assertIn("youtube is open", resp.lower())

        # Search Python on YouTube
        ok, resp = dispatcher.execute_command("Search Python")
        self.assertTrue(ok)
        self.assertIn("Searching YouTube for Python", resp)
        self.assertEqual(dispatcher.get_active_social_platform(), "youtube")

        # Switch to TikTok
        ok, resp = dispatcher.execute_command("Switch to TikTok")
        self.assertTrue(ok)
        self.assertEqual(dispatcher.get_active_social_platform(), "tiktok")
        self.assertIn("tiktok is open", resp.lower())

        # Search travel videos on TikTok
        ok, resp = dispatcher.execute_command("Search travel videos")
        self.assertTrue(ok)
        self.assertIn("searching tiktok for travel videos", resp.lower())
        self.assertEqual(dispatcher.get_active_social_platform(), "tiktok")

    # -------------------------------------------------------------
    # 5. Temporary Web Search Preservation
    # -------------------------------------------------------------
    def test_temporary_web_search_preserves_social_context(self):
        from unittest.mock import patch

        dispatcher.execute_command("Open Facebook")
        self.assertEqual(dispatcher.get_active_social_platform(), "facebook")

        # Explicit web search instruction (mocking network call so sandbox doesn't block)
        with patch("backend.browser_control.search_site", return_value=(True, "Web search results found")):
            ok, resp = dispatcher.execute_command("Search the web for weather today")
            self.assertTrue(ok)
            # Active social platform MUST be preserved!
            self.assertEqual(dispatcher.get_active_social_platform(), "facebook", "Explicit web search must not destroy active social platform context")

        # Subsequent generic social command must return directly to Facebook
        ok, resp = dispatcher.execute_command("Search Balen Shah")
        self.assertTrue(ok)
        self.assertIn("Searching Facebook for Balen Shah", resp)
        self.assertEqual(dispatcher.get_active_social_platform(), "facebook")

    # -------------------------------------------------------------
    # 6. Recognition of 80+ Natural Language Variations (Categories A-G)
    # -------------------------------------------------------------
    def test_80_plus_command_variations(self):
        # Establish Facebook as active context for generic command tests
        dispatcher.set_active_social_platform("facebook")
        SOCIAL_STATE_MANAGER.set_active_platform("facebook")

        test_cases = [
            # Category A: Open / Switch (16 variations)
            ("open facebook", True, "facebook"),
            ("launch facebook", True, "facebook"),
            ("go to facebook", True, "facebook"),
            ("open fb", True, "facebook"),
            ("open instagram", True, "instagram"),
            ("launch instagram", True, "instagram"),
            ("go to instagram", True, "instagram"),
            ("open insta", True, "instagram"),
            ("open youtube", True, "youtube"),
            ("launch youtube", True, "youtube"),
            ("go to youtube", True, "youtube"),
            ("open tiktok", True, "tiktok"),
            ("launch tiktok", True, "tiktok"),
            ("go to tiktok", True, "tiktok"),
            ("switch to instagram", True, "instagram"),
            ("switch to youtube", True, "youtube"),

            # Category B: Platform Search (16 variations)
            ("search Balen Shah on Facebook", True, "facebook"),
            ("search Facebook for Balen Shah", True, "facebook"),
            ("search on Facebook for Balen Shah", True, "facebook"),
            ("search Bibek on Instagram", True, "instagram"),
            ("search Instagram for Bibek", True, "instagram"),
            ("search on Instagram for Bibek", True, "instagram"),
            ("search Python on YouTube", True, "youtube"),
            ("search YouTube for Python", True, "youtube"),
            ("search on YouTube for Python tutorials", True, "youtube"),
            ("search travel videos on TikTok", True, "tiktok"),
            ("search TikTok for travel videos", True, "tiktok"),
            ("search on TikTok for dance videos", True, "tiktok"),
            ("search for reels on facebook", True, "facebook"),
            ("search videos on youtube", True, "youtube"),
            ("find photography on instagram", True, "instagram"),
            ("look up cooking on youtube", True, "youtube"),

            # Category C: Open video / Reels / Shorts (15 variations)
            ("open video", True, "facebook"),
            ("show video feed", True, "facebook"),
            ("watch video", True, "facebook"),
            ("open the video", True, "facebook"),
            ("watch facebook reels", True, "facebook"),
            ("open reels", True, "facebook"),
            ("watch reels", True, "facebook"),
            ("show reels", True, "facebook"),
            ("facebook reels", True, "facebook"),
            ("open shorts", True, "facebook"),
            ("youtube shorts", True, "youtube"),
            ("open first video", True, "facebook"),
            ("play first video", True, "facebook"),
            ("open first reel", True, "facebook"),
            ("play the first reels", True, "facebook"),

            # Category D: Play / Pause / Resume (12 variations)
            ("play", True, "play"),
            ("play video", True, "play"),
            ("play the video", True, "play"),
            ("resume", True, "play"),
            ("resume video", True, "play"),
            ("start video", True, "play"),
            ("pause", True, "pause"),
            ("pause video", True, "pause"),
            ("pause the video", True, "pause"),
            ("freeze video", True, "pause"),
            ("stop video", True, "pause"),
            ("stop playback", True, "pause"),

            # Category E: Mute / Unmute / Sound (15 variations)
            ("mute video", True, "mute"),
            ("mute the video", True, "mute"),
            ("mute", True, "mute"),
            ("turn off sound", True, "mute"),
            ("turn sound off", True, "mute"),
            ("silence video", True, "mute"),
            ("unmute video", True, "unmute"),
            ("unmute the video", True, "unmute"),
            ("unmute", True, "unmute"),
            ("turn on sound", True, "unmute"),
            ("enable sound", True, "unmute"),
            ("check sound status", True, "player state"),
            ("sound status", True, "player state"),
            ("volume up", True, "volume"),
            ("volume down", True, "volume"),

            # Category F: Next / Previous (12 variations)
            ("next video", True, "next video"),
            ("next reel", True, "next video"),
            ("next shorts", True, "next video"),
            ("skip video", True, "next video"),
            ("play next video", True, "next video"),
            ("go to next video", True, "next video"),
            ("swipe up", True, "next video"),
            ("previous video", True, "previous video"),
            ("previous reel", True, "previous video"),
            ("previous short", True, "previous video"),
            ("go back video", True, "previous video"),
            ("play previous video", True, "previous video"),

            # Category G: Like / Unlike / Details (15 variations)
            ("like this video", True, "like"),
            ("like video", True, "like"),
            ("thumbs up", True, "like"),
            ("heart video", True, "like"),
            ("like post", True, "like"),
            ("unlike video", True, "like"),
            ("unlike the video", True, "like"),
            ("remove like", True, "like"),
            ("take back like", True, "like"),
            ("check like status", True, "liked"),
            ("is this video liked", True, "liked"),
            ("what is the video title", True, "title"),
            ("read video title", True, "title"),
            ("open comments", True, "comment"),
            ("close video", True, "close"),
        ]

        total_tested = len(test_cases)
        passed = 0
        for cmd, expected_ok, keyword in test_cases:
            handled, resp = handle_social_media_command(cmd, current_site=dispatcher.get_active_social_platform())
            self.assertTrue(handled, f"Command '{cmd}' was not handled by social media controller")
            self.assertIn(keyword.lower(), resp.lower(), f"Response '{resp}' for command '{cmd}' did not contain expected keyword '{keyword}'")
            passed += 1

        print(f"\n[Round 1 Audit] All {passed}/{total_tested} natural language command variations PASSED successfully across Categories A-G.")


if __name__ == "__main__":
    unittest.main()
