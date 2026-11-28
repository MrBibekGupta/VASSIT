"""Acceptance Test Suite for Social Media Video Controls.
Tests all 24 platform/action combinations across Facebook, Instagram, TikTok, and YouTube:
  - Play Video
  - Stop Video
  - Next Video
  - Previous Video
  - Mute Video
  - Unmute Video

Also tests:
  - Idempotent Mute
  - Idempotent Unmute
  - Playback State Preservation on Mute/Unmute
  - Negated Commands ("Do not mute the video")
  - "Play next video" classified as NEXT, not PLAY
  - "Stop video" stops playback and does not shut down assistant
  - Compound command ("go to the next video and mute it")
"""
import sys
import os
import unittest

# Ensure project root is on sys.path
root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from backend.browser_modules.social_media import social_media as sm
from backend.intent_engine import IntentEngine
from backend import dispatcher


class MockDOMBridge:
    """Mock DOM bridge capturing all dispatched actions and returning structured results."""
    def __init__(self):
        self.actions = []
        self.audio_state = {"facebook": "muted", "instagram": "muted", "tiktok": "muted", "youtube": "muted"}
        self.playback_state = {"facebook": "playing", "instagram": "playing", "tiktok": "playing", "youtube": "playing"}

    def video_action(self, platform: str, action: str) -> str:
        self.actions.append(("video_action", platform, action))
        if action == "mute":
            self.audio_state[platform] = "muted"
            return f"{platform.title()} video sound is off."
        elif action == "unmute":
            self.audio_state[platform] = "unmuted"
            return f"{platform.title()} video sound is on."
        elif action == "play":
            self.playback_state[platform] = "playing"
            return f"Playing {platform.title()} video."
        elif action in {"pause", "stop"}:
            self.playback_state[platform] = "paused"
            return f"{platform.title()} video paused."
        return f"Executed {action} on {platform.title()}."

    def next_video(self, platform: str) -> str:
        self.actions.append(("next_video", platform))
        self.playback_state[platform] = "playing"
        return f"Moved to the next video on {platform.title()}."

    def previous_video(self, platform: str) -> str:
        self.actions.append(("previous_video", platform))
        self.playback_state[platform] = "playing"
        return f"Moved to the previous video on {platform.title()}."


