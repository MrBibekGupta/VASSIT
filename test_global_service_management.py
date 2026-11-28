"""
Automated Test Suite for VA Assist Global Service Management System
Tests all 12 core scenarios:
1. Facebook -> Browser Search -> Facebook
2. Gmail -> Compose -> Browser Search -> Resume Gmail
3. YouTube -> Gmail -> YouTube
4. Instagram -> Computer Control
5. Browser Search -> Gmail
6. Gmail conversation correction commands stay in Gmail
7. Video control commands route to the correct platform
8. Ambiguous commands trigger contextual clarification / routing
9. Switching services does not lose pending email drafts across multiple hops
10. Global voice listening continues while service conversation is active
11. New service request is not blocked by an unfinished service
12. Sensitive actions (sending email) strictly require confirmation
"""

import os
import unittest
from unittest.mock import patch, MagicMock

# Enable test mode
os.environ["VA_ASSIST_TEST_MODE"] = "1"

from backend.service_manager import (
    SERVICE_MANAGER,
    GLOBAL_ROUTER,
    SERVICE_EMAIL,
    SERVICE_BROWSER,
    SERVICE_COMPUTER_CONTROL,
    SERVICE_INSTAGRAM,
    SERVICE_FACEBOOK,
    SERVICE_TIKTOK,
    SERVICE_YOUTUBE,
)
from backend import dispatcher, gmail_control
from backend.intent_engine import GLOBAL_CONTEXT, normalize_text


