"""
Round 2 Audit: Platform-by-Platform Functional Execution Verification
---------------------------------------------------------------------
Tests Feature 3: Universal Social Media Control & Voice Automation
Verifies each platform adapter individually:
1. Facebook (FacebookAdapter)
2. Instagram (InstagramAdapter)
3. YouTube (YouTubeAdapter)
4. TikTok (TikTokAdapter)
5. Generic / Fallback (GenericSocialAdapter)

Operations verified per platform:
- Platform opening & host verification
- Platform-native search & query tracking
- Video / Reel / Short feed opening
- Play & Pause controls with playback state tracking
- Mute & Unmute controls with duplicate action protection (no redundant clicks)
- Next video & Previous video navigation
- Like & Unlike controls with strict duplicate state protection:
    * Saying 'like' when already liked MUST NOT unlike.
    * Saying 'unlike' when already unliked MUST NOT like.
- Like status query
- Video title inspection
- Comments panel toggle
"""

import unittest
from unittest.mock import patch, MagicMock

from backend.browser_modules.social_media.social_media import (
    SOCIAL_STATE_MANAGER,
    FacebookAdapter,
    InstagramAdapter,
    YouTubeAdapter,
    TikTokAdapter,
    GenericSocialAdapter,
    configure,
    get_adapter,
)


