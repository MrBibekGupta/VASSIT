"""Offline regression tests for the VA Assist social-media command router.

These tests mock browser actions. They do not open websites, click real posts,
post comments, or send messages. Run from backend/ with the project's venv:
    python -m unittest discover -s . -p 'test_social_media_regression.py' -v
"""
import unittest
from browser_modules.social_media import social_media as sm


class FakeDOM:
    def __init__(self):
        self.actions = []

    def video_action(self, platform, action):
        self.actions.append(("video_action", platform, action))
        return f"mock {action} completed"

    def next_video(self, platform):
        self.actions.append(("next_video", platform))
        return "mock next video completed"

    def type_text(self, platform, purpose, text):
        self.actions.append(("type_text", platform, purpose, text))
        return f"mock typed {purpose} draft"


def reset_state():
    sm._comment_state = "idle"
    sm._comment_platform = ""
    sm._comment_draft = ""
    sm._message_state = "idle"
    sm._message_platform = ""
    sm._message_recipient = ""
    sm._message_recipient_confirmed = False
    sm._message_draft_parts = []
    sm._last_search_platform = ""
    sm._last_search_query = ""
    sm.SOCIAL_STATE_MANAGER.reset()


class SocialMediaRegressionTests(unittest.TestCase):
    def setUp(self):
        reset_state()
        self.dom = FakeDOM()
        self.old_dom = sm._browser_dom
        self.old_open = sm._open
        sm._browser_dom = lambda: self.dom
        sm._open = lambda platform, url, query="": (True, "")

    def tearDown(self):
        sm._browser_dom = self.old_dom
        sm._open = self.old_open
        reset_state()

    def command(self, text, site="facebook"):
        return sm.handle_social_media_command(text, current_site=site)

    def test_like_ordinary_post_uses_idempotent_dom_action(self):
        handled, response = self.command("like this post")
        self.assertTrue(handled)
        self.assertIn(("video_action", "facebook", "like"), self.dom.actions)

    def test_like_this_alias_routes(self):
        handled, _ = self.command("like this", site="instagram")
        self.assertTrue(handled)
        self.assertIn(("video_action", "instagram", "like"), self.dom.actions)

    def test_next_video_uses_dom_navigation(self):
        handled, response = self.command("next video", site="instagram")
        self.assertTrue(handled)
        self.assertIn(("next_video", "instagram"), self.dom.actions)
        self.assertIn("next video", response.lower())

    def test_comment_on_this_opens_comment_control(self):
        handled, response = self.command("comment on this", site="facebook")
        self.assertTrue(handled)
        self.assertIn(("video_action", "facebook", "comment"), self.dom.actions)
        self.assertEqual(sm._comment_state, "awaiting_text")
        self.assertIn("send comment", response.lower())

    def test_comment_draft_is_not_submitted_until_explicit_command(self):
        self.command("comment on this", site="facebook")
        handled, _ = self.command("Nice post!")
        self.assertTrue(handled)
        self.assertFalse(any(a[:3] == ("video_action", "facebook", "comment_send") for a in self.dom.actions))
        handled, _ = self.command("send comment")
        self.assertTrue(handled)
        self.assertIn(("video_action", "facebook", "comment_send"), self.dom.actions)

    def test_platform_search_stays_on_platform(self):
        opened = []
        sm._open = lambda platform, url, query="": (opened.append((platform, url, query)) or (True, ""))
        handled, response = self.command("search for mountain biking on Facebook")
        self.assertTrue(handled)
        self.assertEqual(opened[0][0], "facebook")
        self.assertIn("facebook.com/search", opened[0][1])
        self.assertIn("mountain biking", response.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