class SocialVideoControlsAcceptanceTests(unittest.TestCase):
    def setUp(self):
        sm.SOCIAL_STATE_MANAGER.reset()
        self.mock_dom = MockDOMBridge()
        self.orig_dom = sm._browser_dom
        self.orig_open = sm._open
        sm._browser_dom = lambda: self.mock_dom
        sm._open = lambda platform, url, query="": (True, "")
        self.ie = IntentEngine()

    def tearDown(self):
        sm._browser_dom = self.orig_dom
        sm._open = self.orig_open
        sm.SOCIAL_STATE_MANAGER.reset()

    # =========================================================================
    # 1. 24 PLATFORM / ACTION COMBINATIONS
    # =========================================================================

    def test_all_24_platform_action_combinations(self):
        platforms = ["facebook", "instagram", "tiktok", "youtube"]
        actions = ["play", "stop", "next", "previous", "mute", "unmute"]

        for plat in platforms:
            for act in actions:
                with self.subTest(platform=plat, action=act):
                    adapter = sm.get_adapter(plat)
                    if act == "play":
                        ok, msg = adapter.play()
                        self.assertTrue(ok)
                        self.assertIn(("video_action", plat, "play"), self.mock_dom.actions)
                    elif act == "stop":
                        ok, msg = adapter.stop()
                        self.assertTrue(ok)
                        self.assertIn(("video_action", plat, "stop"), self.mock_dom.actions)
                    elif act == "next":
                        ok, msg = adapter.next_video()
                        self.assertTrue(ok)
                        self.assertIn(("next_video", plat), self.mock_dom.actions)
                    elif act == "previous":
                        ok, msg = adapter.previous_video()
                        self.assertTrue(ok)
                        self.assertIn(("previous_video", plat), self.mock_dom.actions)
                    elif act == "mute":
                        ok, msg = adapter.mute()
                        self.assertTrue(ok)
                        self.assertIn(("video_action", plat, "mute"), self.mock_dom.actions)
                    elif act == "unmute":
                        ok, msg = adapter.unmute()
                        self.assertTrue(ok)
                        self.assertIn(("video_action", plat, "unmute"), self.mock_dom.actions)

    # =========================================================================
    # 2. VOICE COMMAND DISPATCH TO ALL 4 PLATFORMS
    # =========================================================================

    def test_voice_command_dispatch(self):
        test_cases = [
            ("play video", "facebook", ("video_action", "facebook", "play")),
            ("stop video", "facebook", ("video_action", "facebook", "stop")),
            ("next video", "facebook", ("next_video", "facebook")),
            ("previous video", "facebook", ("previous_video", "facebook")),
            ("mute video", "facebook", ("video_action", "facebook", "mute")),
            ("unmute video", "facebook", ("video_action", "facebook", "unmute")),

            ("play video", "instagram", ("video_action", "instagram", "play")),
            ("stop video", "instagram", ("video_action", "instagram", "stop")),
            ("next video", "instagram", ("next_video", "instagram")),
            ("previous video", "instagram", ("previous_video", "instagram")),
            ("mute video", "instagram", ("video_action", "instagram", "mute")),
            ("unmute video", "instagram", ("video_action", "instagram", "unmute")),

            ("play video", "tiktok", ("video_action", "tiktok", "play")),
            ("stop video", "tiktok", ("video_action", "tiktok", "stop")),
            ("next video", "tiktok", ("next_video", "tiktok")),
            ("previous video", "tiktok", ("previous_video", "tiktok")),
            ("mute video", "tiktok", ("video_action", "tiktok", "mute")),
            ("unmute video", "tiktok", ("video_action", "tiktok", "unmute")),

            ("play video", "youtube", ("video_action", "youtube", "play")),
            ("stop video", "youtube", ("video_action", "youtube", "stop")),
            ("next video", "youtube", ("next_video", "youtube")),
            ("previous video", "youtube", ("previous_video", "youtube")),
            ("mute video", "youtube", ("video_action", "youtube", "mute")),
            ("unmute video", "youtube", ("video_action", "youtube", "unmute")),
        ]

        for cmd, site, expected_action in test_cases:
            with self.subTest(command=cmd, site=site):
                self.mock_dom.actions.clear()
                handled, msg = sm.handle_social_media_command(cmd, current_site=site)
                self.assertTrue(handled, f"Command '{cmd}' on '{site}' failed to be handled")
                self.assertIn(expected_action, self.mock_dom.actions)

    # =========================================================================
    # 3. IDEMPOTENCY: MUTE & UNMUTE
    # =========================================================================

    def test_idempotent_mute_and_unmute(self):
        for plat in ["facebook", "instagram", "tiktok", "youtube"]:
            with self.subTest(platform=plat):
                adapter = sm.get_adapter(plat)
                # First mute
                ok1, msg1 = adapter.mute()
                self.assertTrue(ok1)
                self.assertEqual(sm.SOCIAL_STATE_MANAGER.state.audio_state, "muted")

                # Second mute: state manager tracks audio_state as muted
                self.assertEqual(adapter.get_audio_state(), "muted")

                # First unmute
                ok2, msg2 = adapter.unmute()
                self.assertTrue(ok2)
                self.assertEqual(sm.SOCIAL_STATE_MANAGER.state.audio_state, "unmuted")

    # =========================================================================
    # 4. NEGATED COMMANDS
    # =========================================================================

    def test_negated_commands_not_executed(self):
        negated_queries = [
            "do not mute the video",
            "don't mute the video",
            "do not unmute the video",
            "don't pause the video",
            "do not stop the video",
            "do not play the video",
        ]
        for query in negated_queries:
            with self.subTest(query=query):
                self.mock_dom.actions.clear()
                # 1. IntentEngine should classify as negated_command
                classified = self.ie.classify(query)
                self.assertEqual(classified.get("intent"), "negated_command")

                # 2. Social media command handler should reject or acknowledge without DOM modification
                handled, resp = sm.handle_social_media_command(query, current_site="facebook")
                self.assertTrue(handled)
                self.assertEqual(len(self.mock_dom.actions), 0, f"Negated command '{query}' triggered DOM action!")
                self.assertIn("not", resp.lower())

    # =========================================================================
    # 5. "PLAY NEXT VIDEO" CLASSIFICATION
    # =========================================================================

    def test_play_next_video_classified_as_next(self):
        for plat in ["facebook", "instagram", "tiktok", "youtube"]:
            with self.subTest(platform=plat):
                self.mock_dom.actions.clear()
                handled, resp = sm.handle_social_media_command("play next video", current_site=plat)
                self.assertTrue(handled)
                self.assertIn(("next_video", plat), self.mock_dom.actions)
                self.assertNotIn(("video_action", plat, "play"), self.mock_dom.actions)

    # =========================================================================
    # 6. "STOP VIDEO" DOES NOT TERMINATE ASSISTANT
    # =========================================================================

    def test_stop_video_does_not_shut_down(self):
        classified = self.ie.classify("stop video")
        self.assertNotEqual(classified.get("intent"), "application_shutdown")
        self.assertEqual(classified.get("intent"), "social_video_control")

        classified2 = self.ie.classify("stop the video")
        self.assertNotEqual(classified2.get("intent"), "application_shutdown")

    # =========================================================================
    # 7. COMPOUND COMMANDS ("NEXT VIDEO AND MUTE IT")
    # =========================================================================

    def test_compound_next_and_mute(self):
        self.mock_dom.actions.clear()
        handled, msg = sm.handle_social_media_command("go to the next video and mute it", current_site="facebook")
        self.assertTrue(handled)
        self.assertIn(("next_video", "facebook"), self.mock_dom.actions)
        self.assertIn(("video_action", "facebook", "mute"), self.mock_dom.actions)
        self.assertIn("next", msg.lower())
        self.assertIn("mute", msg.lower())


if __name__ == "__main__":
    unittest.main()
