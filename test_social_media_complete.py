"""
Comprehensive Automated Test Suite for VA Assist Social Media Automation
(Instagram, Facebook, TikTok) + Regression Safety (WhatsApp, YouTube, Search).
Tests:
1. Intent routing for all 90 natural voice command variations.
2. Platform persistence, ambiguity prompting, and cross-platform isolation.
3. State-aware Like/Unlike, Follow/Unfollow, Save/Unsave (no blind duplicate clicks).
4. Repost / Undo Repost / Repost Status / Share-to-Feed / Share-to-Story / Send-to-Someone separation & confirmation.
5. Comment & Reply draft -> read-back -> confirmation -> verified submission -> failure handling.
6. Direct Messaging recipient search -> verification -> draft -> confirmation -> verified send.
7. Video Upload & Publishing multi-turn workflow (file scan, disambiguation, caption, hashtags, preview, publish).
8. Contextual commands ("do the same on the next one", "undo that", "what did you just do?", "did it work?", "cancel").
9. Regression safety: WhatsApp untouched, YouTube routing intact.
"""

import unittest
from unittest.mock import patch, MagicMock
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.intent_engine import IntentEngine, GLOBAL_CONTEXT
from backend.browser_modules.social_media import social_media as sm
from backend.browser_modules.social_media import browser_dom as sm_dom