class TestFeature3Round2Functional(unittest.TestCase):

    def setUp(self):
        SOCIAL_STATE_MANAGER.reset()
        configure(lambda url, platform="", query="": True)
        self.mock_bridge = MagicMock()
        self.mock_bridge.is_connected.return_value = True
        self.mock_bridge.open_or_switch_tab.return_value = (True, "https://mock.com")
        def _mock_video_action(plat, act):
            if act == "mute": return True, f"Muted video sound on {plat}."
            if act == "unmute": return True, f"Unmuted video sound on {plat}."
            if act == "play": return True, f"Resumed playback on {plat}."
            if act == "pause": return True, f"Paused video on {plat}."
            if act == "like": return True, f"Liked video on {plat}."
            if act == "unlike": return True, f"Unliked video on {plat}."
            if act == "like_status": return True, f"The video is currently liked on {plat}."
            if act == "video_title": return True, f"Active video title on {plat.title()}."
            return True, f"Successfully executed {act} on {plat}."

        self.mock_bridge.video_action.side_effect = _mock_video_action
        self.mock_bridge.next_video.return_value = (True, "Moved to next video.")
        self.mock_bridge.previous_video.return_value = (True, "Moved to previous video.")
        self.patcher = patch("backend.extension_bridge.BRIDGE", self.mock_bridge)
        self.patcher.start()

    def tearDown(self):
        self.patcher.stop()
        configure(None)
        SOCIAL_STATE_MANAGER.reset()

    # -------------------------------------------------------------
    # Helper to test full adapter capability lifecycle
    # -------------------------------------------------------------
    def _run_platform_functional_suite(self, platform_name: str, expected_host: str, adapter_cls):
        adapter = get_adapter(platform_name)
        self.assertIsInstance(adapter, adapter_cls)
        self.assertEqual(adapter.canonical_host, expected_host)

        # 1. Open Platform
        ok, msg = adapter.open()
        self.assertTrue(ok)
        self.assertEqual(SOCIAL_STATE_MANAGER.active_platform, adapter.platform)
        self.assertEqual(SOCIAL_STATE_MANAGER.state.canonical_host, expected_host)
        self.assertIn(SOCIAL_STATE_MANAGER.state.page_type, {"home", "feed"})

        # 2. Search on Platform
        test_query = f"{platform_name} trending 2026"
        ok, msg = adapter.search(test_query)
        self.assertTrue(ok)
        self.assertIn(adapter.platform.title(), msg)
        self.assertEqual(SOCIAL_STATE_MANAGER.state.search_query, test_query)
        self.assertEqual(SOCIAL_STATE_MANAGER.state.page_type, "search")

        # 3. Open Video / Reels / Shorts
        ok, msg = adapter.open_video()
        self.assertTrue(ok)
        self.assertIn(SOCIAL_STATE_MANAGER.state.page_type, {"video", "home", "feed"})

        # 4. Play Control
        ok, msg = adapter.play()
        self.assertTrue(ok)
        self.assertIn("play", msg.lower())
        self.assertEqual(SOCIAL_STATE_MANAGER.state.playback_state, "playing")

        # 5. Pause Control
        ok, msg = adapter.pause()
        self.assertTrue(ok)
        self.assertIn("pause", msg.lower())
        self.assertEqual(SOCIAL_STATE_MANAGER.state.playback_state, "paused")

        # 6. Mute Control
        ok, msg = adapter.mute()
        self.assertTrue(ok)
        self.assertIn("muted", msg.lower())
        self.assertEqual(SOCIAL_STATE_MANAGER.state.audio_state, "muted")

        # 6b. Duplicate Mute Protection: Calling mute when already muted must NOT click toggle
        ok, msg = adapter.mute()
        self.assertTrue(ok)
        self.assertIn("already muted", msg.lower())
        self.assertEqual(SOCIAL_STATE_MANAGER.state.audio_state, "muted")

        # 7. Unmute Control
        ok, msg = adapter.unmute()
        self.assertTrue(ok)
        self.assertIn("unmuted", msg.lower())
        self.assertEqual(SOCIAL_STATE_MANAGER.state.audio_state, "unmuted")

        # 7b. Duplicate Unmute Protection: Calling unmute when already unmuted must NOT click toggle
        ok, msg = adapter.unmute()
        self.assertTrue(ok)
        self.assertIn("already unmuted", msg.lower())
        self.assertEqual(SOCIAL_STATE_MANAGER.state.audio_state, "unmuted")

        # 8. Next Video Navigation
        ok, msg = adapter.next_video()
        self.assertTrue(ok)
        self.assertIn("next video", msg.lower())

        # 9. Previous Video Navigation
        ok, msg = adapter.previous_video()
        self.assertTrue(ok)
        self.assertIn("previous video", msg.lower())

        # 10. Like Control
        ok, msg = adapter.like_video()
        self.assertTrue(ok)
        self.assertIn("like", msg.lower())
        self.assertEqual(SOCIAL_STATE_MANAGER.state.like_state, "liked")

        # 10b. Duplicate Like Protection: Calling like when already liked MUST NOT unlike!
        ok, msg = adapter.like_video()
        self.assertTrue(ok)
        self.assertIn("already liked", msg.lower())
        self.assertEqual(SOCIAL_STATE_MANAGER.state.like_state, "liked")

        # 11. Check Like Status
        ok, msg = adapter.get_like_status()
        self.assertTrue(ok)
        self.assertIn("liked", msg.lower())

        # 12. Unlike Control
        ok, msg = adapter.unlike_video()
        self.assertTrue(ok)
        self.assertIn("like", msg.lower())
        self.assertEqual(SOCIAL_STATE_MANAGER.state.like_state, "unliked")

        # 12b. Duplicate Unlike Protection: Calling unlike when already unliked MUST NOT like!
        ok, msg = adapter.unlike_video()
        self.assertTrue(ok)
        self.assertIn("not currently liked", msg.lower())
        self.assertEqual(SOCIAL_STATE_MANAGER.state.like_state, "unliked")

        # 13. Check Video Title
        ok, msg = adapter.get_video_title()
        self.assertTrue(ok)
        self.assertIn(adapter.platform.title(), msg)

        # 14. Comments Panel
        ok, msg = adapter.open_comments()
        self.assertTrue(ok)
        self.assertIn("comment", msg.lower())

        # 15. Close Video
        ok, msg = adapter.close_video()
        self.assertTrue(ok)
        self.assertIn("close", msg.lower())

    # -------------------------------------------------------------
    # 1. Facebook Functional Verification
    # -------------------------------------------------------------
    def test_facebook_functional_lifecycle(self):
        self._run_platform_functional_suite(
            platform_name="facebook",
            expected_host="www.facebook.com",
            adapter_cls=FacebookAdapter,
        )

    # -------------------------------------------------------------
    # 2. Instagram Functional Verification
    # -------------------------------------------------------------
    def test_instagram_functional_lifecycle(self):
        self._run_platform_functional_suite(
            platform_name="instagram",
            expected_host="www.instagram.com",
            adapter_cls=InstagramAdapter,
        )

    # -------------------------------------------------------------
    # 3. YouTube Functional Verification
    # -------------------------------------------------------------
    def test_youtube_functional_lifecycle(self):
        self._run_platform_functional_suite(
            platform_name="youtube",
            expected_host="www.youtube.com",
            adapter_cls=YouTubeAdapter,
        )

    # -------------------------------------------------------------
    # 4. TikTok Functional Verification
    # -------------------------------------------------------------
    def test_tiktok_functional_lifecycle(self):
        self._run_platform_functional_suite(
            platform_name="tiktok",
            expected_host="www.tiktok.com",
            adapter_cls=TikTokAdapter,
        )

    # -------------------------------------------------------------
    # 5. Generic Adapter Functional Verification (e.g. Twitter / X)
    # -------------------------------------------------------------
    def test_generic_social_functional_lifecycle(self):
        self._run_platform_functional_suite(
            platform_name="twitter",
            expected_host="x.com",
            adapter_cls=GenericSocialAdapter,
        )


if __name__ == "__main__":
    unittest.main()
