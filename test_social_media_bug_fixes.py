import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from backend.intent_engine import IntentEngine, GLOBAL_CONTEXT
from backend.browser_modules.social_media import social_media as sm
from backend.conversational_ai.ai_provider import LocalHeuristicProvider
from backend.extension_bridge import BRIDGE


class TestSocialMediaBugFixes(unittest.TestCase):
    def setUp(self):
        GLOBAL_CONTEXT.set_active_platform("web")
        sm._post_draft_state = "idle"
        sm._post_draft_data = {"platform": "", "content": ""}
        sm._upload_state = "idle"
        sm._comment_state = "idle"
        sm._message_state = "idle"
        sm._pending_social_confirm = None
        sm.SOCIAL_STATE_MANAGER.set_active_platform("")
        self.engine = IntentEngine(GLOBAL_CONTEXT)

    def test_bug1_write_one_post_uses_active_facebook_platform(self):
        GLOBAL_CONTEXT.set_active_platform("facebook")
        res = self.engine.classify("Write one post.")
        self.assertEqual(res.get("module"), "social")

        ok, msg = sm.handle_social_media_command("Write one post.", current_site="facebook")
        self.assertTrue(ok)
        self.assertIn("facebook", msg.lower())
        self.assertNotIn("which platform", msg.lower())
        self.assertNotIn("what platform", msg.lower())
        self.assertEqual(sm._post_draft_state, "awaiting_content")

        # Follow-up turn stays inside active social post draft workflow
        res2 = self.engine.classify("Happy Monday everyone!")
        self.assertEqual(res2.get("module"), "social")
        ok2, msg2 = sm.handle_social_media_command("Happy Monday everyone!", current_site="facebook")
        self.assertTrue(ok2)
        self.assertIn("Happy Monday everyone!", msg2)
        self.assertEqual(sm._post_draft_state, "review")

        # Cancel cleans up
        ok3, _ = sm.handle_social_media_command("cancel", current_site="facebook")
        self.assertTrue(ok3)
        self.assertEqual(sm._post_draft_state, "idle")

    def test_bug2_greeting_does_not_override_posting_intent(self):
        GLOBAL_CONTEXT.set_active_platform("facebook")
        res = self.engine.classify("Hey how are I want to post this.")
        self.assertEqual(res.get("module"), "social")

        ok, msg = sm.handle_social_media_command("Hey how are I want to post this.", current_site="facebook")
        self.assertTrue(ok)
        self.assertIn("facebook", msg.lower())
        self.assertNotIn("doing well", msg.lower())

        # Also ensure LocalHeuristicProvider does not treat actionable tasks as pure greetings
        provider = LocalHeuristicProvider()
        ok_ai, ans_ai = provider.generate_response([{"role": "user", "content": "Hey how are I want to post this."}])
        self.assertFalse(ok_ai)

    def test_bug8_search_for_pcps_college_is_web_search_not_org_info(self):
        res = self.engine.classify("Search for PCPS College.")
        self.assertEqual(res.get("intent"), "web_search")
        self.assertEqual(res.get("module"), "search")
        self.assertIn("pcps college", res.get("query", "").lower())

        # Explicit business/local queries still route to website_info
        loc_res = self.engine.classify("Where is PCPS College?")
        self.assertEqual(loc_res.get("intent"), "org_location")
        self.assertEqual(loc_res.get("module"), "website_info")

        contact_res = self.engine.classify("Contact details of PCPS College")
        self.assertEqual(contact_res.get("intent"), "org_contact")
        self.assertEqual(contact_res.get("module"), "website_info")

    def test_bugs_3_to_7_extension_bridge_and_content_js_contracts(self):
        bridge = type(BRIDGE)()

        # Bug 3/5: verified unmute preserving playback
        bridge.send_command_sync = lambda action, payload: {
            "success": True,
            "state_verified": True,
            "before_state": {"paused": False, "muted": True, "volume": 0},
            "actual_state": {"paused": False, "muted": False, "volume": 1.0},
            "message": "Video sound is on.",
        }
        ok, msg = bridge.video_action("instagram", "unmute")
        self.assertTrue(ok)
        self.assertEqual(msg, "Video sound is on.")

        # Bug 4: verified play
        bridge.send_command_sync = lambda action, payload: {
            "success": True,
            "state_verified": True,
            "before_state": {"paused": True},
            "actual_state": {"paused": False},
            "message": "Instagram video is playing.",
        }
        ok, msg = bridge.video_action("instagram", "play")
        self.assertTrue(ok)
        self.assertEqual(msg, "Instagram video is playing.")

        # Bug 6: verified TikTok next_video
        bridge.send_command_sync = lambda action, payload: {
            "success": True,
            "state_verified": True,
            "verified": True,
            "message": "Moved to the next video.",
        }
        ok, msg = bridge.next_video("tiktok")
        self.assertTrue(ok)
        self.assertEqual(msg, "Moved to the next video.")

        # Bug 7: TikTok mute checks actual_state.muted
        bridge.send_command_sync = lambda action, payload: {
            "success": True,
            "state_verified": True,
            "before_state": {"muted": False, "volume": 1.0, "paused": False},
            "actual_state": {"muted": True, "volume": 0.0, "paused": False},
            "message": "Video sound is off.",
        }
        ok, msg = bridge.video_action("tiktok", "mute")
        self.assertTrue(ok)
        self.assertEqual(msg, "Video sound is off.")

        # Check content.js contains our targeted fixes
        with open("frontend/chrome-extension/content.js", "r", encoding="utf-8") as f:
            js = f.read()
        self.assertIn("findTikTokAudioButton", js)
        self.assertIn("waitForTikTokChange", js)
        self.assertIn("playWaitStart", js)
        self.assertIn("indicatesMuted", js)
        self.assertIn("handleFacebookComposePost", js)
        self.assertIn("autoplay_gesture_required", js)
        self.assertIn("#contenteditable-root", js)

    def test_phase1_no_duplicate_assistant_db_writes_or_listening_broadcast(self):
        from backend import dispatcher
        from backend.conversation_manager import CONVERSATION_MANAGER

        calls = []
        orig_coll = CONVERSATION_MANAGER._collection
        orig_rec = CONVERSATION_MANAGER.record_assistant_response
        orig_tts = dispatcher._tts_speaker
        orig_db_saver = dispatcher._db_saver
        db_saver_calls = []

        class _DummyColl:
            pass

        try:
            CONVERSATION_MANAGER._collection = _DummyColl()
            CONVERSATION_MANAGER.record_assistant_response = lambda resp, lang="en", extra=None: calls.append((resp, lang))
            dispatcher._tts_speaker = None
            dispatcher._db_saver = lambda u, a, l="en": db_saver_calls.append((u, a, l))
            dispatcher.speak_and_record("hello", "Hello there!")
        finally:
            CONVERSATION_MANAGER._collection = orig_coll
            CONVERSATION_MANAGER.record_assistant_response = orig_rec
            dispatcher._tts_speaker = orig_tts
            dispatcher._db_saver = orig_db_saver

        self.assertEqual(len(calls), 1, "record_assistant_response must be called exactly once per turn")
        self.assertEqual(len(db_saver_calls), 0, "_db_saver must not double-record when CONVERSATION_MANAGER is active")

        with open("backend/voice_service.py", "r", encoding="utf-8") as f:
            vs_src = f.read()
        self.assertIn("Do not broadcast", vs_src)

    def test_phase2_facebook_draft_extraction_and_publish_flow(self):
        GLOBAL_CONTEXT.set_active_platform("facebook")
        ok1, _ = sm.handle_social_media_command("Write one post.", current_site="facebook")
        self.assertTrue(ok1)
        self.assertEqual(sm._post_draft_state, "awaiting_content")

        raw_ut = "I want to write this: Hey, it's me Vivek, and today I am testing my first Facebook post using Virtual Assist AI."
        ok2, msg2 = sm.handle_social_media_command(raw_ut, current_site="facebook")
        self.assertTrue(ok2)
        self.assertEqual(sm._post_draft_state, "review")
        self.assertEqual(
            sm._post_draft_data["content"],
            "Hey, it's me Vivek, and today I am testing my first Facebook post using Virtual Assist AI.",
        )
        self.assertNotIn("I want to write this", msg2)

        published_payloads = []
        orig_run = sm.BasePlatformAdapter._run_dom_social
        try:
            def _fake_run(self_adapter, action, payload=None):
                published_payloads.append((action, payload))
                return True, {"success": True, "state_verified": True, "message": "Published your Facebook post and verified the composer closed."}
            sm.BasePlatformAdapter._run_dom_social = _fake_run
            ok3, msg3 = sm.handle_social_media_command("post it", current_site="facebook")
        finally:
            sm.BasePlatformAdapter._run_dom_social = orig_run

        self.assertTrue(ok3)
        self.assertEqual(len(published_payloads), 1)
        self.assertEqual(published_payloads[0][0], "compose_post")
        self.assertTrue(published_payloads[0][1]["publish"])
        self.assertEqual(sm._post_draft_state, "idle")
        self.assertIn("Published your Facebook post", msg3)

    def test_phase3_autoplay_restriction_honesty(self):
        bridge = type(BRIDGE)()
        bridge.send_command_sync = lambda action, payload: {
            "success": False,
            "state_verified": False,
            "result_type": "unmute_paused",
            "error_code": "autoplay_gesture_required",
            "before_state": {"paused": False, "muted": True},
            "actual_state": {"paused": True, "muted": False},
        }
        ok, msg = bridge.video_action("instagram", "unmute")
        self.assertFalse(ok)
        self.assertIn("Chrome blocked unmuting", msg)

    def test_phase4_and_5_comment_box_and_navigation_intents(self):
        for cmd in ("Open Facebook home page.", "Go to Facebook home."):
            r = self.engine.classify(cmd)
            self.assertEqual(r.get("intent"), "open_social", f"Failed for {cmd}: {r}")
            self.assertEqual(r.get("platform"), "facebook")

        GLOBAL_CONTEXT.set_active_platform("facebook")
        for cmd in (
            "Watch video.",
            "Open video.",
            "Take the next video.",
            "Open comment box.",
            "Play the video.",
            "Pause the video.",
            "Unmute the video.",
        ):
            r = self.engine.classify(cmd)
            self.assertEqual(r.get("intent"), "social_video_control", f"Failed for {cmd}: {r}")
            self.assertEqual(r.get("module"), "social")

    def test_dec4_phase1_routing_and_phase2_draft_isolation(self):
        # 1. open YouTube homepage -> open_social / open_youtube (platform=youtube, never Email.com)
        r_yt = self.engine.classify("open YouTube homepage")
        self.assertIn(r_yt.get("intent"), ("open_social", "open_youtube"))
        if r_yt.get("intent") == "open_social":
            self.assertEqual(r_yt.get("platform"), "youtube")

        # 2. open video in Instagram must NOT open Instagram messages
        called_actions = []
        orig_open_video = sm.BasePlatformAdapter.open_video
        orig_pause = sm.BasePlatformAdapter.pause
        try:
            sm.BasePlatformAdapter.open_video = lambda self_a, kind="reels": (called_actions.append(("open_video", self_a.platform, kind)) or True, f"Opening {self_a.platform} {kind}")
            sm.BasePlatformAdapter.pause = lambda self_a: (called_actions.append(("pause", self_a.platform)) or True, f"Paused {self_a.platform}")

            ok_ig, msg_ig = sm.handle_social_media_command("open video in Instagram", current_site="facebook")
            self.assertTrue(ok_ig)
            self.assertIn(("open_video", "instagram", "reels"), called_actions)
            self.assertNotIn("message", msg_ig.lower())

            # 3. pause the video in Facebook must pause, NOT open Reels
            ok_fb, _ = sm.handle_social_media_command("pause the video in Facebook", current_site="instagram")
            self.assertTrue(ok_fb)
            self.assertIn(("pause", "facebook"), called_actions)
        finally:
            sm.BasePlatformAdapter.open_video = orig_open_video
            sm.BasePlatformAdapter.pause = orig_pause

        # 4. Draft isolation: open video / posted / open the story must NOT overwrite Facebook draft
        sm._post_draft_state = "review"
        sm._post_draft_data = {"platform": "facebook", "content": "My real post"}
        for non_draft in ("open video", "posted", "open the story"):
            sm.handle_social_media_command(non_draft, current_site="facebook")
            self.assertEqual(sm._post_draft_data["content"], "My real post")

        # Note: open video while draft active should NOT hijack in IntentEngine
        GLOBAL_CONTEXT.set_active_platform("facebook")
        r_ov = self.engine.classify("open video")
        self.assertEqual(r_ov.get("intent"), "social_video_control")

    def test_dec4_phase4_comment_extraction_and_phase5_word_and_phase6_bbc(self):
        # Phase 4: "write a comment hello" -> extracts "hello" and does NOT auto-submit
        from backend.browser_modules.social_media import browser_dom
        drafted = []
        orig_dom_social = browser_dom.social_action
        try:
            browser_dom.social_action = lambda plat, act, payload=None: (drafted.append((plat, act, payload)) or {"success": True, "state_verified": True})
            ok_c, msg_c = sm.handle_social_media_command("write a comment hello", current_site="facebook")
        finally:
            browser_dom.social_action = orig_dom_social
        self.assertTrue(ok_c)
        self.assertEqual(sm._comment_draft, "hello")
        self.assertEqual(sm._comment_state, "draft_ready")
        self.assertIn("should i post it", msg_c.lower())
        self.assertTrue(all(act != "submit_comment" for _, act, _ in drafted))

        # Phase 5: Word close & open file folders escape Word
        from backend.service_manager import SERVICE_MANAGER, SERVICE_WORD, SERVICE_AI_ASSISTANT
        SERVICE_MANAGER.switch_service(SERVICE_WORD, reason="test")
        GLOBAL_CONTEXT.set_active_platform("word")
        try:
            r_close = self.engine.classify("close Microsoft Word")
            self.assertIn(r_close.get("intent"), ("word_close", "global_close"))
            r_files = self.engine.classify("open file folders")
            self.assertEqual(r_files.get("intent"), "open_app_or_site")
            self.assertEqual(r_files.get("target"), "file explorer")
        finally:
            SERVICE_MANAGER.switch_service(SERVICE_AI_ASSISTANT, reason="cleanup")
            GLOBAL_CONTEXT.set_active_platform("web")

        # Phase 5: WordCommandInterpreter & polished/verbatim modes
        from backend.word_controller.word_command_interpreter import WORD_COMMAND_INTERPRETER
        self.assertEqual(WORD_COMMAND_INTERPRETER.interpret("close Microsoft Word", "dictation_active")["intent"], "close_word")
        self.assertEqual(WORD_COMMAND_INTERPRETER.interpret("enable polished dictation", "dictation_active")["params"]["mode"], "polished")
        self.assertEqual(WORD_COMMAND_INTERPRETER.interpret("verbatim mode", "dictation_active")["params"]["mode"], "verbatim")

        # Phase 6: BBC headline description scoping
        with open("frontend/chrome-extension/content.js", "r", encoding="utf-8") as f:
            js = f.read()
        self.assertIn("[data-testid='card-description']", js)
        self.assertIn("alreadyUsed", js)

    def test_global_close_intents_safety_and_recovery_greeting(self):
        from backend import dispatcher
        from pathlib import Path
        from backend import extension_bridge

        # 1. Intent classification across all required variations
        expected_targets = {
            "Close Facebook.": ("global_close", "facebook"),
            "Close YouTube.": ("global_close", "youtube"),
            "Close Instagram.": ("global_close", "instagram"),
            "Close this video.": ("global_close", "media_player"),
            "Close this Reel.": ("global_close", "media_player"),
            "Close the current tab.": ("close_browser_tab", None),
            "Close this website.": ("global_close", "browser_tab"),
            "Close Word.": ("global_close", "word"),
            "Close this document.": ("global_close", "word"),
            "Close the current window.": ("global_close", "window"),
            "Exit this application.": ("global_close", "application"),
            "Stop what you're doing.": ("global_close", "active_task"),
            "Cancel this task.": ("global_close", "active_task"),
            "Close it.": ("global_close", "contextual"),
            "Close VA Assist.": ("application_shutdown", None),
        }
        for cmd, (exp_intent, exp_target) in expected_targets.items():
            r = self.engine.classify(cmd)
            self.assertEqual(r.get("intent"), exp_intent, f"Failed for {cmd}: {r}")
            if exp_target is not None:
                self.assertEqual(r.get("target"), exp_target, f"Target mismatch for {cmd}: {r}")

        # 2. Ambiguous "Close it." with no active context asks clarification
        GLOBAL_CONTEXT.set_active_platform("")
        dispatcher._active_social_platform = ""
        orig_conn = extension_bridge.BRIDGE.is_connected
        orig_url = extension_bridge.BRIDGE.get_current_url
        orig_close_tab = extension_bridge.BRIDGE.close_current_tab
        try:
            extension_bridge.BRIDGE.is_connected = lambda: False
            ok_amb, msg_amb = dispatcher._execute_global_close("contextual")
            self.assertFalse(ok_amb)
            self.assertIn("what would you like me to close", msg_amb.lower())

            # 3. Unrelated tab safety: Close Facebook while Chrome is on youtube.com
            extension_bridge.BRIDGE.is_connected = lambda: True
            extension_bridge.BRIDGE.get_current_url = lambda: "https://www.youtube.com/watch?v=123"
            closed_tabs = []
            extension_bridge.BRIDGE.close_current_tab = lambda: (closed_tabs.append(1) or True, "Closed")
            ok_unrel, msg_unrel = dispatcher._execute_global_close("facebook")
            self.assertTrue(ok_unrel)
            self.assertEqual(len(closed_tabs), 0)
            self.assertIn("cleared pending tasks", msg_unrel.lower())

            # 4. Matching active tab closes + speaks recovery greeting once
            extension_bridge.BRIDGE.get_current_url = lambda: "https://www.facebook.com/"
            ok_fb, msg_fb = dispatcher._execute_global_close("facebook")
            self.assertTrue(ok_fb)
            self.assertEqual(len(closed_tabs), 1)
            self.assertEqual(msg_fb.count("What can I help you with now?"), 1)

            # 5. Failed tab closure explains honestly without recovery greeting
            extension_bridge.BRIDGE.close_current_tab = lambda: (False, "Tab close failed.")
            ok_fail, msg_fail = dispatcher._execute_global_close("browser_tab")
            self.assertFalse(ok_fail)
            self.assertNotIn("What can I help you with now?", msg_fail)
        finally:
            extension_bridge.BRIDGE.is_connected = orig_conn
            extension_bridge.BRIDGE.get_current_url = orig_url
            extension_bridge.BRIDGE.close_current_tab = orig_close_tab

        # 6. Cancel active social draft returns recovery greeting once
        sm._post_draft_state = "review"
        sm._post_draft_data = {"platform": "facebook", "content": "Hello"}
        ok_cancel, msg_cancel = dispatcher._execute_global_close("active_task")
        self.assertTrue(ok_cancel)
        self.assertEqual(sm._post_draft_state, "idle")
        self.assertEqual(msg_cancel.count("What can I help you with now?"), 1)

        # 7. Unsaved Word warning + confirmation
        from backend.word_controller import WORD_SESSION_MANAGER, WORD_DIALOGUE_MANAGER, STATE_DICTATION_ACTIVE, STATE_IDLE
        orig_word_state = WORD_SESSION_MANAGER.state
        orig_word_handle = WORD_DIALOGUE_MANAGER.handle_user_input
        try:
            WORD_SESSION_MANAGER.set_state(STATE_DICTATION_ACTIVE)
            ok_warn, msg_warn = dispatcher._execute_global_close("word", confirmed_unsaved=False)
            self.assertTrue(ok_warn)
            self.assertIn("unsaved changes", msg_warn.lower())
            self.assertIsNotNone(GLOBAL_CONTEXT.pending_confirmation)

            WORD_DIALOGUE_MANAGER.handle_user_input = lambda cmd, broadcast_fn=None: (True, "Microsoft Word is closed.", {"word_closed": True})
            ok_conf, msg_conf = dispatcher._execute_global_close("word", confirmed_unsaved=True)
            self.assertTrue(ok_conf)
            self.assertEqual(msg_conf.count("What can I help you with now?"), 1)
        finally:
            WORD_SESSION_MANAGER.set_state(orig_word_state if orig_word_state else STATE_IDLE)
            WORD_DIALOGUE_MANAGER.handle_user_input = orig_word_handle
            GLOBAL_CONTEXT.clear_confirmation()

    def test_reel_sharing_with_friend_selection_all_14_cases(self):
        # Reset Reel share state
        sm._reel_share_state = "idle"
        sm._reel_share_data = {
            "platform": "", "reel_id": "", "reel_url": "", "recipients": [],
            "selected_recipient": None, "started_at": 0.0, "last_send_key": "",
        }

        # 1. Intent classification for natural Reel-sharing variations & platform context
        for cmd in (
            "Share this Reel with my friend.",
            "Send this Reel to my friend.",
            "Share this video with someone.",
            "Send the current video to Ram.",
            "Share this post with Bibek.",
            "Share this Reel on Instagram.",
            "Send this to my friend.",
            "Share the current TikTok video.",
            "Share this Facebook Reel.",
        ):
            r = self.engine.classify(cmd)
            self.assertEqual(r.get("module"), "social", f"Failed intent for {cmd}: {r}")

        # 2-4. Detecting active Reel, opening Share, extracting & reading top 3 in order
        sample_recipients = [
            {"index": 1, "name": "Ram"},
            {"index": 2, "name": "Bibek"},
            {"index": 3, "name": "Suman"},
        ]
        send_calls = []
        orig_run = sm.BasePlatformAdapter._run_dom_social
        try:
            def _fake_dom(self_a, action, payload=None):
                if action == "share_open_and_list_recipients":
                    return True, {
                        "success": True,
                        "state_verified": True,
                        "reel_id": "reel_abc_123",
                        "reel_url": f"https://www.{self_a.platform}.com/reel/reel_abc_123/",
                        "recipients": sample_recipients,
                    }
                if action == "share_select_and_send":
                    send_calls.append((self_a.platform, payload))
                    return True, {
                        "success": True,
                        "state_verified": True,
                        "message": f"Sent the {self_a.platform.title()} Reel to {payload['recipient_name']} and verified delivery.",
                    }
                if action == "share_verify_in_conversation":
                    return True, {"success": True, "state_verified": True}
                return False, {}

            sm.BasePlatformAdapter._run_dom_social = _fake_dom

            # Open Share on Instagram & read top 3 in exact order
            ok1, msg1 = sm.handle_social_media_command("Share this Reel on Instagram.", current_site="instagram")
            self.assertTrue(ok1)
            self.assertEqual(sm._reel_share_state, "awaiting_recipient")
            self.assertIn("Number 1, Ram.", msg1)
            self.assertIn("Number 2, Bibek.", msg1)
            self.assertIn("Number 3, Suman.", msg1)
            self.assertLess(msg1.index("Number 1, Ram."), msg1.index("Number 2, Bibek."))
            self.assertLess(msg1.index("Number 2, Bibek."), msg1.index("Number 3, Suman."))

            # Ordinary video command must NOT become a recipient name
            ok_vid, msg_vid = sm.handle_social_media_command("pause", current_site="instagram")
            self.assertTrue(ok_vid)
            self.assertEqual(sm._reel_share_state, "awaiting_recipient")
            self.assertIn("selecting a friend", msg_vid.lower())

            # 8. Reject invalid recipient number
            ok_bad, msg_bad = sm.handle_social_media_command("Send to number 5.", current_site="instagram")
            self.assertFalse(ok_bad)
            self.assertEqual(sm._reel_share_state, "awaiting_recipient")

            # 5 & 9. Select by number -> requires explicit confirmation (does NOT auto-send)
            ok2, msg2 = sm.handle_social_media_command("Send to number 2.", current_site="instagram")
            self.assertTrue(ok2)
            self.assertEqual(sm._reel_share_state, "awaiting_send_confirmation")
            self.assertIn("Bibek", msg2)
            self.assertIn("Would you like me to send", msg2)
            self.assertEqual(len(send_calls), 0)

            # 10. Cancel before sending
            ok_can, msg_can = sm.handle_social_media_command("Cancel sharing.", current_site="instagram")
            self.assertTrue(ok_can)
            self.assertEqual(sm._reel_share_state, "cancelled")
            self.assertEqual(len(send_calls), 0)

            # 6 & 11 & 12. Select by name + confirm + verified send + duplicate-send prevention
            ok3, _ = sm.handle_social_media_command("Share this Facebook Reel.", current_site="facebook")
            self.assertTrue(ok3)
            ok4, msg4 = sm.handle_social_media_command("I want to send it to Suman.", current_site="facebook")
            self.assertTrue(ok4)
            self.assertEqual(sm._reel_share_state, "awaiting_send_confirmation")
            self.assertIn("Suman", msg4)

            ok5, msg5 = sm.handle_social_media_command("Yes, send it.", current_site="facebook")
            self.assertTrue(ok5)
            self.assertEqual(sm._reel_share_state, "completed")
            self.assertEqual(len(send_calls), 1)
            self.assertEqual(send_calls[0][1]["recipient_name"], "Suman")
            self.assertIn("verified", msg5.lower())

            # 7. Duplicate contact names ask for clarification
            sample_recipients_dup = [
                {"index": 1, "name": "Ram"},
                {"index": 2, "name": "Bibek"},
                {"index": 3, "name": "Ram"},
            ]
            sm.BasePlatformAdapter._run_dom_social = lambda self_a, action, payload=None: (
                (True, {"success": True, "state_verified": True, "reel_id": "r2", "reel_url": "u2", "recipients": sample_recipients_dup})
                if action == "share_open_and_list_recipients"
                else (False, {})
            )
            sm.handle_social_media_command("Share the current TikTok video.", current_site="tiktok")
            ok_dup, msg_dup = sm.handle_social_media_command("Send to Ram.", current_site="tiktok")
            self.assertTrue(ok_dup)
            self.assertEqual(sm._reel_share_state, "awaiting_recipient")
            self.assertIn("multiple contacts named Ram", msg_dup)

            # 14. Interference check: comment/post workflows remain isolated
            sm._reel_share_state = "idle"
            sm._post_draft_state = "idle"
            ok_post, _ = sm.handle_social_media_command("Write one post.", current_site="facebook")
            self.assertTrue(ok_post)
            self.assertEqual(sm._post_draft_state, "awaiting_content")
            self.assertEqual(sm._reel_share_state, "idle")
        finally:
            sm.BasePlatformAdapter._run_dom_social = orig_run
            sm._reel_share_state = "idle"
            sm._post_draft_state = "idle"

    def test_unified_messaging_44_commands_and_whatsapp_integration(self):
        # Reset states
        sm._msg_platform_pending = {"active": False, "recipient": "", "content": "", "started_at": 0.0}
        sm._message_state = "idle"
        sm._message_candidates = []
        sm._message_draft_parts = []
        sm._message_recipient = ""
        sm._message_recipient_confirmed = False
        sm._last_msg_send_key = ""

        # 1. Verify all 44 natural command categories classify without falling to Google Search / post creation
        sample_44 = [
            "Open WhatsApp.", "Message Ram on WhatsApp.", "Send a message to Bibek.",
            "Find Suman on WhatsApp.", "Send this message to Ram.", "Reply to the latest message.",
            "Continue my conversation with Bibek.", "Share this Reel on WhatsApp.",
            "Send this video to number 2.", "Cancel WhatsApp message.",
            "Open Messenger.", "Message Ram on Facebook.", "Send this post to Bibek.",
            "Share this Reel with my friend.", "Find Suman in Messenger.", "Reply to Ram.",
            "Send this video to number 1.", "Cancel the message.",
            "Open Instagram messages.", "DM Ram.", "Send a message to Bibek.",
            "Share this Reel with Suman.", "Send this post to number 2.",
            "Reply to the latest Instagram message.", "Find my friend in Instagram messages.",
            "Cancel sharing.", "Open TikTok messages.", "Message Ram on TikTok.",
            "Send this video to Bibek.", "Share this video with my friend.",
            "Find Suman.", "Send to number 3.", "Reply to the latest message.",
            "Cancel TikTok message.", "Send this message.", "Change the recipient.",
            "Change the message.", "Read the message before sending.", "Confirm and send.",
            "Don't send it.", "Cancel this task.", "Close the messaging window.",
            "Start a new message.", "Which platform am I using?",
        ]
        for cmd in sample_44:
            if cmd in {"Find Suman.", "Send to number 3.", "Reply to the latest message."}:
                GLOBAL_CONTEXT.set_active_platform("tiktok")
            else:
                GLOBAL_CONTEXT.set_active_platform("web")
            r = self.engine.classify(cmd)
            self.assertNotEqual(r.get("intent"), "web_search", f"Unexpected web_search for {cmd}: {r}")

        # 2. Workflow A: "Send a message to my friend Ram." -> asks platform -> "WhatsApp." -> hands off to WhatsApp
        GLOBAL_CONTEXT.set_active_platform("web")
        sm.SOCIAL_STATE_MANAGER.set_active_platform("")
        ok_p, msg_p = sm.handle_social_media_command("Send a message to my friend Ram.", current_site="")
        self.assertTrue(ok_p)
        self.assertIn("which platform", msg_p.lower())
        self.assertTrue(sm._msg_platform_pending["active"])
        self.assertEqual(sm._msg_platform_pending["recipient"], "ram")

        from backend.browser_modules.web_whatsapp import WHATSAPP_DIALOGUE_MANAGER
        wa_calls = []
        orig_wa = WHATSAPP_DIALOGUE_MANAGER.handle_user_input
        try:
            WHATSAPP_DIALOGUE_MANAGER.handle_user_input = lambda txt, broadcast_fn=None: (wa_calls.append(txt) or True, f"WA:{txt}")
            ok_wa, msg_wa = sm.handle_social_media_command("WhatsApp.", current_site="")
            self.assertTrue(ok_wa)
            self.assertEqual(wa_calls, ["send message to ram"])
            self.assertFalse(sm._msg_platform_pending["active"])
        finally:
            WHATSAPP_DIALOGUE_MANAGER.handle_user_input = orig_wa
            GLOBAL_CONTEXT.set_active_platform("web")

        # 3. Social inbox: list top 3 -> select by number -> draft -> change message -> read -> confirm -> duplicate-send prevention & delivery verification
        class _FakeDom:
            def __init__(self):
                self.send_calls = 0
                self.mode = "sent"

            def social_action(self, plat, act, payload=None):
                if act == "inbox_list_chats":
                    return {"success": True, "state_verified": True, "chats": ["Ram Sharma", "Ram Gupta", "Suman"]}
                if act == "inbox_open_chat":
                    return {"success": True, "state_verified": True, "recipient": payload.get("recipient")}
                if act == "inbox_send_message":
                    self.send_calls += 1
                    if self.mode == "uncertain":
                        return {"success": False, "state_verified": False, "delivery_status": "uncertain", "message": "The send action was completed, but I couldn't verify whether the message was delivered."}
                    if self.mode == "failed":
                        return {"success": False, "state_verified": False, "delivery_status": "failed", "message": "I couldn't send the message. The platform did not confirm the result."}
                    return {"success": True, "state_verified": True, "delivery_status": "sent", "message": f"Your message has been sent to Ram Sharma on {plat.title()}."}
                return {"success": True, "state_verified": True}

            def type_text(self, plat, kind, text):
                return f"Typed '{text}'."

        fake_dom = _FakeDom()
        orig_get_dom = sm._browser_dom
        orig_open = sm._open
        try:
            sm._browser_dom = lambda: fake_dom
            sm._open = lambda plat, url: (True, "")

            ok_open, msg_open = sm._begin_message_flow("facebook")
            self.assertTrue(ok_open)
            self.assertIn("Ram Sharma", msg_open)
            self.assertIn("Ram Gupta", msg_open)
            self.assertIn("Suman", msg_open)

            ok_sel, msg_sel = sm.handle_social_media_command("Send to number 1.", current_site="facebook")
            self.assertTrue(ok_sel)
            self.assertIn("Ram Sharma", msg_sel)
            self.assertEqual(sm._message_state, "awaiting_text")

            ok_txt, _ = sm.handle_social_media_command("Hello Ram, how are you?", current_site="facebook")
            self.assertTrue(ok_txt)
            self.assertEqual(sm._message_state, "draft_ready")

            ok_read, msg_read = sm.handle_social_media_command("Read the message before sending.", current_site="facebook")
            self.assertTrue(ok_read)
            self.assertIn("Hello Ram, how are you?", msg_read)

            ok_send, msg_send = sm.handle_social_media_command("Yes, send it.", current_site="facebook")
            self.assertTrue(ok_send)
            self.assertIn("sent successfully to Ram Sharma", msg_send)
            self.assertEqual(fake_dom.send_calls, 1)
            self.assertEqual(sm._message_state, "idle")

            # Duplicate send prevention on repeated recognition
            sm._message_state = "draft_ready"
            sm._message_recipient = "Ram Sharma"
            sm._message_recipient_confirmed = True
            sm._message_platform = "facebook"
            sm._message_draft_parts = ["Hello Ram, how are you?"]
            ok_dup_send, msg_dup_send = sm._send_draft()
            self.assertTrue(ok_dup_send)
            self.assertIn("Already sent", msg_dup_send)
            self.assertEqual(fake_dom.send_calls, 1)

            # Uncertain delivery reporting (no retry)
            fake_dom.mode = "uncertain"
            sm._last_msg_send_key = ""
            ok_unc, msg_unc = sm._send_draft()
            self.assertFalse(ok_unc)
            self.assertIn("couldn't verify", msg_unc.lower())
            self.assertEqual(fake_dom.send_calls, 2)

            # Failed send reporting (preserves draft)
            fake_dom.mode = "failed"
            sm._message_state = "draft_ready"
            sm._message_recipient = "Ram Sharma"
            sm._message_recipient_confirmed = True
            sm._message_platform = "facebook"
            sm._message_draft_parts = ["Test fail"]
            ok_fail, msg_fail = sm._send_draft()
            self.assertFalse(ok_fail)
            self.assertIn("Draft was preserved", msg_fail)
        finally:
            sm._browser_dom = orig_get_dom
            sm._open = orig_open
            sm._message_state = "idle"
            sm._message_draft_parts = []
            sm._message_recipient = ""
            sm._message_recipient_confirmed = False
            sm._last_msg_send_key = ""

    def test_facebook_draft_lifecycle_and_platform_isolation(self):
        from backend import dispatcher
        from pathlib import Path
        from backend import extension_bridge

        sm._post_draft_state = "idle"
        sm._post_draft_data = {"platform": "", "content": ""}
        sm._pending_social_confirm = None

        # 1. Create first Facebook post -> new empty draft
        GLOBAL_CONTEXT.set_active_platform("facebook")
        ok1, msg1 = sm.handle_social_media_command("Create a post", current_site="facebook")
        self.assertTrue(ok1)
        self.assertEqual(sm._post_draft_state, "awaiting_content")
        self.assertEqual(sm._post_draft_data["content"], "")
        self.assertIn("facebook", msg1.lower())

        # 2. Enter post content -> saved in current draft
        ok2, msg2 = sm.handle_social_media_command("Testing my clean Facebook post", current_site="facebook")
        self.assertTrue(ok2)
        self.assertEqual(sm._post_draft_state, "review")
        self.assertEqual(sm._post_draft_data["content"], "Testing my clean Facebook post")

        # 3 & 4 & 5. Cancel / Discard variations ("cancel cancel", "Discard the post", "Don't publish", "Forget this draft")
        for cancel_cmd in ("cancel cancel", "Discard the post", "DON'T PUBLISH", "Forget this draft"):
            sm._post_draft_state = "review"
            sm._post_draft_data = {"platform": "facebook", "content": "Old stale content"}
            ok_c, msg_c = sm.handle_social_media_command(cancel_cmd, current_site="facebook")
            self.assertTrue(ok_c)
            self.assertEqual(sm._post_draft_state, "idle", f"Failed to clear state on {cancel_cmd}")
            self.assertEqual(sm._post_draft_data["content"], "", f"Failed to clear content on {cancel_cmd}")
            self.assertEqual(msg_c, "Facebook post discarded. What else would you like to do on Facebook?")

        # 6. Create another post after cancellation -> fresh draft (never inherits old content)
        ok_new, msg_new = sm.handle_social_media_command("create one post", current_site="facebook")
        self.assertTrue(ok_new)
        self.assertEqual(sm._post_draft_state, "awaiting_content")
        self.assertEqual(sm._post_draft_data["content"], "")

        # Also starting "create one post" while an old draft is in review starts a fresh draft
        sm._post_draft_state = "review"
        sm._post_draft_data = {"platform": "facebook", "content": "Old draft"}
        ok_new2, _ = sm.handle_social_media_command("create one post", current_site="facebook")
        self.assertTrue(ok_new2)
        self.assertEqual(sm._post_draft_state, "awaiting_content")
        self.assertEqual(sm._post_draft_data["content"], "")

        # 7 & 8. Close Facebook with pending draft -> state cleared; Open Facebook -> fresh context
        sm._post_draft_state = "review"
        sm._post_draft_data = {"platform": "facebook", "content": "Draft before close"}
        r_close_comp = self.engine.classify("Close Facebook completely")
        self.assertEqual(r_close_comp.get("intent"), "global_close")
        self.assertEqual(r_close_comp.get("target"), "facebook")
        r_exit_fb = self.engine.classify("Exit Facebook")
        self.assertEqual(r_exit_fb.get("intent"), "global_close")
        self.assertEqual(r_exit_fb.get("target"), "facebook")

        orig_conn = extension_bridge.BRIDGE.is_connected
        try:
            extension_bridge.BRIDGE.is_connected = lambda: False
            ok_cf, _ = dispatcher._execute_global_close("facebook")
            self.assertTrue(ok_cf)
            self.assertEqual(sm._post_draft_state, "idle")
            self.assertEqual(sm._post_draft_data["content"], "")
        finally:
            extension_bridge.BRIDGE.is_connected = orig_conn

        r_reopen = self.engine.classify("Open Facebook")
        self.assertEqual(r_reopen.get("intent"), "open_social")
        self.assertEqual(r_reopen.get("platform"), "facebook")
        self.assertEqual(sm._post_draft_state, "idle")

        # 9, 10, 11, 12. Platform context isolation: Instagram / TikTok commands do NOT touch Facebook draft
        sm._post_draft_state = "review"
        sm._post_draft_data = {"platform": "facebook", "content": "Facebook only draft"}
        r_ig_rep = self.engine.classify("Instagram open Instagram")
        self.assertEqual(r_ig_rep.get("intent"), "open_social")
        self.assertEqual(r_ig_rep.get("platform"), "instagram")

        called = []
        orig_ov = sm.BasePlatformAdapter.open_video
        orig_nv = sm.BasePlatformAdapter.next_video
        orig_pause = sm.BasePlatformAdapter.pause
        try:
            sm.BasePlatformAdapter.open_video = lambda self_a, kind="reels": (called.append(("open_video", self_a.platform, kind)) or True, f"Opening {self_a.platform} {kind}")
            sm.BasePlatformAdapter.next_video = lambda self_a: (called.append(("next_video", self_a.platform)) or True, "Moved to the next video.")
            sm.BasePlatformAdapter.pause = lambda self_a: (called.append(("pause", self_a.platform)) or True, "Paused")

            # Open Instagram Reels with an old Facebook draft
            ok_igr, msg_igr = sm.handle_social_media_command("open reels", current_site="instagram")
            self.assertTrue(ok_igr)
            self.assertIn(("open_video", "instagram", "reels"), called)
            self.assertNotIn("Facebook only draft", msg_igr)

            # Next video on TikTok with an old Facebook draft
            ok_ttn, msg_ttn = sm.handle_social_media_command("next video", current_site="tiktok")
            self.assertTrue(ok_ttn)
            self.assertIn(("next_video", "tiktok"), called)
            self.assertNotIn("Facebook only draft", msg_ttn)

            # 13. Cancel post followed by Facebook video command -> video command executes
            ok_cf2, _ = sm.handle_social_media_command("cancel the post", current_site="facebook")
            self.assertTrue(ok_cf2)
            self.assertEqual(sm._post_draft_state, "idle")
            ok_fbv, _ = sm.handle_social_media_command("pause video", current_site="facebook")
            self.assertTrue(ok_fbv)
            self.assertIn(("pause", "facebook"), called)
        finally:
            sm.BasePlatformAdapter.open_video = orig_ov
            sm.BasePlatformAdapter.next_video = orig_nv
            sm.BasePlatformAdapter.pause = orig_pause

        # 14 & 15. Confirm post publishing + publishing failure preserves honesty
        sm._post_draft_state = "review"
        sm._post_draft_data = {"platform": "facebook", "content": "Safe publish test"}
        orig_run = sm.BasePlatformAdapter._run_dom_social
        try:
            sm.BasePlatformAdapter._run_dom_social = lambda self_a, act, payload=None: (False, {"success": False, "state_verified": False, "message": "Post button disabled."})
            ok_fail_pub, msg_fail_pub = sm.handle_social_media_command("publish", current_site="facebook")
            self.assertFalse(ok_fail_pub)
            self.assertIn("Post button disabled", msg_fail_pub)
        finally:
            sm.BasePlatformAdapter._run_dom_social = orig_run
            sm._post_draft_state = "idle"
            sm._post_draft_data = {"platform": "", "content": ""}

        # Verify Google search and headline reading remain unaffected
        GLOBAL_CONTEXT.set_active_platform("web")
        self.assertEqual(self.engine.classify("Search for Python tutorials").get("intent"), "web_search")
        self.assertEqual(self.engine.classify("Read the headlines").get("intent"), "read_headlines")

    def test_facebook_video_targeting_comment_priority_and_visible_composer(self):
        from pathlib import Path
        from backend import extension_bridge

        # 1. Verify content.js current-video targeting contracts (scoped to active.container, no global/scroll)
        content_js = Path("frontend/chrome-extension/content.js").read_text(encoding="utf-8")
        self.assertIn("Current Facebook video container not found.", content_js)
        self.assertIn("Could not locate the comment control inside the currently visible Facebook video.", content_js)
        self.assertIn("open_composer", content_js)
        self.assertIn("close_composer", content_js)

        # 2. Comment workflow & intent priority (Like the video / Yes send it / Cancel comment)
        orig_connected = extension_bridge.BRIDGE.is_connected
        orig_social_action = extension_bridge.BRIDGE.social_action
        orig_video_action = extension_bridge.BRIDGE.video_action
        actions_called = []

        def fake_video_action(platform, command):
            actions_called.append((platform, command, {}))
            if command == "like":
                return True, "Liked the current Facebook video and verified its state."
            return True, f"Executed {command} on {platform}."

        def fake_social_action(platform, action, payload=None):
            actions_called.append((platform, action, payload or {}))
            if action == "like":
                return {"success": True, "state_verified": True, "liked": True, "message": "Liked the current Facebook video and verified its state."}
            if action == "open_comments":
                return {"success": True, "state_verified": True, "message": "The comment box is open. What would you like to comment?"}
            if action == "write_comment":
                return {"success": True, "state_verified": True, "message": f"Drafted comment: '{(payload or {}).get('text', '')}'."}
            if action == "submit_comment":
                return {"success": True, "state_verified": True, "message": f"Posted comment: '{(payload or {}).get('text', '')}'."}
            if action == "open_composer":
                return {"success": True, "state_verified": True, "composer_open": True, "message": "Your Facebook post composer is open."}
            if action == "compose_post":
                if (payload or {}).get("publish"):
                    return {"success": True, "state_verified": True, "message": "Published your Facebook post and verified the composer closed."}
                return {"success": True, "state_verified": True, "message": f"Entered your Facebook post draft: \"{(payload or {}).get('content', '')}\"."}
            if action == "close_composer":
                return {"success": True, "state_verified": True, "message": "Closed the Facebook post composer."}
            return {"success": True, "state_verified": True, "message": "OK"}

        try:
            extension_bridge.BRIDGE.is_connected = lambda: True
            extension_bridge.BRIDGE.social_action = fake_social_action
            extension_bridge.BRIDGE.video_action = fake_video_action
            GLOBAL_CONTEXT.set_active_platform("facebook")
            sm._set_comment_state("idle", "IDLE")
            sm._comment_draft = ""

            # Open comment box -> COMMENT_BOX_OPEN
            ok_open, msg_open = sm.handle_social_media_command("Open comment box", current_site="facebook")
            self.assertTrue(ok_open)
            self.assertEqual(sm._comment_state, "awaiting_text")
            self.assertEqual(sm._comment_lifecycle_state, "WAITING_FOR_COMMENT")
            self.assertTrue(msg_open.startswith("The comment box is open. What would you like to comment?"))

            # "Like the video" while comment box is open -> executes Like, NOT captured as comment text
            ok_like, _ = sm.handle_social_media_command("Like the video", current_site="facebook")
            self.assertTrue(ok_like)
            self.assertEqual(sm._comment_draft, "")
            self.assertTrue(any(a == "like" for _, a, _ in actions_called))

            # "Write a comment hello" -> captures "hello", asks confirmation
            ok_wc, msg_wc = sm.handle_social_media_command("Write a comment hello", current_site="facebook")
            self.assertTrue(ok_wc)
            self.assertEqual(sm._comment_draft, "hello")
            self.assertEqual(sm._comment_state, "draft_ready")
            self.assertEqual(sm._comment_lifecycle_state, "AWAITING_COMMENT_CONFIRMATION")
            self.assertIn("Your comment is: hello", msg_wc)

            # "Yes send it" -> submits "hello" (does NOT append "yes send it")
            ok_send, _ = sm.handle_social_media_command("Yes send it", current_site="facebook")
            self.assertTrue(ok_send)
            self.assertEqual(sm._comment_state, "idle")
            self.assertEqual(sm._comment_lifecycle_state, "COMMENT_SUBMITTED")
            self.assertEqual(sm._comment_draft, "")
            submitted_payloads = [p for _, a, p in actions_called if a == "submit_comment"]
            self.assertEqual(submitted_payloads[-1].get("text"), "hello")

            # Cancel another comment -> clears draft & keeps Facebook active
            sm.handle_social_media_command("Open comment box", current_site="facebook")
            sm.handle_social_media_command("Nice video", current_site="facebook")
            self.assertEqual(sm._comment_draft, "Nice video")
            ok_cc, msg_cc = sm.handle_social_media_command("Cancel comment", current_site="facebook")
            self.assertTrue(ok_cc)
            self.assertEqual(sm._comment_state, "idle")
            self.assertEqual(sm._comment_lifecycle_state, "COMMENT_CANCELLED")
            self.assertEqual(sm._comment_draft, "")
            self.assertEqual(msg_cc, "Your comment draft has been cancelled. What else would you like to do on Facebook?")

            # 3. Visible Facebook Post Composer + Live Dictation + Stop + Cancel + Publish
            actions_called.clear()
            sm._post_draft_state = "idle"
            sm._post_draft_data = {"platform": "", "content": ""}

            ok_cp, msg_cp = sm.handle_social_media_command("Create a post", current_site="facebook")
            self.assertTrue(ok_cp)
            self.assertEqual(msg_cp, "Your Facebook post composer is open. What would you like to post?")
            self.assertTrue(any(a == "open_composer" for _, a, _ in actions_called))

            # Dictate segments
            sm.handle_social_media_command("Hello everyone", current_site="facebook")
            sm.handle_social_media_command("Today is sunny", current_site="facebook")
            self.assertEqual(sm._post_draft_data["content"], "Hello everyone Today is sunny")
            self.assertEqual(sm._post_draft_state, "awaiting_content")

            # Stop command -> finalizes without adding "stop" and enters REVIEW_PENDING
            ok_stop, msg_stop = sm.handle_social_media_command("Stop", current_site="facebook")
            self.assertTrue(ok_stop)
            self.assertEqual(sm._post_draft_state, "review")
            self.assertEqual(sm._post_lifecycle_state, "AWAITING_PUBLISH_CONFIRMATION")
            self.assertEqual(sm._post_draft_data["content"], "Hello everyone Today is sunny")
            self.assertIn("Your draft is:", msg_stop)
            self.assertIn("Hello everyone Today is sunny", msg_stop)

            # Cancel the post -> dismisses composer & clears draft
            ok_canp, msg_canp = sm.handle_social_media_command("Cancel the post", current_site="facebook")
            self.assertTrue(ok_canp)
            self.assertEqual(sm._post_draft_state, "idle")
            self.assertEqual(msg_canp, "Facebook post discarded. What else would you like to do on Facebook?")
            self.assertTrue(any(a == "close_composer" for _, a, _ in actions_called))

            # Repeat & Publish with explicit confirmation
            sm.handle_social_media_command("Create a post", current_site="facebook")
            sm.handle_social_media_command("Live test post", current_site="facebook")
            sm.handle_social_media_command("Stop", current_site="facebook")
            ok_pub, msg_pub = sm.handle_social_media_command("Post it", current_site="facebook")
            self.assertTrue(ok_pub)
            self.assertEqual(sm._post_draft_state, "idle")
            self.assertIn("published successfully", msg_pub.lower())
        finally:
            extension_bridge.BRIDGE.is_connected = orig_connected
            extension_bridge.BRIDGE.social_action = orig_social_action
            extension_bridge.BRIDGE.video_action = orig_video_action
            sm._set_comment_state("idle", "IDLE")
            sm._comment_draft = ""
            sm._post_draft_state = "idle"
            sm._post_draft_data = {"platform": "", "content": ""}

    def test_facebook_messenger_voice_and_reel_sharing_all_17_cases(self):
        from pathlib import Path
        from backend import dispatcher

        # Verify content.js strict current-Reel & Messenger verification contracts
        content_js = Path("frontend/chrome-extension/content.js").read_text(encoding="utf-8")
        self.assertIn("inbox_verify_open", content_js)
        self.assertIn("recipient_mismatch", content_js)
        self.assertIn("Could not reliably identify the currently visible Facebook Reel.", content_js)

        orig_open = sm._open
        orig_sa = sm.BasePlatformAdapter._run_dom_social
        orig_type = sm_dom.type_text if "sm_dom" in globals() else None
        from backend.browser_modules.social_media import browser_dom as _bdom
        orig_bdom_sa = _bdom.social_action
        orig_bdom_type = _bdom.type_text
        orig_bdom_va = _bdom.video_action

        class FakeMessengerDom:
            def __init__(self):
                self.verify_ok = True
                self.chats = ["Anil Sharma", "Sita Gautam", "Ram Thapa"]
                self.send_calls = 0
                self.share_send_calls = 0
                self.active_reel_ok = True

            def social_action(self, plat, act, payload=None):
                payload = payload or {}
                if act == "inbox_verify_open":
                    return (
                        {"success": True, "state_verified": True, "message": "The message box is open. Would you like to send a message or share something?"}
                        if self.verify_ok else
                        {"success": False, "state_verified": False, "message": "Messenger interface did not load."}
                    )
                if act == "inbox_list_chats":
                    return (
                        {"success": True, "state_verified": True, "chats": self.chats}
                        if self.chats else
                        {"success": False, "state_verified": False, "chats": [], "message": "No visible conversations found."}
                    )
                if act == "inbox_open_chat":
                    rec = payload.get("recipient", "")
                    if rec.lower() == "anil" and self.chats == ["Anil Sharma", "Anil Thapa", "Sita Gautam"]:
                        return {
                            "success": True, "state_verified": True, "ambiguous": True,
                            "matches": [{"index": 1, "name": "Anil Sharma"}, {"index": 2, "name": "Anil Thapa"}],
                        }
                    full = next((c for c in self.chats if rec.lower() in c.lower()), rec)
                    return {"success": True, "state_verified": True, "recipient": full}
                if act == "inbox_send_message":
                    self.send_calls += 1
                    return {
                        "success": True, "state_verified": True, "delivery_status": "sent",
                        "message": f"Your message has been sent to {payload.get('recipient', 'Anil Sharma')} (verified).",
                    }
                if act == "share_open_and_list_recipients":
                    if not self.active_reel_ok:
                        return {"success": False, "state_verified": False, "reason": "no_active_reel", "message": "Could not reliably identify the currently visible Facebook Reel."}
                    return {
                        "success": True, "state_verified": True, "reel_id": "fb_reel_99",
                        "reel_url": "https://www.facebook.com/reel/fb_reel_99/",
                        "recipients": [{"index": 1, "name": "Anil Sharma"}, {"index": 2, "name": "Sita Gautam"}, {"index": 3, "name": "Ram Thapa"}],
                    }
                if act == "share_select_and_send":
                    self.share_send_calls += 1
                    return {"success": True, "state_verified": True, "message": f"Sent the Facebook Reel to {payload.get('recipient_name')} and verified delivery."}
                return {"success": True, "state_verified": True, "message": "OK"}

        fake = FakeMessengerDom()
        try:
            sm._open = lambda plat, url: (True, "")
            _bdom.social_action = fake.social_action
            _bdom.type_text = lambda plat, purpose, txt: f"Typed: {txt}"
            _bdom.video_action = lambda plat, act: f"Executed {act} on {plat}"
            sm._message_state = "idle"
            sm._message_candidates = []
            sm._message_draft_parts = []
            sm._message_recipient = ""
            sm._message_recipient_confirmed = False
            sm._last_msg_send_key = ""
            sm._reel_share_state = "idle"
            GLOBAL_CONTEXT.set_active_platform("facebook")

            # 1. Open Messenger variations
            for cmd in ("Open message box.", "Open my messages.", "Open Messenger.", "I want to message someone."):
                self.assertEqual(self.engine.classify(cmd).get("module"), "social", cmd)
                ok_o, msg_o = sm.handle_social_media_command(cmd, current_site="facebook")
                self.assertTrue(ok_o)
                self.assertIn("1: Anil Sharma", msg_o)

            # 2. Read three most recent conversations
            self.assertEqual(self.engine.classify("Show my recent conversations.").get("module"), "social")
            ok_rc, msg_rc = sm.handle_social_media_command("Show my recent conversations.", current_site="facebook")
            self.assertTrue(ok_rc)
            self.assertIn("1. Anil Sharma", msg_rc)
            self.assertIn("2. Sita Gautam", msg_rc)
            self.assertIn("3. Ram Thapa", msg_rc)

            # 4. Select by conversation number ("Send it to the first person." / "Choose the second conversation.")
            ok_s1, msg_s1 = sm.handle_social_media_command("Send it to the first person.", current_site="facebook")
            self.assertTrue(ok_s1)
            self.assertIn("Your conversation with Anil Sharma is open. What message would you like to send?", msg_s1)
            self.assertEqual(sm._message_state, "awaiting_text")

            # 9. Prevent video/comment commands from entering message text
            ok_v, _ = sm.handle_social_media_command("Like this video", current_site="facebook")
            self.assertTrue(ok_v)
            self.assertEqual(sm._message_draft_parts, [])

            # 6 & 7. Compose text message & confirm ("Yes, send it.")
            ok_comp, msg_comp = sm.handle_social_media_command("Hello Anil, how are you?", current_site="facebook")
            self.assertTrue(ok_comp)
            self.assertIn("Your message is: Hello Anil, how are you?", msg_comp)
            self.assertEqual(sm._message_state, "draft_ready")

            ok_send, msg_send = sm.handle_social_media_command("Yes, send it.", current_site="facebook")
            self.assertTrue(ok_send)
            self.assertIn("sent successfully to Anil Sharma", msg_send)
            self.assertEqual(sm._message_state, "idle")
            self.assertEqual(fake.send_calls, 1)

            # 3 & 8. Select by name ("Send a message to Anil.") & Cancel ("Cancel message.")
            ok_na, msg_na = sm.handle_social_media_command("Send a message to Anil.", current_site="facebook")
            self.assertTrue(ok_na)
            self.assertEqual(msg_na, "You're messaging Anil Sharma. What would you like to say?")
            sm.handle_social_media_command("Test draft", current_site="facebook")
            ok_cm, msg_cm = sm.handle_social_media_command("Cancel message.", current_site="facebook")
            self.assertTrue(ok_cm)
            self.assertEqual(sm._message_state, "idle")
            self.assertEqual(sm._message_draft_parts, [])

            # 5. Handle duplicate contact names without auto-selecting
            fake.chats = ["Anil Sharma", "Anil Thapa", "Sita Gautam"]
            sm._message_candidates = []
            ok_dup, msg_dup = sm.handle_social_media_command("Send a message to Anil.", current_site="facebook")
            self.assertTrue(ok_dup)
            self.assertIn("Anil Sharma", msg_dup)
            self.assertIn("Anil Thapa", msg_dup)
            self.assertEqual(sm._message_state, "awaiting_recipient_choice")

            # 10, 11, 12, 14. Share current Reel -> select recipient -> confirm -> duplicate prevention
            fake.chats = ["Anil Sharma", "Sita Gautam", "Ram Thapa"]
            sm._message_state = "idle"
            ok_sh, msg_sh = sm.handle_social_media_command("Share this Reel with the first person.", current_site="facebook")
            self.assertTrue(ok_sh)
            self.assertEqual(sm._reel_share_state, "awaiting_send_confirmation")
            ok_sh_yes, msg_sh_yes = sm.handle_social_media_command("Yes", current_site="facebook")
            self.assertTrue(ok_sh_yes)
            self.assertIn("Anil Sharma", msg_sh_yes)
            self.assertEqual(fake.share_send_calls, 1)

            # 13. Fail closed when current Reel cannot be identified
            fake.active_reel_ok = False
            ok_no_reel, msg_no_reel = sm.handle_social_media_command("Share this Reel.", current_site="facebook")
            self.assertFalse(ok_no_reel)
            self.assertIn("couldn't identify an active Reel", msg_no_reel)

            # 15 & 16. Clearing pending state on Close Facebook and Open Instagram
            sm._message_state = "draft_ready"
            sm._message_platform = "facebook"
            sm._message_recipient = "Anil Sharma"
            sm._message_draft_parts = ["Pending text"]
            dispatcher._execute_global_close("facebook")
            self.assertEqual(sm._message_state, "idle")

            sm._message_state = "awaiting_text"
            sm._message_platform = "facebook"
            sm.handle_social_media_command("Open Instagram", current_site="facebook")
            self.assertEqual(sm._message_state, "idle")

            # 17. Loading failures & missing DOM elements
            fake.verify_ok = False
            ok_fail_open, _ = sm.handle_social_media_command("Open message box.", current_site="facebook")
            self.assertFalse(ok_fail_open)
            fake.chats = []
            ok_fail_rc, _ = sm.handle_social_media_command("Show my recent conversations.", current_site="facebook")
            self.assertFalse(ok_fail_rc)

            # Verify dashboard state getter returns expected structure
            dash = sm.get_messenger_dashboard_state()
            self.assertIn("messageState", dash)
            self.assertIn("recentConversations", dash)
            self.assertIn("reelShareState", dash)
        finally:
            sm._open = orig_open
            _bdom.social_action = orig_bdom_sa
            _bdom.type_text = orig_bdom_type
            _bdom.video_action = orig_bdom_va
            sm._message_state = "idle"
            sm._message_candidates = []
            sm._message_draft_parts = []
            sm._message_recipient = ""
            sm._message_recipient_confirmed = False
            sm._reel_share_state = "idle"

    def test_create_post_open_composer_and_comment_review_immutability(self):
        from pathlib import Path
        from backend import extension_bridge

        # 1-4. Verify content.js handles open_composer / create_post and async comment polling
        content_js = Path("frontend/chrome-extension/content.js").read_text(encoding="utf-8")
        self.assertIn('action === "open_composer" || action === "create_post"', content_js)
        self.assertIn("pollStart", content_js)
        self.assertIn("[role='complementary']", content_js)

        orig_connected = extension_bridge.BRIDGE.is_connected
        orig_social_action = extension_bridge.BRIDGE.social_action
        orig_video_action = extension_bridge.BRIDGE.video_action
        calls = []
        submit_should_fail = {"flag": False}

        def fake_sa(plat, act, payload=None):
            payload = payload or {}
            calls.append((plat, act, payload))
            if act == "open_composer":
                return {"success": True, "state_verified": True, "composer_open": True, "message": "Your Facebook post composer is open."}
            if act == "open_comments":
                return {"success": True, "state_verified": True, "message": "The comment box is open. What would you like to comment?"}
            if act == "write_comment":
                return {"success": True, "state_verified": True, "message": f"Drafted comment: '{payload.get('text', '')}'."}
            if act == "submit_comment":
                if submit_should_fail["flag"]:
                    return {"success": False, "state_verified": False, "message": "Could not verify comment appeared."}
                return {"success": True, "state_verified": True, "message": f"Posted comment and verified it appears on the page: '{payload.get('text', '')}'."}
            return {"success": True, "state_verified": True, "message": "OK"}

        try:
            extension_bridge.BRIDGE.is_connected = lambda: True
            extension_bridge.BRIDGE.social_action = fake_sa
            extension_bridge.BRIDGE.video_action = lambda p, c: (calls.append((p, c, {})) or True, f"Executed {c}")

            # 1 & 2. "Create post" maps to social and reaches open_composer
            GLOBAL_CONTEXT.set_active_platform("facebook")
            self.assertEqual(self.engine.classify("Create post").get("module"), "social")
            ok_cp, msg_cp = sm.handle_social_media_command("Create post", current_site="facebook")
            self.assertTrue(ok_cp)
            self.assertIn("Your Facebook post composer is open. What would you like to post?", msg_cp)
            self.assertTrue(any(a == "open_composer" for _, a, _ in calls))
            sm._post_draft_state = "idle"
            sm._post_draft_data = {"platform": "", "content": ""}

            # 5, 6, 8, 9, 10, 13. Comment workflow + COMMENT_REVIEW immutability
            sm._set_comment_state("idle", "IDLE")
            sm._comment_draft = ""
            sm.handle_social_media_command("Open comment box", current_site="facebook")
            sm.handle_social_media_command("Write a comment hello", current_site="facebook")
            self.assertEqual(sm._comment_draft, "hello")
            self.assertEqual(sm._comment_state, "draft_ready")

            # Like, pause/play, sound on/off never become comment text
            for vcmd in ("Like the video", "Pause the video", "Sound off", "Sound on"):
                sm.handle_social_media_command(vcmd, current_site="facebook")
                self.assertEqual(sm._comment_draft, "hello", f"Draft mutated on {vcmd}")

            # Ordinary text in COMMENT_REVIEW must NOT mutate the approved draft
            ok_ord, msg_ord = sm.handle_social_media_command("random extra words", current_site="facebook")
            self.assertTrue(ok_ord)
            self.assertEqual(sm._comment_draft, "hello")
            self.assertIn("Your comment is still: hello", msg_ord)

            # Stuttered submission command "send send comment" submits exact "hello"
            ok_sub, msg_sub = sm.handle_social_media_command("send send comment", current_site="facebook")
            self.assertTrue(ok_sub)
            submitted = [p.get("text") for _, a, p in calls if a == "submit_comment"]
            self.assertEqual(submitted[-1], "hello")
            self.assertEqual(sm._comment_state, "idle")

            # 6. "Yes" submits existing draft
            sm.handle_social_media_command("Open comment box", current_site="facebook")
            sm.handle_social_media_command("Write a comment great video", current_site="facebook")
            ok_yes, _ = sm.handle_social_media_command("Yes", current_site="facebook")
            self.assertTrue(ok_yes)
            submitted = [p.get("text") for _, a, p in calls if a == "submit_comment"]
            self.assertEqual(submitted[-1], "great video")

            # 12. Failed submission does not falsely report success and preserves draft
            submit_should_fail["flag"] = True
            sm.handle_social_media_command("Open comment box", current_site="facebook")
            sm.handle_social_media_command("Write a comment retry test", current_site="facebook")
            ok_fail, msg_fail = sm.handle_social_media_command("Send comment", current_site="facebook")
            self.assertFalse(ok_fail)
            self.assertIn("draft is preserved", msg_fail.lower())
            self.assertEqual(sm._comment_draft, "retry test")
            submit_should_fail["flag"] = False

            # 7. Cancel comment discards draft
            ok_can, _ = sm.handle_social_media_command("Cancel comment", current_site="facebook")
            self.assertTrue(ok_can)
            self.assertEqual(sm._comment_state, "idle")
            self.assertEqual(sm._comment_draft, "")

            # 11. Platform switching clears pending comment state
            sm.handle_social_media_command("Open comment box", current_site="facebook")
            sm.handle_social_media_command("Write a comment switch test", current_site="facebook")
            sm.handle_social_media_command("Open Instagram", current_site="facebook")
            self.assertEqual(sm._comment_state, "idle")
            self.assertEqual(sm._comment_draft, "")
        finally:
            extension_bridge.BRIDGE.is_connected = orig_connected
            extension_bridge.BRIDGE.social_action = orig_social_action
            extension_bridge.BRIDGE.video_action = orig_video_action
            sm._set_comment_state("idle", "IDLE")
            sm._comment_draft = ""
            sm._post_draft_state = "idle"
            sm._post_draft_data = {"platform": "", "content": ""}

    def test_facebook_backend_to_extension_action_contract(self):
        from pathlib import Path
        from backend import extension_bridge

        content_js = Path("frontend/chrome-extension/content.js").read_text(encoding="utf-8")
        background_js = Path("frontend/chrome-extension/background.js").read_text(encoding="utf-8")

        # 1. Every backend social_action for Facebook maps to a real content.js handler
        required_actions = [
            "open_composer", "compose_post", "close_composer",
            "open_comments", "close_comments", "write_comment", "submit_comment",
            "like", "unlike", "like_status",
            "share_open_and_list_recipients", "share_select_and_send",
            "inbox_verify_open", "inbox_list_chats", "inbox_open_chat", "inbox_send_message",
        ]
        for act in required_actions:
            self.assertIn(f'"{act}"', content_js, f"Missing action {act} in content.js")

        # 2. Stale content script auto-re-injection in background.js
        self.assertIn("Unsupported social action:", background_js)
        self.assertIn("chrome.scripting.executeScript", background_js)

        # 3. Share Dialog excludes Facebook nav/menu/typeahead items
        self.assertIn("back to previous page", content_js)
        self.assertIn("exit typeahead", content_js)
        self.assertIn("facebook menu", content_js)

        # 4. Intent & social_media routing for "Share this reels" and "Share this video in message box"
        GLOBAL_CONTEXT.set_active_platform("facebook")
        for cmd in ("Share this reels", "Share this video in message box"):
            classified = self.engine.classify(cmd)
            self.assertEqual(classified.get("module"), "social", f"{cmd} -> {classified}")

        orig_connected = extension_bridge.BRIDGE.is_connected
        orig_sa = extension_bridge.BRIDGE.social_action
        seen_actions = []
        try:
            extension_bridge.BRIDGE.is_connected = lambda: True
            extension_bridge.BRIDGE.social_action = lambda plat, act, payload=None: (
                seen_actions.append((plat, act)) or {
                    "success": True, "state_verified": True,
                    "reel_id": "fb_reel_1", "reel_url": "https://www.facebook.com/reel/1",
                    "recipients": [{"index": 1, "name": "Anil Sharma"}],
                }
            )
            sm._reel_share_state = "idle"
            ok_r1, _ = sm.handle_social_media_command("Share this reels", current_site="facebook")
            self.assertTrue(ok_r1)
            sm._reel_share_state = "idle"
            ok_r2, _ = sm.handle_social_media_command("Share this video in message box", current_site="facebook")
            self.assertTrue(ok_r2)
            self.assertEqual(seen_actions, [("facebook", "share_open_and_list_recipients"), ("facebook", "share_open_and_list_recipients")])
        finally:
            extension_bridge.BRIDGE.is_connected = orig_connected
            extension_bridge.BRIDGE.social_action = orig_sa
            sm._reel_share_state = "idle"

    def test_chrome_bridge_reinjection_ws_reconnect_and_no_duplicate_listeners(self):
        from pathlib import Path
        from fastapi.testclient import TestClient
        from backend import main as backend_main

        content_js = Path("frontend/chrome-extension/content.js").read_text(encoding="utf-8")
        background_js = Path("frontend/chrome-extension/background.js").read_text(encoding="utf-8")
        main_py = Path("backend/main.py").read_text(encoding="utf-8")

        # 1. content.js IIFE & single-listener guard (prevents SyntaxError & duplicate listeners on reinjection)
        self.assertIn("(() => {", content_js)
        self.assertIn("__vaAssistMessageListenerRegistered", content_js)
        self.assertIn("__vaAssistHandleContentCommand", content_js)

        # 2. background.js structured [FACEBOOK][COMPOSER] logs & reinjection failure handling
        for label in (
            "[FACEBOOK][COMPOSER] Request received",
            "[FACEBOOK][COMPOSER] Content script response",
            "[FACEBOOK][COMPOSER] Unsupported action detected",
            "[FACEBOOK][COMPOSER] Reinjection started",
            "[FACEBOOK][COMPOSER] Reinjection completed",
            "[FACEBOOK][COMPOSER] Reinjection failed",
            "[FACEBOOK][COMPOSER] Retry started",
            "[FACEBOOK][COMPOSER] Retry response",
            "[FACEBOOK][COMPOSER] Final verification",
        ):
            self.assertIn(label, background_js, f"Missing log {label}")

        # 3. main.py parent-PID reloader fix & default no-reload
        self.assertIn("parent_pid = psutil.Process(my_pid).ppid()", main_py)
        self.assertIn("use_reload = bool(args.reload and not args.no_reload)", main_py)

        # 4. WebSocket handshake, session registration, disconnect, and reconnection via TestClient
        client = TestClient(backend_main.app)
        with client.websocket_connect("/api/extension/ws") as ws1:
            ws1.send_json({"type": "handshake", "sessionId": "va-test-sess-1", "info": {"extensionVersion": "1.0.0"}})
            ack1 = ws1.receive_json()
            self.assertEqual(ack1.get("type"), "handshake_ack")
            self.assertEqual(ack1.get("sessionId"), "va-test-sess-1")
            ws1.send_json({"type": "ping", "sessionId": "va-test-sess-1"})
            pong1 = ws1.receive_json()
            self.assertEqual(pong1.get("type"), "pong")

        # Reconnect after disconnect
        with client.websocket_connect("/api/extension/ws") as ws2:
            ws2.send_json({"type": "handshake", "sessionId": "va-test-sess-1", "info": {"extensionVersion": "1.0.0"}})
            ack2 = ws2.receive_json()
            self.assertEqual(ack2.get("type"), "handshake_ack")
            self.assertEqual(ack2.get("status"), "ready")

    def test_speech_transcription_and_post_confirmation_lifecycle(self):
        from backend.voice_service import SpeechTranscriptionCoordinator
        from backend import extension_bridge

        # 1-7. SpeechTranscriptionCoordinator lifecycle & deduplication
        coord = SpeechTranscriptionCoordinator()
        sid = coord.start_session("facebook_post")

        # Interim result is preview-only and never committed
        ok_int, _ = coord.handle_transcript_event("This is", is_final=False, session_id=sid, result_index=0)
        self.assertFalse(ok_int)
        self.assertEqual(coord.committed_segments, [])

        # Final result for index 0 is accepted once
        ok_f0, seg0 = coord.handle_transcript_event("This is my test comment.", is_final=True, session_id=sid, result_index=0)
        self.assertTrue(ok_f0)
        self.assertEqual(seg0, "This is my test comment.")

        # Duplicate event with same (session_id, result_index) is ignored
        ok_dup, _ = coord.handle_transcript_event("This is my test comment.", is_final=True, session_id=sid, result_index=0)
        self.assertFalse(ok_dup)
        self.assertEqual(coord.committed_segments, ["This is my test comment."])

        # Intentional repeated words in a new result_index are preserved
        ok_f1, _ = coord.handle_transcript_event("This is my test comment.", is_final=True, session_id=sid, result_index=1)
        self.assertTrue(ok_f1)
        self.assertEqual(len(coord.committed_segments), 2)

        # Finalize session does not re-append
        finalized = coord.finalize_session(sid)
        self.assertEqual(finalized, "This is my test comment. This is my test comment.")

        # 8-12. Facebook post state machine: posted / post the creating post never appended; Stop -> REVIEW_PENDING -> Publish
        orig_conn = extension_bridge.BRIDGE.is_connected
        orig_sa = extension_bridge.BRIDGE.social_action
        pub_fail = {"flag": False}
        try:
            extension_bridge.BRIDGE.is_connected = lambda: True

            def fake_sa(plat, act, payload=None):
                if act == "open_composer":
                    return {"success": True, "state_verified": True, "composer_open": True}
                if act == "compose_post":
                    if (payload or {}).get("publish") and pub_fail["flag"]:
                        return {"success": False, "state_verified": False, "message": "I could not verify that your Facebook post was published. Your draft has been preserved."}
                    return {"success": True, "state_verified": True}
                return {"success": True, "state_verified": True}

            extension_bridge.BRIDGE.social_action = fake_sa
            GLOBAL_CONTEXT.set_active_platform("facebook")
            sm._set_post_state("idle", "IDLE")
            sm._post_draft_data = {"platform": "", "content": ""}

            ok_c, msg_c = sm.handle_social_media_command("Create a post", current_site="facebook")
            self.assertTrue(ok_c)
            self.assertEqual(sm._post_lifecycle_state, "COLLECTING_CONTENT")

            sm.handle_social_media_command("This is my test post using VA Assist.", current_site="facebook")
            self.assertEqual(sm._post_draft_data["content"], "This is my test post using VA Assist.")

            # "no" and "post the creating post" enter AWAITING_PUBLISH_CONFIRMATION & ask confirmation without appending
            ok_p1, msg_p1 = sm.handle_social_media_command("no", current_site="facebook")
            self.assertTrue(ok_p1)
            self.assertIn("publish it, edit it, or cancel it?", msg_p1.lower())
            self.assertEqual(sm._post_draft_data["content"], "This is my test post using VA Assist.")
            self.assertEqual(sm._post_lifecycle_state, "AWAITING_PUBLISH_CONFIRMATION")

            # Return to editing & test "post the creating post"
            sm.handle_social_media_command("edit the post", current_site="facebook")
            ok_p2, msg_p2 = sm.handle_social_media_command("post the creating post", current_site="facebook")
            self.assertTrue(ok_p2)
            self.assertIn("would you like me to publish it?", msg_p2.lower())
            self.assertEqual(sm._post_draft_data["content"], "This is my test post using VA Assist.")
            self.assertEqual(sm._post_lifecycle_state, "AWAITING_PUBLISH_CONFIRMATION")

            # Failed publish preserves draft in PUBLISH_FAILED (review)
            pub_fail["flag"] = True
            ok_pf, _ = sm.handle_social_media_command("Publish", current_site="facebook")
            self.assertFalse(ok_pf)
            self.assertEqual(sm._post_lifecycle_state, "PUBLISH_FAILED")
            self.assertEqual(sm._post_draft_data["content"], "This is my test post using VA Assist.")

            # Confirmed publish succeeds & clears draft
            pub_fail["flag"] = False
            ok_ps, msg_ps = sm.handle_social_media_command("Publish", current_site="facebook")
            self.assertTrue(ok_ps)
            self.assertEqual(sm._post_lifecycle_state, "POST_PUBLISHED")
            self.assertEqual(sm._post_draft_state, "idle")
            self.assertIn("published", msg_ps.lower())
        finally:
            extension_bridge.BRIDGE.is_connected = orig_conn
            extension_bridge.BRIDGE.social_action = orig_sa
            sm._set_post_state("idle", "IDLE")
            sm._post_draft_data = {"platform": "", "content": ""}

    def test_auto_review_on_speech_completion_and_stop_speech_guard(self):
        from backend import dispatcher, extension_bridge

        orig_conn = extension_bridge.BRIDGE.is_connected
        orig_sa = extension_bridge.BRIDGE.social_action
        orig_tts = dispatcher._tts_speaker
        try:
            extension_bridge.BRIDGE.is_connected = lambda: True
            extension_bridge.BRIDGE.social_action = lambda p, a, payload=None: {"success": True, "state_verified": True, "composer_open": True}
            dispatcher.set_tts_speaker(None)

            # 1-3, 6. Automatic transition to REVIEW_PENDING on speech-end; second end event is idempotent (no duplicate prompt)
            GLOBAL_CONTEXT.set_active_platform("facebook")
            sm._set_post_state("idle", "IDLE")
            sm._post_draft_data = {"platform": "", "content": ""}
            sm.handle_social_media_command("Create a post", current_site="facebook")
            sm.handle_social_media_command("This is a testing post from BS6.", current_site="facebook")
            sm.handle_social_media_command("Second sentence here.", current_site="facebook")

            ok1, msg1 = sm.finalize_post_dictation_on_speech_end()
            self.assertTrue(ok1)
            self.assertEqual(sm._post_lifecycle_state, "AWAITING_PUBLISH_CONFIRMATION")
            self.assertIn("This is a testing post from BS6. Second sentence here.", msg1)
            self.assertIn("Would you like me to post this or cancel it?", msg1)

            # Second end event must NOT fire again
            ok2, msg2 = sm.finalize_post_dictation_on_speech_end()
            self.assertFalse(ok2)
            self.assertEqual(msg2, "")

            # 9. Unclear command in REVIEW_PENDING asks for publish or cancel
            ok_unc, msg_unc = sm.handle_social_media_command("maybe later", current_site="facebook")
            self.assertTrue(ok_unc)
            self.assertIn("publish", msg_unc.lower())
            self.assertIn("cancel", msg_unc.lower())

            # 8. Cancel discards draft
            ok_can, _ = sm.handle_social_media_command("cancel", current_site="facebook")
            self.assertTrue(ok_can)
            self.assertEqual(sm._post_draft_state, "idle")

            # 5. Dispatcher "stop speaking" during active post dictation enters REVIEW_PENDING instead of "Stopping speech."
            sm.handle_social_media_command("Create a post", current_site="facebook")
            sm.handle_social_media_command("Dispatcher stop test", current_site="facebook")
            ok_disp, msg_disp = dispatcher.execute_command("stop speaking")
            self.assertTrue(ok_disp)
            self.assertNotEqual(msg_disp, "Stopping speech.")
            self.assertIn("Would you like me to post this or cancel it?", msg_disp)
            self.assertEqual(sm._post_lifecycle_state, "AWAITING_PUBLISH_CONFIRMATION")

            # Verify "post it" works immediately after automatic review
            ok_pi, _ = sm.handle_social_media_command("post it", current_site="facebook")
            self.assertTrue(ok_pi)
            self.assertEqual(sm._post_lifecycle_state, "POST_PUBLISHED")

            # 11. Empty draft must NOT ask to publish
            sm._set_post_state("awaiting_content", "COLLECTING_CONTENT")
            sm._post_draft_data = {"platform": "facebook", "content": "", "composer_open": True, "dictating": True}
            ok_emp, _ = sm.finalize_post_dictation_on_speech_end()
            self.assertFalse(ok_emp)
        finally:
            extension_bridge.BRIDGE.is_connected = orig_conn
            extension_bridge.BRIDGE.social_action = orig_sa
            dispatcher.set_tts_speaker(orig_tts)
            sm._set_post_state("idle", "IDLE")
            sm._post_draft_data = {"platform": "", "content": ""}

    def test_facebook_post_end_to_end_and_resume_facebook_mode(self):
        from backend import extension_bridge

        orig_conn = extension_bridge.BRIDGE.is_connected
        orig_sa = extension_bridge.BRIDGE.social_action
        orig_va = extension_bridge.BRIDGE.video_action
        pub_clicks = {"count": 0}
        fb_actions = []

        def fake_sa(plat, act, payload=None):
            payload = payload or {}
            fb_actions.append((plat, act, payload))
            if act == "open_composer":
                return {"success": True, "state_verified": True, "composer_open": True}
            if act == "get_composer_text":
                return {"success": True, "state_verified": True, "content": sm._post_draft_data.get("content", "")}
            if act == "compose_post":
                if payload.get("publish"):
                    pub_clicks["count"] += 1
                    return {"success": True, "state_verified": True}
                return {"success": True, "state_verified": True}
            return {"success": True, "state_verified": True}

        try:
            extension_bridge.BRIDGE.is_connected = lambda: True
            extension_bridge.BRIDGE.social_action = fake_sa
            extension_bridge.BRIDGE.video_action = lambda p, c: (fb_actions.append((p, c, {})) or True, f"Executed {c} on {p}")

            GLOBAL_CONTEXT.set_active_platform("facebook")
            sm._set_post_state("idle", "IDLE")
            sm._post_draft_data = {"platform": "", "content": ""}

            # State 1: Open composer
            ok1, m1 = sm.handle_social_media_command("Create a post", current_site="facebook")
            self.assertTrue(ok1)
            self.assertEqual(m1, "Your Facebook post composer is open. What would you like to post?")

            # State 2 & 3: Add content + additional content
            ok2, m2 = sm.handle_social_media_command("Hi, this is a testing post from VA Assist.", current_site="facebook")
            self.assertTrue(ok2)
            self.assertEqual(m2, "Your post content has been added. Would you like to add anything else?")
            ok3, _ = sm.handle_social_media_command("Also add, thank you for using VA Assist.", current_site="facebook")
            self.assertTrue(ok3)
            self.assertEqual(
                sm._post_draft_data["content"],
                "Hi, this is a testing post from VA Assist. Also add, thank you for using VA Assist.",
            )

            # Control command "Post this." is NOT appended as content; asks explicit confirmation
            ok4, m4 = sm.handle_social_media_command("Post this.", current_site="facebook")
            self.assertTrue(ok4)
            self.assertEqual(sm._post_lifecycle_state, "AWAITING_PUBLISH_CONFIRMATION")
            self.assertIn("Would you like me to publish it?", m4)
            self.assertEqual(pub_clicks["count"], 0)

            # Option C: Continue editing returns to COLLECTING_CONTENT
            ok_ed, _ = sm.handle_social_media_command("Add another sentence.", current_site="facebook")
            self.assertTrue(ok_ed)
            self.assertEqual(sm._post_lifecycle_state, "EDITING_POST")

            # Finish & Publish with explicit confirmation
            sm.handle_social_media_command("Post this.", current_site="facebook")
            ok_pub, m_pub = sm.handle_social_media_command("Yes, publish it", current_site="facebook")
            self.assertTrue(ok_pub)
            self.assertEqual(pub_clicks["count"], 1)
            self.assertEqual(
                m_pub,
                "Your Facebook post has been published successfully. What else would you like me to do on Facebook?",
            )
            self.assertEqual(sm._post_draft_state, "idle")
            self.assertEqual(GLOBAL_CONTEXT.active_platform, "facebook")

            # Subsequent Facebook commands work normally in Facebook mode
            ok_like, _ = sm.handle_social_media_command("Like this post.", current_site="facebook")
            ok_scroll, _ = sm.handle_social_media_command("Scroll down.", current_site="facebook")
            self.assertTrue(ok_like)
            self.assertTrue(ok_scroll)
            self.assertTrue(any(a == "like" for _, a, _ in fb_actions))
            self.assertTrue(any(a == "scroll_down" for _, a, _ in fb_actions))
        finally:
            extension_bridge.BRIDGE.is_connected = orig_conn
            extension_bridge.BRIDGE.social_action = orig_sa
            extension_bridge.BRIDGE.video_action = orig_va
            sm._set_post_state("idle", "IDLE")
            sm._post_draft_data = {"platform": "", "content": ""}

    def test_facebook_round3_finish_nav_and_read_posts(self):
        from backend.browser_modules.social_media import social_media as sm
        from backend import extension_bridge
        from backend.intent_engine import IntentEngine

        orig_conn = extension_bridge.BRIDGE.is_connected
        orig_sa = extension_bridge.BRIDGE.social_action
        orig_url = extension_bridge.BRIDGE.get_current_url
        orig_open = sm._open

        opened_urls = []
        mock_posts = [
            {"index": 0, "author": "Vivek", "text": "Second regression test post from VA Assist", "timestamp": "2m", "url": "https://www.facebook.com/posts/2"},
            {"index": 1, "author": "Vivek", "text": "First testing post from VA Assist", "timestamp": "10m", "url": "https://www.facebook.com/posts/1"},
        ]

        def fake_sa(plat, action, payload=None, timeout=15.0):
            payload = payload or {}
            if action == "compose_post" and payload.get("sub_action") == "get_composer_text":
                return {"success": True, "state_verified": True, "content": sm._post_draft_data.get("content", "")}
            if action in {"compose_post", "open_composer"}:
                return {"success": True, "state_verified": True, "composer_open": True}
            if action == "find_posts":
                return {"success": True, "state_verified": True, "url": "https://www.facebook.com/vivekji65/", "posts": mock_posts}
            return {"success": True, "state_verified": True}

        def fake_open(plat, url, query=None):
            opened_urls.append((plat, url))
            return True, ""

        extension_bridge.BRIDGE.is_connected = lambda: True
        extension_bridge.BRIDGE.social_action = fake_sa
        extension_bridge.BRIDGE.get_current_url = lambda: "https://www.facebook.com/vivekji65/"
        sm._open = fake_open

        try:
            sm._set_post_state("idle", "IDLE")
            sm._post_draft_data = {"platform": "", "content": ""}

            # 1. Finish phrases ("I'm finished", "I'm done", "That's all") transition to review without appending
            for phrase in ("I'm finished.", "I'm done.", "That's all."):
                ok_c, msg_c = sm.handle_social_media_command("Create a post", current_site="facebook")
                self.assertTrue(ok_c, f"Create failed: {msg_c!r}")
                ok_d, msg_d = sm.handle_social_media_command("Draft content", current_site="facebook")
                self.assertTrue(ok_d, f"Draft failed: {msg_d!r}")
                ok_fin, msg_fin = sm.handle_social_media_command(phrase, current_site="facebook")
                self.assertTrue(ok_fin, f"phrase={phrase!r} state={sm._post_draft_state!r} msg={msg_fin!r}")
                self.assertEqual(sm._post_draft_state, "review")
                self.assertEqual(sm._post_draft_data["content"], "Draft content")
                self.assertIn("Would you like me to publish it, edit it, or cancel it?", msg_fin)
                sm.handle_social_media_command("Cancel", current_site="facebook")

            # 2. Intent routing for notifications, profile, and post discovery
            ie = IntentEngine()
            for cmd in (
                "Open notifications.",
                "Open the profile.",
                "Read a visible post.",
                "Read the next post.",
                "Read the previous post.",
                "Find my latest VAssist test post.",
                "Find my second regression test post.",
            ):
                res = ie.classify(cmd)
                self.assertEqual(res.get("module"), "social", f"Expected social for {cmd!r}, got {res}")

            # 3. Notifications & profile open Facebook URLs
            ok_n, msg_n = sm.handle_social_media_command("Open notifications.", current_site="facebook")
            self.assertTrue(ok_n)
            self.assertIn("notifications", msg_n.lower())
            self.assertIn(("facebook", "https://www.facebook.com/notifications"), opened_urls)

            ok_p, msg_p = sm.handle_social_media_command("Open the profile.", current_site="facebook")
            self.assertTrue(ok_p)
            self.assertIn("profile", msg_p.lower())
            self.assertIn(("facebook", "https://www.facebook.com/me"), opened_urls)

            # 4. Read visible/next/previous posts & find latest/second VAssist test post
            ok_r1, msg_r1 = sm.handle_social_media_command("Read a visible post.", current_site="facebook")
            self.assertTrue(ok_r1)
            self.assertIn("Vivek", msg_r1)
            self.assertIn("Second regression test post", msg_r1)

            ok_r2, msg_r2 = sm.handle_social_media_command("Read the next post.", current_site="facebook")
            self.assertTrue(ok_r2)
            self.assertIn("First testing post", msg_r2)

            ok_r3, msg_r3 = sm.handle_social_media_command("Read the previous post.", current_site="facebook")
            self.assertTrue(ok_r3)
            self.assertIn("Second regression test post", msg_r3)

            ok_latest, msg_latest = sm.handle_social_media_command("Find my latest VAssist test post.", current_site="facebook")
            self.assertTrue(ok_latest)
            self.assertIn("Second regression test post", msg_latest)
        finally:
            extension_bridge.BRIDGE.is_connected = orig_conn
            extension_bridge.BRIDGE.social_action = orig_sa
            extension_bridge.BRIDGE.get_current_url = orig_url
            sm._open = orig_open
            sm._set_post_state("idle", "IDLE")
            sm._post_draft_data = {"platform": "", "content": ""}

    def test_facebook_round4_no_duplicate_feed_retry_and_test_action(self):
        from backend.browser_modules.social_media import social_media as sm
        from backend import extension_bridge, main as backend_main

        orig_conn = extension_bridge.BRIDGE.is_connected
        orig_sa = extension_bridge.BRIDGE.social_action
        orig_sync = extension_bridge.BRIDGE.send_command_sync
        orig_url = extension_bridge.BRIDGE.get_current_url
        orig_open = sm._open

        compose_writes = []
        find_calls = {"count": 0}
        sent_sync_calls = []

        def fake_sa(plat, action, payload=None, timeout=15.0):
            payload = payload or {}
            if action == "get_composer_text" or (action == "compose_post" and payload.get("sub_action") == "get_composer_text"):
                cur = compose_writes[-1] if compose_writes else sm._post_draft_data.get("content", "")
                return {"success": True, "state_verified": True, "content": cur}
            if action in {"compose_post", "open_composer"}:
                if payload.get("content"):
                    compose_writes.append(payload["content"])
                return {"success": True, "state_verified": True, "composer_open": True}
            if action == "find_posts":
                find_calls["count"] += 1
                if find_calls["count"] == 1:
                    return {"success": False, "state_verified": False, "url": "https://www.facebook.com/vivekji65/", "posts": []}
                return {
                    "success": True,
                    "state_verified": True,
                    "url": "https://www.facebook.com/vivekji65/",
                    "posts": [
                        {"index": 0, "author": "Vivek", "text": "Visible post one", "timestamp": "1m", "url": "https://www.facebook.com/posts/10"},
                        {"index": 1, "author": "Vivek", "text": "Visible post two", "timestamp": "5m", "url": "https://www.facebook.com/posts/11"},
                    ],
                }
            return {"success": True, "state_verified": True}

        extension_bridge.BRIDGE.is_connected = lambda: True
        extension_bridge.BRIDGE.social_action = fake_sa
        extension_bridge.BRIDGE.get_current_url = lambda: "https://www.facebook.com/vivekji65/"
        sm._open = lambda p, u, query=None: (True, "")

        try:
            sm._set_post_state("idle", "IDLE")
            sm._post_draft_data = {"platform": "", "content": ""}

            # 1. Single transcript inserted once; finalize does not re-insert when composer already matches
            sm.handle_social_media_command("Create a post", current_site="facebook")
            sm.handle_social_media_command("Round 4 duplicate prevention test.", current_site="facebook")
            self.assertEqual(compose_writes, ["Round 4 duplicate prevention test."])
            ok_fin, msg_fin = sm.handle_social_media_command("I'm finished.", current_site="facebook")
            self.assertTrue(ok_fin)
            self.assertEqual(compose_writes, ["Round 4 duplicate prevention test."])
            self.assertIn("Round 4 duplicate prevention test.", msg_fin)
            self.assertEqual(msg_fin.count("Round 4 duplicate prevention test."), 1)
            sm.handle_social_media_command("Cancel", current_site="facebook")

            # 2. Legitimate repeated words preserved intact
            compose_writes.clear()
            sm.handle_social_media_command("Create a post", current_site="facebook")
            sm.handle_social_media_command("Very very good test today today.", current_site="facebook")
            ok_rep, msg_rep = sm.handle_social_media_command("I'm finished.", current_site="facebook")
            self.assertTrue(ok_rep)
            self.assertIn("Very very good test today today.", msg_rep)
            sm.handle_social_media_command("Cancel", current_site="facebook")

            # 3. Feed empty -> honest failure; retry when feed renders -> next/previous post reading
            ok_empty, msg_empty = sm.handle_social_media_command("Read a visible post.", current_site="facebook")
            self.assertFalse(ok_empty)
            self.assertIn("no visible posts", msg_empty.lower())
            ok_vis, msg_vis = sm.handle_social_media_command("Read a visible post.", current_site="facebook")
            self.assertTrue(ok_vis)
            self.assertIn("Visible post one", msg_vis)
            ok_next, msg_next = sm.handle_social_media_command("Read the next post.", current_site="facebook")
            self.assertTrue(ok_next)
            self.assertIn("Visible post two", msg_next)
            ok_prev, msg_prev = sm.handle_social_media_command("Read the previous post.", current_site="facebook")
            self.assertTrue(ok_prev)
            self.assertIn("Visible post one", msg_prev)

            # 4. test_action normalizes top-level sub_action into params["payload"]
            extension_bridge.BRIDGE.send_command_sync = lambda act, prm=None: (sent_sync_calls.append((act, prm)) or {"success": True})
            backend_main.test_extension_action({
                "action": "social_action",
                "params": {"platform": "facebook", "action": "compose_post", "sub_action": "get_composer_text"},
            })
            self.assertEqual(
                sent_sync_calls[-1],
                ("social_action", {"platform": "facebook", "action": "compose_post", "payload": {"sub_action": "get_composer_text"}}),
            )
        finally:
            extension_bridge.BRIDGE.is_connected = orig_conn
            extension_bridge.BRIDGE.social_action = orig_sa
            extension_bridge.BRIDGE.send_command_sync = orig_sync
            extension_bridge.BRIDGE.get_current_url = orig_url
            sm._open = orig_open
            sm._set_post_state("idle", "IDLE")
            sm._post_draft_data = {"platform": "", "content": ""}

    def test_facebook_urgent_workflow_25_publish_phrases_and_state_isolation(self):
        from backend.browser_modules.social_media import social_media as sm
        from backend import dispatcher, extension_bridge

        orig_conn = extension_bridge.BRIDGE.is_connected
        orig_sa = extension_bridge.BRIDGE.social_action
        orig_speak = dispatcher.speak_and_record

        publish_calls = {"count": 0}
        composer_writes = []

        def fake_sa(plat, action, payload=None, timeout=15.0):
            payload = payload or {}
            if action == "get_composer_text":
                cur = composer_writes[-1] if composer_writes else sm._post_draft_data.get("content", "")
                return {"success": True, "state_verified": True, "content": cur}
            if action in {"compose_post", "open_composer"}:
                if payload.get("publish") is True:
                    publish_calls["count"] += 1
                    return {"success": True, "state_verified": True, "message": "Published."}
                if payload.get("content"):
                    composer_writes.append(payload["content"])
                return {"success": True, "state_verified": True, "composer_open": True}
            return {"success": True, "state_verified": True}

        extension_bridge.BRIDGE.is_connected = lambda: True
        extension_bridge.BRIDGE.social_action = fake_sa
        dispatcher.speak_and_record = lambda cmd, resp, **kwargs: None

        try:
            # A. Finish dictation phrases -> transition to review without entering composer
            finish_phrases = [
                "no", "no no", "no thanks", "no, that's all",
                "I don't want to add anything else", "I'm finished", "that's enough",
            ]
            for fp in finish_phrases:
                composer_writes.clear()
                sm._set_post_state("idle", "IDLE")
                sm._post_draft_data = {"platform": "", "content": ""}
                sm.handle_social_media_command("Create a post", current_site="facebook")
                sm.handle_social_media_command("hello this is a test post", current_site="facebook")
                ok_f, msg_f = dispatcher.execute_command(fp)
                self.assertTrue(ok_f, f"Failed for {fp!r}: {msg_f}")
                self.assertEqual(sm._post_draft_state, "review", f"Not in review for {fp!r}")
                self.assertEqual(sm._post_draft_data["content"], "hello this is a test post")
                self.assertEqual(composer_writes, ["hello this is a test post"])
                self.assertIn("Would you like me to publish it, edit it, or cancel it?", msg_f)
                self.assertEqual(publish_calls["count"], 0)
                sm.handle_social_media_command("Cancel", current_site="facebook")

            # B. All 25 publishing confirmation phrases in AWAITING_PUBLISH_CONFIRMATION
            publish_phrases = [
                "publish", "publish it", "publish now", "post", "post it",
                "post this", "post it now", "okay post it", "okay publish it",
                "yes publish", "yes post it", "go ahead and publish", "go ahead and post",
                "I'm ready to publish", "I'm ready, post it", "posted", "okay, posted it",
                "yeah, post it", "share it", "share it now", "put it up",
                "make it public", "send it live", "confirm post", "yes, do it",
            ]
            for pp in publish_phrases:
                publish_calls["count"] = 0
                composer_writes.clear()
                sm._set_post_state("idle", "IDLE")
                sm._post_draft_data = {"platform": "", "content": ""}
                sm.handle_social_media_command("Create a post", current_site="facebook")
                sm.handle_social_media_command("hello this is a test post", current_site="facebook")
                sm.handle_social_media_command("no", current_site="facebook")
                ok_p, msg_p = dispatcher.execute_command(pp)
                self.assertTrue(ok_p, f"Publish failed for {pp!r}: {msg_p}")
                self.assertEqual(publish_calls["count"], 1, f"Publish not triggered for {pp!r}")
                self.assertEqual(sm._post_draft_state, "idle")

            # C. Cancellation / keep draft in AWAITING_PUBLISH_CONFIRMATION -> zero publish clicks
            for cp in ("no", "cancel", "don't publish", "keep it as a draft"):
                publish_calls["count"] = 0
                sm._set_post_state("idle", "IDLE")
                sm._post_draft_data = {"platform": "", "content": ""}
                sm.handle_social_media_command("Create a post", current_site="facebook")
                sm.handle_social_media_command("hello this is a test post", current_site="facebook")
                sm.handle_social_media_command("no", current_site="facebook")
                ok_c, msg_c = dispatcher.execute_command(cp)
                self.assertTrue(ok_c, f"Cancel failed for {cp!r}: {msg_c}")
                self.assertEqual(publish_calls["count"], 0, f"Published unexpectedly for {cp!r}")
                self.assertEqual(sm._post_draft_state, "idle")

            # E. State isolation: "posted" while dictating does NOT publish
            publish_calls["count"] = 0
            composer_writes.clear()
            sm._set_post_state("idle", "IDLE")
            sm._post_draft_data = {"platform": "", "content": ""}
            sm.handle_social_media_command("Create a post", current_site="facebook")
            ok_d, _ = sm.handle_social_media_command("posted", current_site="facebook")
            self.assertTrue(ok_d)
            self.assertEqual(publish_calls["count"], 0)
            self.assertEqual(sm._post_draft_state, "awaiting_content")
            sm.handle_social_media_command("Cancel", current_site="facebook")
        finally:
            extension_bridge.BRIDGE.is_connected = orig_conn
            extension_bridge.BRIDGE.social_action = orig_sa
            dispatcher.speak_and_record = orig_speak
            sm._set_post_state("idle", "IDLE")
            sm._post_draft_data = {"platform": "", "content": ""}

    def test_facebook_comment_video_share_and_router_isolation(self):
        from backend.browser_modules.social_media import social_media as sm
        from backend import dispatcher, extension_bridge

        orig_conn = extension_bridge.BRIDGE.is_connected
        orig_sa = extension_bridge.BRIDGE.social_action
        orig_va = extension_bridge.BRIDGE.video_action
        orig_sync = extension_bridge.BRIDGE.send_command_sync
        orig_speak = dispatcher.speak_and_record

        state = {
            "comment_text": "",
            "submit_verified": True,
            "thread_has_comment": False,
            "submit_clicks": 0,
            "share_sends": 0,
            "share_verified": True,
        }

        def fake_sa(plat, action, payload=None, timeout=15.0):
            payload = payload or {}
            if action == "open_comments":
                return {"success": True, "state_verified": True, "message": "Comment box open."}
            if action == "write_comment":
                state["comment_text"] = payload.get("text", "")
                return {"success": True, "state_verified": True, "content": state["comment_text"]}
            if action == "get_comment_text":
                return {"success": True, "state_verified": True, "content": state["comment_text"]}
            if action == "submit_comment":
                state["submit_clicks"] += 1
                if state["submit_verified"]:
                    state["thread_has_comment"] = True
                    state["comment_text"] = ""
                    return {"success": True, "state_verified": True, "message": "Posted comment."}
                return {"success": False, "state_verified": False, "message": "Unverified."}
            if action == "verify_comment":
                found = state["thread_has_comment"]
                return {"success": found, "state_verified": found}
            if action == "share_open_and_list_recipients":
                return {
                    "success": True,
                    "state_verified": True,
                    "reel_id": "reel-123",
                    "reel_url": "https://www.facebook.com/reel/123",
                    "recipients": [
                        {"index": 1, "name": "Alice"},
                        {"index": 2, "name": "Bob"},
                        {"index": 3, "name": "Charlie"},
                    ],
                }
            if action == "share_select_and_send":
                if payload.get("check_only"):
                    return {"success": True, "state_verified": True, "recipient_selected": True, "send_disabled": False}
                state["share_sends"] += 1
                return {"success": True, "state_verified": True, "message": "Sent."}
            if action == "share_verify_in_conversation":
                return {"success": True, "state_verified": True, "thread_matched": True, "reel_verified": True}
            return {"success": True, "state_verified": True}

        extension_bridge.BRIDGE.is_connected = lambda: True
        extension_bridge.BRIDGE.social_action = fake_sa
        extension_bridge.BRIDGE.video_action = lambda p, c: (True, f"Moved to the {c} video.")
        extension_bridge.BRIDGE.send_command_sync = lambda act, prm=None, timeout=12.0: {"success": True, "state_verified": True, "message": "Moved to the next video."}
        dispatcher.speak_and_record = lambda cmd, resp, **kwargs: None

        try:
            sm._set_comment_state("idle", "IDLE")
            sm._comment_draft = ""
            sm._comment_platform = ""
            sm._reel_share_state = "idle"
            sm._reel_share_data = {"platform": "", "reel_id": "", "reel_url": "", "recipients": [], "selected_recipient": None, "started_at": 0.0, "last_send_key": ""}
            sm._set_post_state("idle", "IDLE")
            dispatcher.set_active_social_platform("facebook")

            # 1-5: Open comment box, add "good one", verify, confirm with "yes"
            ok_o, _ = dispatcher.execute_command("open comment box")
            self.assertTrue(ok_o)
            self.assertEqual(sm._comment_lifecycle_state, "WAITING_FOR_COMMENT")
            ok_t, msg_t = dispatcher.execute_command("good one")
            self.assertTrue(ok_t)
            self.assertIn("good one", msg_t)
            self.assertEqual(sm._comment_lifecycle_state, "AWAITING_COMMENT_CONFIRMATION")
            # "posted" in AWAITING_COMMENT_CONFIRMATION must NOT submit comment
            ok_np, _ = dispatcher.execute_command("posted")
            self.assertEqual(state["submit_clicks"], 0)
            ok_y, msg_y = dispatcher.execute_command("yes")
            self.assertTrue(ok_y)
            self.assertIn("Your comment has been sent successfully", msg_y)
            self.assertEqual(state["submit_clicks"], 1)
            self.assertEqual(sm._comment_state, "idle")

            # 6-7, 14: Reopen after submission, edit comment, confirm with "send comment", then cancel
            ok_o2, _ = dispatcher.execute_command("open comment box")
            self.assertTrue(ok_o2)
            dispatcher.execute_command("nice video")
            ok_ed, _ = dispatcher.execute_command("edit comment")
            self.assertTrue(ok_ed)
            self.assertEqual(sm._comment_lifecycle_state, "COMMENT_EDITING")
            ok_can, msg_can = dispatcher.execute_command("cancel comment")
            self.assertTrue(ok_can)
            self.assertIn("Your comment draft has been cancelled", msg_can)
            self.assertEqual(sm._comment_state, "idle")

            # 8-13: Unverified submission preserves draft; reopen checks thread; retry succeeds once
            state["submit_verified"] = False
            state["thread_has_comment"] = False
            dispatcher.execute_command("open comment box")
            dispatcher.execute_command("check me")
            ok_u, msg_u = dispatcher.execute_command("send comment")
            self.assertFalse(ok_u)
            self.assertIn("draft is preserved", msg_u.lower())
            self.assertEqual(sm._comment_lifecycle_state, "COMMENT_SUBMISSION_UNVERIFIED")
            # Reopen when still unverified asks before overwriting
            ok_re, msg_re = dispatcher.execute_command("open comment box")
            self.assertTrue(ok_re)
            self.assertIn("could not be confirmed yet", msg_re.lower())
            self.assertEqual(sm._comment_draft, "check me")
            # If thread now has comment, reopen detects it
            state["thread_has_comment"] = True
            ok_re2, msg_re2 = dispatcher.execute_command("open comment box")
            self.assertTrue(ok_re2)
            self.assertIn("was found in the thread", msg_re2.lower())
            self.assertEqual(sm._comment_draft, "")
            # Stale "yes" while awaiting_text must NOT enter draft
            ok_sy, _ = dispatcher.execute_command("yes")
            self.assertEqual(sm._comment_draft, "")
            dispatcher.execute_command("cancel comment")

            # 16-30: State isolation & video sharing ("open comment box" -> "next video" -> "share this video in message box")
            dispatcher.execute_command("open comment box")
            dispatcher.execute_command("keep this draft")
            ok_nv, msg_nv = dispatcher.execute_command("next video")
            self.assertTrue(ok_nv, msg_nv)
            self.assertIn("next", msg_nv.lower())
            ok_sh, msg_sh = dispatcher.execute_command("share this video in message box")
            self.assertTrue(ok_sh)
            self.assertIn("Alice", msg_sh)
            self.assertEqual(sm._reel_share_state, "awaiting_recipient")
            self.assertEqual(sm._comment_draft, "keep this draft")
            # Cancel sharing
            ok_cs, msg_cs = dispatcher.execute_command("cancel sharing")
            self.assertTrue(ok_cs)
            self.assertIn("cancelled sharing", msg_cs.lower())
            # Share again, select Alice, confirm send, and prevent duplicate send
            dispatcher.execute_command("share this video in message box")
            ok_sel, msg_sel = dispatcher.execute_command("Alice")
            self.assertTrue(ok_sel)
            self.assertIn("Would you like me to send this video to Alice?", msg_sel)
            ok_snd, _ = dispatcher.execute_command("send it")
            self.assertTrue(ok_snd)
            self.assertEqual(state["share_sends"], 1)
            # Clean up preserved comment draft
            dispatcher.execute_command("cancel comment")

            # Round 6: "test draft" and comment containing "draft" while awaiting_text
            dispatcher.execute_command("open comment box")
            ok_td, msg_td = dispatcher.execute_command("test draft")
            self.assertTrue(ok_td)
            self.assertIn("test draft", msg_td)
            self.assertEqual(sm._comment_draft, "test draft")
            dispatcher.execute_command("cancel comment")

            dispatcher.execute_command("open comment box")
            ok_dc, msg_dc = dispatcher.execute_command("nice draft video")
            self.assertTrue(ok_dc)
            self.assertIn("nice draft video", msg_dc)
            dispatcher.execute_command("cancel comment")

            # Round 7 Part A & B: Unicode comment "रु", disabled Send -> "send it" stays in sharing lifecycle
            state["submit_verified"] = True
            dispatcher.execute_command("open comment box")
            ok_uni, msg_uni = dispatcher.execute_command("रु")
            self.assertTrue(ok_uni)
            self.assertIn("रु", msg_uni)
            ok_k, msg_k = dispatcher.execute_command("keep it as a draft")
            self.assertTrue(ok_k)
            self.assertIn("unsent draft", msg_k.lower())
            dispatcher.execute_command("cancel comment")

            # Sharing: "number 2 Vivek Gupta" -> "Bibek Gupta", disabled Send -> "send it" routes to sharing & succeeds
            state["share_sends"] = 0
            send_disabled_flag = {"disabled": True}

            def fake_sa_r7(plat, action, payload=None, timeout=15.0):
                if action == "share_select_and_send":
                    if send_disabled_flag["disabled"]:
                        return {"success": False, "state_verified": False, "recipient_selected": True, "send_disabled": True, "message": "Selected 'Bob', but the Send button is not enabled."}
                    if (payload or {}).get("check_only"):
                        return {"success": True, "state_verified": True, "recipient_selected": True, "send_disabled": False}
                    state["share_sends"] += 1
                    return {"success": True, "state_verified": True, "message": "Sent to Bob."}
                return fake_sa(plat, action, payload, timeout)

            extension_bridge.BRIDGE.social_action = fake_sa_r7
            dispatcher.execute_command("share this video")
            ok_n2, msg_n2 = dispatcher.execute_command("number 2")
            self.assertTrue(ok_n2)
            self.assertIn("Bob", msg_n2)

            ok_dis, msg_dis = dispatcher.execute_command("yes")
            self.assertFalse(ok_dis)
            self.assertIn("not enabled", msg_dis.lower())
            self.assertEqual(sm._reel_share_state, "awaiting_send_confirmation")
            self.assertEqual(sm._reel_share_lifecycle_state, "RECIPIENT_SELECTED")
            self.assertEqual(state["share_sends"], 0)

            # Now Send becomes enabled; "send it" must route to active sharing (NOT generic AI!)
            send_disabled_flag["disabled"] = False
            ok_si, msg_si = dispatcher.execute_command("send it")
            self.assertTrue(ok_si, msg_si)
            self.assertIn("Bob", msg_si)
            self.assertEqual(state["share_sends"], 1)
            self.assertEqual(sm._reel_share_lifecycle_state, "SHARE_SENT")
        finally:
            extension_bridge.BRIDGE.is_connected = orig_conn
            extension_bridge.BRIDGE.social_action = orig_sa
            extension_bridge.BRIDGE.video_action = orig_va
            extension_bridge.BRIDGE.send_command_sync = orig_sync
            dispatcher.speak_and_record = orig_speak
            sm._set_comment_state("idle", "IDLE")
            sm._comment_draft = ""
            sm._comment_platform = ""
            sm._reel_share_state = "idle"
            sm._set_post_state("idle", "IDLE")

    def test_facebook_messenger_voice_workflow_and_isolation(self):
        from backend.browser_modules.social_media import social_media as sm
        from backend import dispatcher, extension_bridge

        orig_conn = extension_bridge.BRIDGE.is_connected
        orig_sa = extension_bridge.BRIDGE.social_action
        orig_url = extension_bridge.BRIDGE.get_current_url
        orig_open = sm._open
        orig_speak = dispatcher.speak_and_record

        m_state = {
            "chats": ["Bibek Gupta", "Meta Business Support", "Nirbikalpa Sapkota"],
            "header_ok": True,
            "send_ok": True,
            "delivery_status": "sent",
            "send_calls": 0,
        }

        def fake_sa(plat, action, payload=None, timeout=15.0):
            payload = payload or {}
            if action == "inbox_list_chats":
                return {"success": bool(m_state["chats"]), "state_verified": bool(m_state["chats"]), "chats": m_state["chats"]}
            if action == "inbox_open_chat":
                rec = payload.get("recipient", "")
                if not m_state["header_ok"]:
                    return {"success": False, "state_verified": False, "message": "Wrong conversation header."}
                return {"success": True, "state_verified": True, "recipient": rec}
            if action == "inbox_send_message":
                m_state["send_calls"] += 1
                if m_state["delivery_status"] == "uncertain":
                    return {"success": False, "state_verified": False, "delivery_status": "uncertain", "message": "Could not verify delivery."}
                return {"success": m_state["send_ok"], "state_verified": m_state["send_ok"], "delivery_status": "sent"}
            return {"success": True, "state_verified": True}

        extension_bridge.BRIDGE.is_connected = lambda: True
        extension_bridge.BRIDGE.social_action = fake_sa
        extension_bridge.BRIDGE.get_current_url = lambda: "https://www.facebook.com/messages/t/"
        sm._open = lambda p, u, query=None: (True, "")
        dispatcher.speak_and_record = lambda *a, **k: None

        try:
            sm._cancel_message_flow()
            sm._last_msg_send_key = ""
            dispatcher.set_active_social_platform("facebook")

            # 1. Open Messenger & list 3 conversations
            ok_o, msg_o = dispatcher.execute_command("open message box")
            self.assertTrue(ok_o)
            self.assertIn("Bibek Gupta", msg_o)
            self.assertIn("Meta Business Support", msg_o)
            self.assertIn("Nirbikalpa Sapkota", msg_o)
            self.assertEqual(sm._message_lifecycle_state, "AWAITING_RECIPIENT")

            # 2. Select "number 1 Bibek Gupta"
            ok_s, msg_s = dispatcher.execute_command("number 1 Bibek Gupta")
            self.assertTrue(ok_s)
            self.assertIn("Opening your conversation with Bibek Gupta", msg_s)
            self.assertEqual(sm._message_lifecycle_state, "WAITING_FOR_MESSAGE")

            # 3. Dictate message & review
            ok_d, msg_d = dispatcher.execute_command("Hello Bibek, how are you? I wanted to discuss the project with you.")
            self.assertTrue(ok_d)
            self.assertIn("Hello Bibek, how are you? I wanted to discuss the project with you.", msg_d)
            self.assertIn("Do you want me to send it?", msg_d)
            self.assertEqual(sm._message_lifecycle_state, "AWAITING_SEND_CONFIRMATION")

            # 4. Edit & speech-end finalization
            dispatcher.execute_command("edit message")
            sm._type_message_text("नमस्ते विवेक")
            sm._message_state = "awaiting_text"
            ok_fin, msg_fin = sm.finalize_message_dictation_on_speech_end()
            self.assertTrue(ok_fin)
            self.assertIn("नमस्ते विवेक", msg_fin)

            # 5. Confirm with "yes" -> verified delivery
            ok_y, msg_y = dispatcher.execute_command("yes")
            self.assertTrue(ok_y)
            self.assertEqual(msg_y, "Your message has been sent successfully to Bibek Gupta.")
            self.assertEqual(m_state["send_calls"], 1)
            self.assertEqual(sm._message_lifecycle_state, "MESSAGE_SENT")

            # 6. Unverified delivery preserves draft in MESSAGE_UNVERIFIED
            m_state["delivery_status"] = "uncertain"
            dispatcher.execute_command("open message box")
            dispatcher.execute_command("number 1 Bibek Gupta")
            dispatcher.execute_command("Check unverified")
            ok_u, msg_u = dispatcher.execute_command("send it")
            self.assertFalse(ok_u)
            self.assertEqual(sm._message_lifecycle_state, "MESSAGE_UNVERIFIED")
            self.assertEqual(sm._message_state, "draft_ready")
            dispatcher.execute_command("cancel message")
        finally:
            extension_bridge.BRIDGE.is_connected = orig_conn
            extension_bridge.BRIDGE.social_action = orig_sa
            extension_bridge.BRIDGE.get_current_url = orig_url
            sm._open = orig_open
            dispatcher.speak_and_record = orig_speak
            sm._cancel_message_flow()

    def test_final_45_commands_task_isolation_and_notifications(self):
        """Verify all 15 send, 15 cancel, 15 close-comment-box phrases, task switching, notifications, and previous posts."""
        from backend import dispatcher, extension_bridge
        from backend.browser_modules.social_media import social_media as sm
        from backend.intent_engine import GLOBAL_CONTEXT

        orig_conn = extension_bridge.BRIDGE.is_connected
        orig_sa = extension_bridge.BRIDGE.social_action
        orig_url = extension_bridge.BRIDGE.get_current_url
        orig_open = sm._open
        orig_speak = dispatcher.speak_and_record

        calls = {"comment_send": 0, "msg_send": 0, "share_send": 0, "post_pub": 0, "opened_urls": []}

        def _fake_sa(platform, action, payload=None, timeout=12):
            payload = payload or {}
            if action == "read_notifications":
                return {"success": True, "state_verified": True, "notifications": ["Bibek Gupta liked your post."]}
            if action == "find_posts":
                return {"success": True, "posts": [{"index": 0, "author": "Test User", "text": "My latest VAssist post", "timestamp": "1h"}]}
            if action == "close_comments":
                return {"success": True, "state_verified": True}
            if action == "open_comments":
                return {"success": True, "state_verified": True}
            if action in {"write_comment", "submit_comment"}:
                if action == "submit_comment":
                    calls["comment_send"] += 1
                return {"success": True, "state_verified": True, "content": payload.get("text", "")}
            if action == "inbox_verify_open":
                return {"success": True, "state_verified": True}
            if action == "inbox_list_chats":
                return {"success": True, "state_verified": True, "chats": [{"index": 1, "name": "Bibek Gupta"}, {"index": 2, "name": "Sita"}]}
            if action == "inbox_open_chat":
                return {"success": True, "state_verified": True, "recipient": "Bibek Gupta"}
            if action == "inbox_send_message":
                calls["msg_send"] += 1
                return {"success": True, "state_verified": True, "delivery_status": "sent"}
            if action == "share_open_and_list_recipients":
                return {"success": True, "state_verified": True, "reel_id": "r1", "reel_url": "https://www.facebook.com/reel/r1/", "recipients": [{"index": 1, "name": "Alice"}]}
            if action == "share_select_and_send":
                if not payload.get("check_only"):
                    calls["share_send"] += 1
                return {"success": True, "state_verified": True}
            if action == "share_verify_in_conversation":
                return {"success": True, "state_verified": True}
            if action == "compose_post":
                if payload.get("publish"):
                    calls["post_pub"] += 1
                return {"success": True, "state_verified": True, "content": payload.get("content", "")}
            return {"success": True, "state_verified": True}

        try:
            extension_bridge.BRIDGE.is_connected = lambda: True
            extension_bridge.BRIDGE.social_action = _fake_sa
            extension_bridge.BRIDGE.get_current_url = lambda: "https://www.facebook.com/reel/r1/"
            sm._open = lambda plat, url: (calls["opened_urls"].append(url) or True, "")
            dispatcher.speak_and_record = lambda c, r, **kw: None
            GLOBAL_CONTEXT.set_active_platform("facebook")
            sm.SOCIAL_STATE_MANAGER.set_active_platform("facebook")

            # 1. Notifications never route to web_search
            for ncmd in (
                "Check notifications.", "Open notifications.", "Open Facebook notifications.",
                "Read notifications.", "Show my notifications.", "What are my latest notifications?",
                "Check my Facebook alerts.",
            ):
                cl = self.engine.classify(ncmd)
                self.assertEqual(cl.get("module"), "social", ncmd)
                self.assertNotEqual(cl.get("intent"), "web_search", ncmd)
            ok_n, msg_n = dispatcher.execute_command("Check my Facebook alerts.")
            self.assertTrue(ok_n)
            self.assertIn("Bibek Gupta liked your post", msg_n)

            # 2. Homepage, profile & previous post
            self.assertEqual(self.engine.classify("Return to Facebook home.").get("intent"), "open_social")
            ok_hp, _ = sm.handle_social_media_command("Return to Facebook home.", current_site="facebook")
            self.assertTrue(ok_hp)
            ok_pp, msg_pp = dispatcher.execute_command("What did I post last?")
            self.assertTrue(ok_pp)
            self.assertIn("My latest VAssist post", msg_pp)

            # 3. All 15 comment-box closing variations
            close_phrases = [
                "Close comment box", "Close the comment section", "Close comments",
                "Exit comments", "Exit comment box", "Hide comments",
                "Hide the comment box", "Go back from comments", "Leave the comment section",
                "Finish commenting", "I'm done commenting", "Close this comment window",
                "Dismiss comments", "Return to the video", "Done with comments",
            ]
            for cp in close_phrases:
                sm._set_comment_state("awaiting_text", "COMMENT_COMPOSING")
                sm._comment_draft = "unsent draft"
                ok_c, msg_c = sm.handle_social_media_command(cp, current_site="facebook")
                self.assertTrue(ok_c, cp)
                self.assertEqual(msg_c, "The comment box is closed. What would you like to do next?", cp)
                self.assertEqual(sm._comment_state, "idle", cp)
            self.assertEqual(calls["comment_send"], 0)

            # 4. All 15 cancellation variations (routed to their matching/active workflow)
            cancel_phrases_msg = [
                "Cancel", "Cancel it", "Cancel this", "Cancel the message",
                "Cancel sending", "Don't send it", "Do not send", "Stop sending",
                "Abort", "Discard it", "Forget this", "Never mind", "I changed my mind",
            ]
            for can_p in cancel_phrases_msg:
                sm._message_state = "draft_ready"
                sm._message_platform = "facebook"
                sm._message_recipient = "Bibek Gupta"
                sm._message_recipient_confirmed = True
                sm._message_draft_parts = ["Draft text"]
                ok_can, _ = sm.handle_social_media_command(can_p, current_site="facebook")
                self.assertTrue(ok_can, can_p)
                self.assertEqual(sm._message_state, "idle", can_p)

            sm._set_comment_state("draft_ready", "COMMENT_READY")
            sm._comment_draft = "Comment to cancel"
            ok_cc, _ = sm.handle_social_media_command("Cancel the comment", current_site="facebook")
            self.assertTrue(ok_cc)
            self.assertEqual(sm._comment_state, "idle")

            sm._reel_share_state = "awaiting_send_confirmation"
            sm._reel_share_lifecycle_state = "AWAITING_SEND_CONFIRMATION"
            sm._reel_share_data = {"platform": "facebook", "reel_id": "rc", "reel_url": "https://www.facebook.com/reel/rc/", "selected_recipient": {"index": 1, "name": "Alice"}, "recipients": [{"index": 1, "name": "Alice"}], "started_at": 9999999999.0, "last_send_key": ""}
            ok_cs_sh, _ = sm.handle_social_media_command("Cancel sharing", current_site="facebook")
            self.assertTrue(ok_cs_sh)
            self.assertEqual(sm._reel_share_state, "cancelled")
            self.assertEqual(calls["msg_send"], 0)

            # 5. All 15 send variations (context-scoped)
            msg_sends = ["Send it", "Send", "Send now", "Send the message", "Send this message", "Submit it", "Submit now", "Go ahead and send", "Send it now", "I'm ready, send it", "Yes, send it"]
            for idx, sp in enumerate(msg_sends):
                sm._message_state = "draft_ready"
                sm._message_platform = "facebook"
                sm._message_recipient = "Bibek Gupta"
                sm._message_recipient_confirmed = True
                sm._message_draft_parts = [f"Msg {idx}"]
                sm._last_msg_send_key = ""
                ok_ms, _ = sm.handle_social_media_command(sp, current_site="facebook")
                self.assertTrue(ok_ms, sp)
            self.assertEqual(calls["msg_send"], len(msg_sends))

            for idx, sp in enumerate(["Send the comment", "Send my comment"]):
                sm._comment_platform = "facebook"
                sm._comment_draft = f"Nice {idx}"
                sm._set_comment_state("draft_ready", "COMMENT_READY")
                ok_cs, _ = sm.handle_social_media_command(sp, current_site="facebook")
                self.assertTrue(ok_cs, sp)
            self.assertEqual(calls["comment_send"], 2)

            for idx, sp in enumerate(["Send the video", "Send this video"]):
                sm._reel_share_state = "awaiting_send_confirmation"
                sm._reel_share_lifecycle_state = "AWAITING_SEND_CONFIRMATION"
                sm._reel_share_data = {"platform": "facebook", "reel_id": f"r{idx}", "reel_url": f"https://www.facebook.com/reel/r{idx}/", "selected_recipient": {"index": 1, "name": "Alice"}, "recipients": [{"index": 1, "name": "Alice"}], "started_at": 9999999999.0, "last_send_key": ""}
                ok_rs, _ = sm.handle_social_media_command(sp, current_site="facebook")
                self.assertTrue(ok_rs, sp)
            self.assertEqual(calls["share_send"], 2)

            # 6. Global task isolation: Reel sharing -> open message box must NOT reuse Alice or send Reel
            sm._reel_share_state = "awaiting_send_confirmation"
            sm._reel_share_lifecycle_state = "AWAITING_SEND_CONFIRMATION"
            sm._reel_share_data = {"platform": "facebook", "reel_id": "r_old", "reel_url": "https://www.facebook.com/reel/r_old/", "selected_recipient": {"index": 1, "name": "Alice"}, "recipients": [{"index": 1, "name": "Alice"}], "started_at": 9999999999.0, "last_send_key": ""}
            ok_sw, msg_sw = dispatcher.execute_command("open message box")
            self.assertTrue(ok_sw)
            self.assertIn("Bibek Gupta", msg_sw)
            self.assertNotIn("Alice", msg_sw)
            self.assertEqual(sm._reel_share_state, "cancelled")

            # 7. Confirmation isolation: Comment draft + "send message" must NOT submit comment
            before_c = calls["comment_send"]
            sm._comment_platform = "facebook"
            sm._comment_draft = "Isolated comment"
            sm._set_comment_state("draft_ready", "COMMENT_READY")
            dispatcher.execute_command("send message")
            self.assertEqual(calls["comment_send"], before_c)
            dispatcher.execute_command("cancel comment")
        finally:
            extension_bridge.BRIDGE.is_connected = orig_conn
            extension_bridge.BRIDGE.social_action = orig_sa
            extension_bridge.BRIDGE.get_current_url = orig_url
            sm._open = orig_open
            dispatcher.speak_and_record = orig_speak
            sm._cancel_message_flow()
            sm._set_comment_state("idle", "IDLE")
            sm._reel_share_state = "idle"
            sm._set_post_state("idle", "POST_IDLE")


if __name__ == "__main__":
    unittest.main(verbosity=2)
