"""Targeted unit tests for Facebook Video Like state detection, caching bypass, and verification."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.browser_modules.social_media import social_media as sm
from backend.browser_modules.social_media import browser_dom as sm_dom
from backend.browser_modules.social_media.browser_dom import BrowserControlError
from backend import extension_bridge


class TestFacebookVideoLike(unittest.TestCase):
    def setUp(self):
        sm.SOCIAL_STATE_MANAGER.reset()
        sm.SOCIAL_STATE_MANAGER.set_active_platform("facebook")

    def tearDown(self):
        sm.SOCIAL_STATE_MANAGER.reset()

    def test_01_unliked_to_liked_returns_exact_prompt(self):
        with patch.object(
            sm_dom,
            "video_action",
            return_value="Your video is liked. What next do you want to do?",
        ) as mock_va:
            ok, msg = sm.handle_social_media_command("Like the video.", current_site="facebook")
        self.assertTrue(ok)
        self.assertEqual(msg, "Your video is liked. What next do you want to do?")
        mock_va.assert_called_once_with("facebook", "like")

    def test_02_already_liked_live_dom_returns_exact_prompt(self):
        with patch.object(
            sm_dom,
            "video_action",
            return_value="This video is already liked. What next do you want to do?",
        ) as mock_va:
            ok, msg = sm.handle_social_media_command("Like the video.", current_site="facebook")
        self.assertTrue(ok)
        self.assertEqual(msg, "This video is already liked. What next do you want to do?")
        mock_va.assert_called_once_with("facebook", "like")

    def test_03_stale_cached_liked_state_not_reused_on_facebook(self):
        # Even if cached state says "liked", Facebook must still query the live DOM.
        sm.SOCIAL_STATE_MANAGER.update_like("liked")
        with patch.object(
            sm_dom,
            "video_action",
            return_value="Your video is liked. What next do you want to do?",
        ) as mock_va:
            ok, msg = sm.handle_social_media_command("Like the video.", current_site="facebook")
        self.assertTrue(ok)
        self.assertEqual(msg, "Your video is liked. What next do you want to do?")
        mock_va.assert_called_once_with("facebook", "like")

    def test_04_stale_cached_unliked_state_not_reused_for_unlike_on_facebook(self):
        sm.SOCIAL_STATE_MANAGER.update_like("unliked")
        with patch.object(
            sm_dom,
            "video_action",
            return_value="Removed like from the current Facebook video and verified its state.",
        ) as mock_va:
            ok, msg = sm.handle_social_media_command("Unlike the video.", current_site="facebook")
        self.assertTrue(ok)
        self.assertIn("Removed like", msg)
        mock_va.assert_called_once_with("facebook", "unlike")

    def test_05_ambiguous_or_missing_returns_unverified_without_updating_cache(self):
        with patch.object(
            sm_dom,
            "video_action",
            side_effect=BrowserControlError("I couldn't verify the Like button for the current video."),
        ):
            ok, msg = sm.handle_social_media_command("Like the video.", current_site="facebook")
        self.assertFalse(ok)
        self.assertEqual(msg, "I couldn't verify the Like button for the current video.")
        self.assertNotEqual(sm.SOCIAL_STATE_MANAGER.state.like_state, "liked")

    def test_06_failed_click_verification_returns_exact_failure_and_not_liked(self):
        with patch.object(
            sm_dom,
            "video_action",
            side_effect=BrowserControlError("I couldn't like this video. The Like action could not be verified."),
        ):
            ok, msg = sm.handle_social_media_command("Like the video.", current_site="facebook")
        self.assertFalse(ok)
        self.assertEqual(msg, "I couldn't like this video. The Like action could not be verified.")
        self.assertNotEqual(sm.SOCIAL_STATE_MANAGER.state.like_state, "liked")

    def test_07_extension_bridge_unverified_or_video_changed_returns_false(self):
        bridge = extension_bridge.BRIDGE
        with patch.object(
            bridge,
            "send_command_sync",
            return_value={
                "success": False,
                "state_verified": False,
                "unverified": True,
                "video_changed": True,
                "message": "I couldn't like this video. The Like action could not be verified.",
            },
        ):
            ok, msg = bridge.video_action("facebook", "like")
        self.assertFalse(ok)
        self.assertEqual(msg, "I couldn't like this video. The Like action could not be verified.")

    def test_08_extension_bridge_already_liked_returns_true(self):
        bridge = extension_bridge.BRIDGE
        with patch.object(
            bridge,
            "send_command_sync",
            return_value={
                "success": True,
                "already": True,
                "state_verified": True,
                "liked": True,
                "message": "This video is already liked. What next do you want to do?",
            },
        ):
            ok, msg = bridge.video_action("facebook", "like")
        self.assertTrue(ok)
        self.assertEqual(msg, "This video is already liked. What next do you want to do?")

    def test_09_unlike_then_like_regression(self):
        with patch.object(
            sm_dom,
            "video_action",
            side_effect=[
                "Removed like from the current Facebook video and verified its state.",
                "Your video is liked. What next do you want to do?",
            ],
        ) as mock_va:
            ok_u, msg_u = sm.handle_social_media_command("Unlike the video.", current_site="facebook")
            ok_l, msg_l = sm.handle_social_media_command("Like the video.", current_site="facebook")
        self.assertTrue(ok_u)
        self.assertIn("Removed like", msg_u)
        self.assertTrue(ok_l)
        self.assertEqual(msg_l, "Your video is liked. What next do you want to do?")
        self.assertEqual(mock_va.call_count, 2)


if __name__ == "__main__":
    unittest.main()