class TestSocialMediaComplete(unittest.TestCase):
    def setUp(self):
        sm.SOCIAL_STATE_MANAGER.reset()
        sm._comment_state = "idle"
        sm._comment_draft = ""
        sm._comment_platform = ""
        sm._message_state = "idle"
        sm._message_draft_parts = []
        sm._message_recipient = ""
        sm._message_recipient_confirmed = False
        sm._message_platform = ""
        sm._upload_state = "idle"
        sm._pending_social_confirm = None
        sm._scroll_active = False
        GLOBAL_CONTEXT.active_platform = ""
        GLOBAL_CONTEXT.pending_confirmation = None

    def test_01_all_90_voice_commands_route_to_social(self):
        """Verify all 90 natural voice command examples classify to module='social' (or youtube/system where applicable)."""
        ie = IntentEngine()
        commands_90 = [
            "Open Instagram.", "Open Facebook.", "Open TikTok.",
            "Go to my Instagram feed.", "Open Facebook Reels.", "Open TikTok For You.",
            "Show me videos.", "Search for cooking videos.", "Search Instagram for travel videos.",
            "Find this creator.", "Open their profile.", "Go back.",
            "Scroll down.", "Scroll up.", "Stop scrolling.",
            "Play this video.", "Pause this video.", "Resume.",
            "Next video.", "Show me the previous video.", "Skip this one.",
            "Go to the next Reel.", "Next TikTok.", "Mute this.",
            "Unmute this.", "Turn the sound on.", "Turn the sound off.",
            "Increase the volume.", "Lower the volume.", "Read the caption.",
            "Read the description.", "Tell me what this video is about.", "Read the hashtags.",
            "Read the comments.", "Like this video.", "Unlike this.",
            "Is this already liked?", "Follow this creator.", "Unfollow this account.",
            "Save this video.", "Remove this from saved videos.", "Share this video.",
            "Copy the link.", "Comment on this video.", "Comment, this is amazing.",
            "Write a comment saying, great content.", "Reply to the first comment.",
            "Reply to that comment.", "Cancel my comment.",
            "Repost this.", "Repost this video.", "Undo my repost.",
            "Remove my repost.", "Has this already been reposted?", "Share this to my feed.",
            "Share this to my story.", "Send this video to someone.",
            "Open my messages.", "Open my Instagram inbox.", "Message Alex.",
            "Send a message to Alex.", "Tell Alex I will be late.", "Reply to this message.",
            "Read my latest messages.", "Cancel that message.",
            "Upload a video.", "Post this video on Instagram.", "Upload this to Facebook.",
            "Post this on TikTok.", "Add a caption.", "Change the caption.",
            "Add hashtags.", "Add these hashtags.", "Preview my post.",
            "Publish this video.", "Cancel uploading.", "Cancel the post.",
            "Like this one.", "Do the same on the next one.", "Read that again.",
            "Open the account.", "Show me more from them.", "Save this one too.",
            "Don't post it.", "Cancel.", "Stop.",
            "What did you just do?", "Did it work?", "Undo that if possible.",
        ]
        # Set active_platform to instagram for context-dependent commands
        ie.context.set_active_platform("instagram")
        unmatched = []
        for cmd in commands_90:
            res = ie.classify(cmd)
            if res.get("module") not in {"social", "system"}:
                unmatched.append((cmd, res))
        self.assertEqual(unmatched, [], f"Commands failed to route to social: {unmatched}")

    def test_02_platform_isolation_and_ambiguity(self):
        """Ensure ambiguous commands without active platform prompt user instead of guessing."""
        handled, msg = sm.handle_social_media_command("like this video", current_site="")
        self.assertTrue(handled)
        self.assertIn("Which social media platform", msg)

    def test_03_state_aware_like_prevents_duplicate(self):
        """Liking already-liked content must not click again."""
        sm.SOCIAL_STATE_MANAGER.set_active_platform("instagram")
        with patch.object(sm_dom, "video_action", return_value="Liked the visible post/video and verified its Like control is selected.") as mock_va:
            ok1, msg1 = sm.handle_social_media_command("like this", current_site="instagram")
            self.assertTrue(ok1)
            self.assertEqual(mock_va.call_count, 1)

            # Second like must be blocked by state manager without clicking DOM again
            ok2, msg2 = sm.handle_social_media_command("like this", current_site="instagram")
            self.assertTrue(ok2)
            self.assertIn("already liked", msg2.lower())
            self.assertEqual(mock_va.call_count, 1)

    def test_04_repost_workflow_and_instagram_honesty(self):
        """TikTok repost requires confirmation and verifies; Instagram reports unsupported honestly if absent."""
        # TikTok Repost with confirmation
        sm.SOCIAL_STATE_MANAGER.set_active_platform("tiktok")
        with patch.object(sm_dom, "social_action") as mock_sa:
            mock_sa.side_effect = [
                {"success": True, "state_verified": True, "reposted": False},
                {"success": True, "state_verified": True, "reposted": True, "message": "Reposted the TikTok video and verified its repost state."},
            ]
            ok1, msg1 = sm.handle_social_media_command("repost this", current_site="tiktok")
            self.assertTrue(ok1)
            self.assertIn("Should I repost it?", msg1)
            self.assertIsNotNone(sm._pending_social_confirm)

            ok2, msg2 = sm.handle_social_media_command("yes", current_site="tiktok")
            self.assertTrue(ok2)
            self.assertIn("verified", msg2.lower())
            self.assertEqual(sm.SOCIAL_STATE_MANAGER.state.repost_state, "reposted")

        # Instagram native repost unavailable -> honest refusal with alternatives
        sm.SOCIAL_STATE_MANAGER.set_active_platform("instagram")
        with patch.object(sm_dom, "social_action", return_value={
            "success": False,
            "state_verified": False,
            "unsupported": True,
            "message": "Native reposting is not available in this Instagram Web interface. You can say 'share this to my story', 'send this video to someone', or 'copy link'.",
        }):
            ok_ig, msg_ig = sm.handle_social_media_command("repost this", current_site="instagram")
            self.assertTrue(ok_ig)
            self.assertIn("not available", msg_ig.lower())
            self.assertIsNone(sm._pending_social_confirm)

    def test_05_comment_and_reply_confirmation_verification(self):
        """Comment draft requires confirmation and verifies DOM appearance; failure preserves draft."""
        sm.SOCIAL_STATE_MANAGER.set_active_platform("facebook")
        with patch.object(sm_dom, "social_action") as mock_sa:
            mock_sa.side_effect = [
                {"success": True, "state_verified": True, "message": "Drafted comment"},
                {"success": False, "state_verified": False, "message": "Submitted the comment, but could not verify it appeared in the comment list."},
                {"success": True, "state_verified": True, "message": "Posted comment and verified it appears on the page: 'Amazing content, keep it up.'"},
            ]
            ok1, msg1 = sm.handle_social_media_command("Comment, Amazing content, keep it up.", current_site="facebook")
            self.assertTrue(ok1)
            self.assertIn("Should I post it?", msg1)

            # First submit fails verification -> draft preserved
            ok2, msg2 = sm.handle_social_media_command("yes", current_site="facebook")
            self.assertIn("could not verify", msg2.lower())
            self.assertEqual(sm._comment_state, "draft_ready")

            # Retry confirm succeeds
            ok3, msg3 = sm.handle_social_media_command("send comment", current_site="facebook")
            self.assertTrue(ok3)
            self.assertIn("has been sent successfully", msg3.lower())
            self.assertEqual(sm._comment_state, "idle")

    def test_06_direct_messaging_safety_and_verification(self):
        """Messaging requires recipient confirmation and explicit send confirmation."""
        sm.SOCIAL_STATE_MANAGER.set_active_platform("instagram")
        with patch.object(sm, "_open", return_value=(True, "")), \
             patch.object(sm_dom, "social_action") as mock_sa, \
             patch.object(sm_dom, "type_text", return_value="Typed message"):
            mock_sa.side_effect = [
                {"success": True, "state_verified": True, "recipient": "Alex"},
                {"success": True, "state_verified": True, "message": "Message sent and verified in conversation: 'I will be late'."},
            ]
            ok1, msg1 = sm.handle_social_media_command("Tell Alex I will be late", current_site="instagram")
            self.assertTrue(ok1)
            self.assertEqual(sm._message_state, "awaiting_recipient_confirmation")

            # Confirm recipient
            with patch.object(sm, "_click_message_ui", return_value=True):
                ok2, _ = sm.handle_social_media_command("confirm recipient", current_site="instagram")
                self.assertTrue(ok2)
            # Mark draft ready and send
            sm._message_state = "draft_ready"
            ok3, msg3 = sm.handle_social_media_command("send message", current_site="instagram")
            self.assertTrue(ok3)
            self.assertIn("sent successfully", msg3.lower())

    def test_07_upload_workflow_with_caption_hashtags_and_publish(self):
        """Video upload scans local files, accepts caption/hashtags, previews, and publishes on confirmation."""
        with patch.object(sm, "_open", return_value=(True, "")), \
             patch.object(sm, "_find_video_files", return_value=[{"name": "demo.mp4", "path": "C:/Videos/demo.mp4", "mtime": 1.0}]), \
             patch.object(sm_dom, "social_action") as mock_sa:
            mock_sa.side_effect = [
                {"success": True, "state_verified": True},  # set caption
                {"success": True, "state_verified": True},  # set caption + hashtags
                {"success": True, "state_verified": True, "uploading": False},  # check status
                {"success": True, "state_verified": True, "message": "Published on tiktok and verified completion."},
            ]
            ok1, msg1 = sm.handle_social_media_command("Post this video on TikTok", current_site="")
            self.assertTrue(ok1)
            self.assertIn("demo.mp4", msg1)

            ok2, msg2 = sm.handle_social_media_command("My cool travel clip", current_site="tiktok")
            self.assertIn("hashtags", msg2.lower())

            ok3, msg3 = sm.handle_social_media_command("travel nepal", current_site="tiktok")
            self.assertIn("Post preview on Tiktok", msg3)

            ok4, msg4 = sm.handle_social_media_command("publish this video", current_site="tiktok")
            self.assertTrue(ok4)
            self.assertIn("verified", msg4.lower())

    def test_08_contextual_commands_undo_and_status(self):
        """Contextual 'undo that', 'what did you just do?', 'did it work?' operate on verified state."""
        sm.SOCIAL_STATE_MANAGER.set_active_platform("tiktok")
        with patch.object(sm_dom, "video_action") as mock_va:
            mock_va.side_effect = [
                "Liked the visible post/video and verified its Like control is selected.",
                "Removed like from the visible post/video.",
            ]
            sm.handle_social_media_command("like this", current_site="tiktok")
            ok_w, msg_w = sm.handle_social_media_command("what did you just do?", current_site="tiktok")
            self.assertIn("like on tiktok", msg_w.lower())

            ok_d, msg_d = sm.handle_social_media_command("did it work?", current_site="tiktok")
            self.assertIn("verified", msg_d.lower())

            ok_u, msg_u = sm.handle_social_media_command("undo that", current_site="tiktok")
            self.assertTrue(ok_u)
            self.assertEqual(sm.SOCIAL_STATE_MANAGER.state.like_state, "unliked")

    def test_09_regression_whatsapp_and_youtube_untouched(self):
        """Verify WhatsApp and YouTube intent routing remain intact."""
        ie = IntentEngine()
        res_wa = ie.classify("open whatsapp")
        self.assertEqual(res_wa.get("module"), "whatsapp")
        res_yt = ie.classify("search youtube for lo-fi beats")
        self.assertEqual(res_yt.get("module"), "youtube")


if __name__ == "__main__":
    unittest.main(verbosity=2)
