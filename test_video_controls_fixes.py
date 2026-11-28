import sys
import unittest
from pathlib import Path

_root = Path(__file__).resolve().parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

from backend.intent_engine import IntentEngine
from backend import extension_bridge
from backend import browser_control
from backend.browser_modules.search_engine import search_engine

class TestVideoControlsComprehensive(unittest.TestCase):

    def setUp(self):
        self.ie = IntentEngine()
        self.bridge = extension_bridge.BRIDGE

    # =========================================================================
    # 1. INTENT CLASSIFICATION & ROUTING TESTS
    # =========================================================================

    def test_01_instagram_voice_intents(self):
        commands = [
            ("unmute", "social_video_control"),
            ("unmute the video", "social_video_control"),
            ("sound on", "social_video_control"),
            ("turn on the sound", "social_video_control"),
            ("mute", "social_video_control"),
            ("mute the video", "social_video_control"),
            ("sound off", "social_video_control"),
            ("turn off the sound", "social_video_control"),
            ("play video", "social_video_control"),
            ("pause video", "social_video_control"),
            ("stop video", "social_video_control"),
            ("next video", "social_video_control"),
            ("previous video", "social_video_control"),
            ("next reel", "social_video_control"),
            ("previous reel", "social_video_control"),
            ("like this video", "social_video_control"),
            ("unlike this video", "social_video_control"),
        ]
        for cmd, expected_intent in commands:
            res = self.ie.classify(cmd)
            self.assertEqual(res["intent"], expected_intent, f"Failed for '{cmd}'")

    def test_02_youtube_search_and_ordinal_intents(self):
        commands = [
            ("play the first video", 1),
            ("play the second video", 2),
            ("open the second video", 2),
            ("play second video", 2),
            ("open second video", 2),
            ("play the third video", 3),
            ("open third video", 3),
            ("play the fourth video", 4),
            ("open the fifth video", 5),
            ("second video", 2),
            ("third video", 3),
            ("watch the second video", 2),
        ]
        for cmd, expected_num in commands:
            res = self.ie.classify(cmd)
            self.assertEqual(res["intent"], "open_search_result", f"Failed for '{cmd}' -> intent: {res.get('intent')}")
            self.assertEqual(res["result_number"], expected_num, f"Failed for '{cmd}' -> number: {res.get('result_number')}")

    # =========================================================================
    # 2. INSTAGRAM SAFE CONTROLS & STATE VERIFICATION
    # =========================================================================

    def test_03_instagram_unmute_preserves_playback(self):
        """Instagram unmute preserves playback state; unexpected pause is treated as failure."""
        # A: Playing before -> playing after -> PASS
        self.bridge.send_command_sync = lambda action, params=None, timeout=8.0: {
            "success": True,
            "state_verified": True,
            "action": "unmute",
            "before_state": {"paused": False, "muted": True},
            "actual_state": {"paused": False, "muted": False, "volume": 1.0},
            "message": "Video sound is on."
        }
        ok, msg = self.bridge.video_action("instagram", "unmute")
        self.assertTrue(ok)
        self.assertIn("on", msg.lower())

        # B: Paused before -> paused after -> PASS (user had paused, sound turned on without unpausing)
        self.bridge.send_command_sync = lambda action, params=None, timeout=8.0: {
            "success": True,
            "state_verified": True,
            "action": "unmute",
            "before_state": {"paused": True, "muted": True},
            "actual_state": {"paused": True, "muted": False, "volume": 1.0},
            "message": "Video sound is on."
        }
        ok, msg = self.bridge.video_action("instagram", "unmute")
        self.assertTrue(ok)

        # C: Playing before -> paused after -> FAIL (honest failure reported, no false success)
        self.bridge.send_command_sync = lambda action, params=None, timeout=8.0: {
            "success": False,
            "state_verified": False,
            "action": "unmute",
            "result_type": "unmute_paused",
            "before_state": {"paused": False, "muted": True},
            "actual_state": {"paused": True, "muted": False, "volume": 1.0},
            "message": "I couldn't turn on the sound. The video paused."
        }
        ok, msg = self.bridge.video_action("instagram", "unmute")
        self.assertFalse(ok)
        self.assertIn("paused", msg.lower())

    def test_04_instagram_mute_preserves_playback(self):
        """Instagram mute mutes sound without unexpectedly pausing."""
        self.bridge.send_command_sync = lambda action, params=None, timeout=8.0: {
            "success": True,
            "state_verified": True,
            "action": "mute",
            "before_state": {"paused": False, "muted": False},
            "actual_state": {"paused": False, "muted": True, "volume": 0.0},
            "message": "Video sound is off."
        }
        ok, msg = self.bridge.video_action("instagram", "mute")
        self.assertTrue(ok)
        self.assertIn("off", msg.lower())

    def test_05_instagram_like_unlike(self):
        """Instagram like and unlike actions are verified and duplicate protected."""
        # Like
        self.bridge.send_command_sync = lambda action, params=None, timeout=8.0: {
            "success": True,
            "state_verified": True,
            "verified": True,
            "action": "like",
            "message": "Liked the video on Instagram."
        }
        ok, msg = self.bridge.video_action("instagram", "like")
        self.assertTrue(ok)
        self.assertIn("Liked", msg)

        # Already liked -> treated as success
        self.bridge.send_command_sync = lambda action, params=None, timeout=8.0: {
            "success": True,
            "already": True,
            "state_verified": True,
            "action": "like",
            "message": "This video is already liked on Instagram."
        }
        ok, msg = self.bridge.video_action("instagram", "like")
        self.assertTrue(ok)
        self.assertIn("already liked", msg.lower())

        # Unlike
        self.bridge.send_command_sync = lambda action, params=None, timeout=8.0: {
            "success": True,
            "state_verified": True,
            "verified": True,
            "action": "unlike",
            "message": "Removed like from the video on Instagram."
        }
        ok, msg = self.bridge.video_action("instagram", "unlike")
        self.assertTrue(ok)
        self.assertIn("Removed like", msg)

    # =========================================================================
    # 3. TIKTOK CONTROLS & ALREADY-MUTED SUCCESS REPORTING
    # =========================================================================

    def test_06_tiktok_mute_already_muted_success(self):
        """Bug 3: TikTok returning already: true, verified: true is treated as success."""
        self.bridge.send_command_sync = lambda action, params=None, timeout=8.0: {
            "success": True,
            "already": True,
            "verified": True,
            "message": "Video sound is already off."
        }
        ok, msg = self.bridge.video_action("tiktok", "mute")
        self.assertTrue(ok)
        self.assertIn("off", msg.lower())

    def test_07_tiktok_unmute_verified(self):
        """TikTok unmute verified response."""
        self.bridge.send_command_sync = lambda action, params=None, timeout=8.0: {
            "success": True,
            "state_verified": True,
            "verified": True,
            "actual_state": {"muted": False, "volume": 1.0},
            "message": "Video sound is on."
        }
        ok, msg = self.bridge.video_action("tiktok", "unmute")
        self.assertTrue(ok)
        self.assertIn("on", msg.lower())

    # =========================================================================
    # 4. FEED NAVIGATION (INSTAGRAM, TIKTOK, FACEBOOK)
    # =========================================================================

    def test_08_feed_navigation_success_and_failure(self):
        """Next/Previous video verification returns honest success only when verified."""
        # Success when verified
        self.bridge.send_command_sync = lambda action, params=None, timeout=8.0: {
            "success": True,
            "state_verified": True,
            "verified": True,
            "message": "Moved to the next video."
        }
        ok, msg = self.bridge.next_video("instagram")
        self.assertTrue(ok)
        self.assertEqual(msg, "Moved to the next video.")

        ok_prev, msg_prev = self.bridge.previous_video("facebook")
        self.assertTrue(ok_prev)

        # Failure when Reel ID or video element did not change
        self.bridge.send_command_sync = lambda action, params=None, timeout=8.0: {
            "success": False,
            "state_verified": False,
            "verified": False,
            "error": "The active Reel did not change.",
            "message": "I couldn't confirm that action worked."
        }
        ok_fail, msg_fail = self.bridge.next_video("instagram")
        self.assertFalse(ok_fail)
        self.assertIn("couldn't confirm", msg_fail.lower())

    # =========================================================================
    # 5. YOUTUBE SEARCH RESULT SELECTION & ISOLATION
    # =========================================================================

    def test_09_youtube_search_and_second_result(self):
        """Bug 5: YouTube search populates results and 'play the second video' opens the correct 2nd result."""
        mock_results = [
            ("Python for Beginners - Full Course", "https://www.youtube.com/watch?v=entry1", "Beginner tutorial"),
            ("Intermediate Python Programming", "https://www.youtube.com/watch?v=entry2", "Intermediate tutorial"),
            ("Advanced Python Deep Dive", "https://www.youtube.com/watch?v=entry3", "Advanced tutorial"),
        ]
        orig_yt = browser_control.youtube_results
        browser_control.youtube_results = lambda q: mock_results

        opened_links = []
        browser_control.open_url = lambda url, site="", query="": opened_links.append((url, site)) or True

        try:
            # 1. Search YouTube
            ok_search, msg_search = browser_control.search_site("youtube", "python programming")
            self.assertTrue(ok_search)
            self.assertEqual(browser_control.CURRENT_SITE, "youtube")
            self.assertEqual(len(browser_control.CURRENT_RESULTS), 3)

            # 2. Select 2nd video ("play the second video" / "open the second video")
            ok_open, msg_open = browser_control.open_first_result(2)
            self.assertTrue(ok_open)
            self.assertIn("second", msg_open.lower())
            self.assertIn("entry2", opened_links[-1][0])
            self.assertEqual(opened_links[-1][1], "youtube")

            # 3. Select 1st video
            ok_open1, msg_open1 = browser_control.open_first_result(1)
            self.assertTrue(ok_open1)
            self.assertIn("first", msg_open1.lower())
            self.assertIn("entry1", opened_links[-1][0])
        finally:
            browser_control.youtube_results = orig_yt

if __name__ == "__main__":
    unittest.main()
