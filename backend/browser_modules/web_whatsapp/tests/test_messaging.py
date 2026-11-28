"""Unit tests for Message Composition, Editing, Tone, Review & Confirmation."""

import unittest
from backend.browser_modules.web_whatsapp.mock_whatsapp_adapter import MOCK_WHATSAPP
from backend.browser_modules.web_whatsapp.whatsapp_context import WhatsAppContext
from backend.browser_modules.web_whatsapp.whatsapp_messaging import WhatsAppMessaging
from backend.browser_modules.web_whatsapp.whatsapp_browser import WhatsAppBrowser


class TestMessaging(unittest.TestCase):
    def setUp(self):
        MOCK_WHATSAPP.reset()
        self.context = WhatsAppContext()
        self.context.active_contact = {"name": "Bob Pradhan", "gender": "male"}
        self.context.verified_recipient = "Bob Pradhan"
        self.browser = WhatsAppBrowser(force_mock=True)
        self.messaging = WhatsAppMessaging(browser=self.browser, context=self.context)

    def test_draft_and_send_with_confirmation(self):
        self.messaging.set_draft("Hello Bob, please review the report.")
        self.assertEqual(self.context.current_draft, "Hello Bob, please review the report.")

        # Trying to send without confirmation must fail
        ok, msg = self.messaging.send_message(confirmed=False)
        self.assertFalse(ok)
        self.assertIn("Would you like to send it", msg)

        # Build prompt
        prompt = self.messaging.build_confirmation_prompt()
        self.assertIn("Bob Pradhan", prompt)
        self.assertIn("Hello Bob, please review the report.", prompt)

        # Send with confirmation
        ok, msg = self.messaging.send_message(confirmed=True)
        self.assertTrue(ok)
        self.assertIn("sent successfully", msg)
        self.assertEqual(self.context.current_draft, "")

    def test_editing_remove_sentence(self):
        self.messaging.set_draft("First sentence here. Second sentence to delete.")
        updated = self.messaging.remove_last_sentence()
        self.assertEqual(updated, "First sentence here.")

    def test_editing_tone_transform(self):
        self.messaging.set_draft("hey can we meet up tomorrow")
        prof = self.messaging.transform_tone("professional")
        self.assertTrue("Hello" in prof or "Thank you" in prof)

        concise = self.messaging.transform_tone("concise")
        self.assertTrue(len(concise) <= len(prof))

    def test_discard_draft(self):
        self.messaging.set_draft("This should be cancelled.")
        msg = self.messaging.discard_draft()
        self.assertIn("discarded", msg)
        self.assertEqual(self.context.current_draft, "")


if __name__ == "__main__":
    unittest.main()