class TestGlobalServiceManagement(unittest.TestCase):

    def setUp(self):
        # Reset state before each test
        SERVICE_MANAGER.reset_state()
        GLOBAL_CONTEXT.set_active_platform("web")
        GLOBAL_CONTEXT.clear_confirmation()
        GLOBAL_CONTEXT.clear_pending_clarification()
        gmail_control.cancel_draft()
        dispatcher.set_active_social_platform("")

    def tearDown(self):
        SERVICE_MANAGER.reset_state()
        gmail_control.cancel_draft()
        GLOBAL_CONTEXT.clear_confirmation()

    # -------------------------------------------------------------
    # Scenario 1: Facebook -> Browser Search -> Facebook
    # -------------------------------------------------------------
    @patch("backend.browser_control.open_url", return_value=True)
    @patch("backend.browser_control.search_site", return_value=(True, "Searching Google for python tutorials"))
    @patch("backend.social_media.handle_command", return_value=(True, "Navigating to next video on Facebook"))
    def test_01_facebook_browser_facebook_flow(self, mock_soc, mock_search, mock_open):
        # Step 1: Open Facebook
        ok, msg = dispatcher.execute_command("open facebook")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_FACEBOOK)
        self.assertEqual(dispatcher.get_active_social_platform(), "facebook")

        # Step 2: Switch to Google search
        ok, msg = dispatcher.execute_command("search for python tutorials on google")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_BROWSER)

        # Step 3: Switch back to Facebook
        ok, msg = dispatcher.execute_command("open facebook")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_FACEBOOK)
        self.assertEqual(dispatcher.get_active_social_platform(), "facebook")

        # Step 4: Continuation command on Facebook
        ok, msg = dispatcher.execute_command("next video")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_FACEBOOK)

    # -------------------------------------------------------------
    # Scenario 2: Gmail -> Compose -> Browser Search -> Resume Gmail
    # -------------------------------------------------------------
    @patch("backend.gmail_control._open_url", return_value=True)
    @patch("backend.browser_control.search_site", return_value=(True, "Searching Google for Balen Shah"))
    def test_02_gmail_compose_search_resume_flow(self, mock_search, mock_open):
        # Step 1: Start composing email
        ok, msg = dispatcher.execute_command("compose an email to test@example.com")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_EMAIL)
        st = gmail_control.get_draft_state()
        self.assertEqual(st["draft"]["recipient"], "test@example.com")

        # Step 2: Dictate subject
        ok, msg = dispatcher.execute_command("subject is Project Roadmap")
        self.assertTrue(ok)
        st = gmail_control.get_draft_state()
        self.assertEqual(st["draft"]["subject"].lower(), "project roadmap")

        # Step 3: User gets interrupted and searches Google
        ok, msg = dispatcher.execute_command("search Balen Shah on google")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_BROWSER)

        # Confirm the draft was preserved
        tasks = SERVICE_MANAGER.get_preserved_tasks()
        self.assertIn(SERVICE_EMAIL, tasks)
        preserved = tasks[SERVICE_EMAIL]
        self.assertEqual(preserved.state["draft"]["recipient"], "test@example.com")
        self.assertEqual(preserved.state["draft"]["subject"].lower(), "project roadmap")

        # Step 4: User resumes email
        ok, msg = dispatcher.execute_command("continue my email")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_EMAIL)

        # Confirm restored draft state in gmail_control
        resumed_st = gmail_control.get_draft_state()
        self.assertEqual(resumed_st["draft"]["recipient"], "test@example.com")
        self.assertEqual(resumed_st["draft"]["subject"].lower(), "project roadmap")
        self.assertIn("Resumed your email draft", msg)

    # -------------------------------------------------------------
    # Scenario 3: YouTube -> Gmail -> YouTube
    # -------------------------------------------------------------
    @patch("backend.browser_control.open_url", return_value=True)
    @patch("backend.social_media.handle_social_media_command", return_value=(True, "Toggled YouTube playback."))
    @patch("backend.gmail_control._open_url", return_value=True)
    def test_03_youtube_gmail_youtube_flow(self, mock_gmail, mock_yt_play, mock_open):
        # Step 1: Open YouTube
        ok, msg = dispatcher.execute_command("open youtube")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_YOUTUBE)

        # Step 2: Switch to Gmail
        ok, msg = dispatcher.execute_command("check my emails")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_EMAIL)

        # Step 3: Switch back to YouTube
        ok, msg = dispatcher.execute_command("open youtube")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_YOUTUBE)

        # Step 4: Play/Pause controls YouTube
        ok, msg = dispatcher.execute_command("pause video")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_YOUTUBE)
        mock_yt_play.assert_called()

    # -------------------------------------------------------------
    # Scenario 4: Instagram -> Computer Control
    # -------------------------------------------------------------
    @patch("backend.browser_control.open_url", return_value=True)
    @patch("backend.app_launcher.launch_application", return_value=(True, "Launched Notepad."))
    def test_04_instagram_to_computer_control(self, mock_launcher, mock_open):
        # Step 1: Open Instagram
        ok, msg = dispatcher.execute_command("open instagram")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_INSTAGRAM)

        # Step 2: Open Notepad
        ok, msg = dispatcher.execute_command("open notepad")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_COMPUTER_CONTROL)
        mock_launcher.assert_called_with("notepad")

    # -------------------------------------------------------------
    # Scenario 5: Browser Search -> Gmail without explicit exit
    # -------------------------------------------------------------
    @patch("backend.browser_control.search_site", return_value=(True, "Searching Google"))
    @patch("backend.gmail_control._open_url", return_value=True)
    def test_05_browser_to_gmail_seamless(self, mock_gmail, mock_search):
        # Step 1: User is searching browser
        ok, msg = dispatcher.execute_command("search on google for latest news")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_BROWSER)

        # Step 2: Direct switch to Gmail
        ok, msg = dispatcher.execute_command("compose an email")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_EMAIL)
        self.assertIn("Who is the recipient?", msg)

    # -------------------------------------------------------------
    # Scenario 6: Gmail conversation correction commands stay in Gmail
    # -------------------------------------------------------------
    @patch("backend.gmail_control._open_url", return_value=True)
    def test_06_gmail_field_corrections_flow(self, mock_open):
        # Start compose
        dispatcher.execute_command("compose an email to bob@example.com")
        dispatcher.execute_command("subject is Initial Meeting")
        dispatcher.execute_command("email body is Let us meet tomorrow at 10")

        # Now issue field corrections
        ok, msg = dispatcher.execute_command("change subject to Updated Strategy Meeting")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_EMAIL)
        self.assertEqual(gmail_control.get_draft_state()["draft"]["subject"].lower(), "updated strategy meeting")

        ok, msg = dispatcher.execute_command("change recipient to alice@example.com")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_EMAIL)
        self.assertEqual(gmail_control.get_draft_state()["draft"]["recipient"].lower(), "alice@example.com")

        ok, msg = dispatcher.execute_command("change body to Let us meet on Friday instead")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_EMAIL)
        self.assertEqual(gmail_control.get_draft_state()["draft"]["body"].lower(), "let us meet on friday instead")

    # -------------------------------------------------------------
    # Scenario 7: Video control commands route to the correct platform
    # -------------------------------------------------------------
    @patch("backend.browser_control.open_url", return_value=True)
    @patch("backend.social_media.handle_social_media_command", return_value=(True, "Video action executed."))
    def test_07_video_controls_platform_routing(self, mock_soc, mock_open):
        # Test Instagram active
        dispatcher.execute_command("open instagram")
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_INSTAGRAM)
        ok, msg = dispatcher.execute_command("unmute video")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_INSTAGRAM)

        # Test TikTok active
        dispatcher.execute_command("open tiktok")
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_TIKTOK)
        ok, msg = dispatcher.execute_command("next video")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_TIKTOK)

        # Test YouTube active
        dispatcher.execute_command("open youtube")
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_YOUTUBE)
        ok, msg = dispatcher.execute_command("next video")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_YOUTUBE)
        mock_soc.assert_called()

    # -------------------------------------------------------------
    # Scenario 8: Ambiguity resolution
    # -------------------------------------------------------------
    @patch("backend.browser_modules.youtube.youtube_control.search_youtube", return_value=(True, "Searching YouTube"))
    @patch("backend.browser_control.search_site", return_value=(True, "Searching Google"))
    def test_08_ambiguity_resolution(self, mock_google, mock_yt_search):
        # 1. When on YouTube, generic "search for cat videos" routes to YouTube
        dispatcher.execute_command("open youtube")
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_YOUTUBE)
        ok, msg = dispatcher.execute_command("search for cat videos")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_YOUTUBE)
        mock_yt_search.assert_called_with("cat videos")

        # 2. When user explicitly says "search for python on google", routes to Browser
        ok, msg = dispatcher.execute_command("search for python on google")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_BROWSER)

    # -------------------------------------------------------------
    # Scenario 9: Multi-hop service switching preserves email drafts
    # -------------------------------------------------------------
    @patch("backend.gmail_control._open_url", return_value=True)
    @patch("backend.browser_control.open_url", return_value=True)
    @patch("backend.browser_control.search_site", return_value=(True, "Searching Google"))
    def test_09_multihop_task_preservation(self, mock_search, mock_browser_open, mock_gmail_open):
        # Compose draft
        dispatcher.execute_command("compose an email to manager@company.com")
        dispatcher.execute_command("subject is Quarterly Performance")
        dispatcher.execute_command("email body is The quarterly revenue exceeded target by 15 percent.")

        # Hop 1: Switch to YouTube
        dispatcher.execute_command("open youtube")
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_YOUTUBE)
        self.assertIn(SERVICE_EMAIL, SERVICE_MANAGER.get_preserved_tasks())

        # Hop 2: Switch to Facebook
        dispatcher.execute_command("open facebook")
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_FACEBOOK)
        self.assertIn(SERVICE_EMAIL, SERVICE_MANAGER.get_preserved_tasks())

        # Hop 3: Switch to Browser search
        dispatcher.execute_command("search on google for inflation data")
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_BROWSER)
        self.assertIn(SERVICE_EMAIL, SERVICE_MANAGER.get_preserved_tasks())

        # Now resume draft
        ok, msg = dispatcher.execute_command("resume my email draft")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_EMAIL)
        st = gmail_control.get_draft_state()
        self.assertEqual(st["draft"]["recipient"].lower(), "manager@company.com")
        self.assertEqual(st["draft"]["subject"].lower(), "quarterly performance")
        self.assertEqual(st["draft"]["body"].lower(), "the quarterly revenue exceeded target by 15 percent")

    # -------------------------------------------------------------
    # Scenario 10: Non-blocking voice listener & instant commands
    # -------------------------------------------------------------
    def test_10_non_blocking_continuous_listening(self):
        # Set service to email
        SERVICE_MANAGER.switch_service(SERVICE_EMAIL, reason="Testing listener")
        # Global voice command like "get time" executes instantly
        ok, msg = dispatcher.execute_command("what is the time")
        self.assertTrue(ok)
        self.assertIn("The current time is", msg)

    # -------------------------------------------------------------
    # Scenario 11: Unfinished service does not block new service
    # -------------------------------------------------------------
    @patch("backend.gmail_control._open_url", return_value=True)
    @patch("backend.browser_control.open_url", return_value=True)
    def test_11_unfinished_service_does_not_block_switch(self, mock_open_url, mock_gmail_open):
        # Halfway through drafting (only recipient set)
        dispatcher.execute_command("compose an email to client@example.com")
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_EMAIL)

        # User suddenly wants to open Instagram without finishing the email
        ok, msg = dispatcher.execute_command("open instagram")
        self.assertTrue(ok)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_INSTAGRAM)
        self.assertIn("Instagram is open", msg)

    # -------------------------------------------------------------
    # Scenario 12: Sensitive actions (sending email) require confirmation
    # -------------------------------------------------------------
    @patch("backend.gmail_control._open_url", return_value=True)
    def test_12_email_sending_requires_explicit_confirmation(self, mock_gmail_open):
        # Set up draft
        dispatcher.execute_command("compose an email to ceo@example.com")
        dispatcher.execute_command("subject is Urgent Approval")
        dispatcher.execute_command("email body is Please approve budget proposal")

        # Review draft asks for confirmation
        ok, msg = dispatcher.execute_command("review draft")
        self.assertTrue(ok)
        self.assertIn("Would you like me to send this email now?", msg)
        self.assertIsNotNone(GLOBAL_CONTEXT.pending_confirmation)
        self.assertEqual(GLOBAL_CONTEXT.pending_confirmation["action"], "gmail_send")

        # Reject confirmation
        ok, cancel_msg = dispatcher.execute_command("no")
        self.assertTrue(ok)
        self.assertIn("Email cancelled", cancel_msg)
        self.assertIsNone(GLOBAL_CONTEXT.pending_confirmation)

        # Compose again and accept confirmation
        dispatcher.execute_command("compose an email to ceo@example.com")
        dispatcher.execute_command("subject is Urgent Approval")
        dispatcher.execute_command("email body is Please approve budget proposal")
        dispatcher.execute_command("send email")  # Requests confirmation
        self.assertIsNotNone(GLOBAL_CONTEXT.pending_confirmation)

        ok, confirm_msg = dispatcher.execute_command("yes")
        self.assertTrue(ok)
        self.assertIn("confirmed and submitted", confirm_msg)


if __name__ == "__main__":
    unittest.main()
