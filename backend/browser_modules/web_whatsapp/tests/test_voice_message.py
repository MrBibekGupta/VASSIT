"""Unit tests for Real Microphone Voice Message Capture & Sending."""

import unittest
from backend.browser_modules.web_whatsapp.mock_whatsapp_adapter import MOCK_WHATSAPP
from backend.browser_modules.web_whatsapp.whatsapp_context import WhatsAppContext
from backend.browser_modules.web_whatsapp.whatsapp_voice_message import WhatsAppVoiceMessage
from backend.browser_modules.web_whatsapp.whatsapp_browser import WhatsAppBrowser


class TestVoiceMessage(unittest.TestCase):
    def setUp(self):
        MOCK_WHATSAPP.reset()
        self.context = WhatsAppContext()
        self.context.active_contact = {"name": "Deepa Karki"}
        self.context.verified_recipient = "Deepa Karki"
        self.browser = WhatsAppBrowser(force_mock=True)
        self.voice_msg = WhatsAppVoiceMessage(browser=self.browser, context=self.context)

    def test_record_preview_and_send_voice_note(self):
        # 1. Start recording
        ok, msg = self.voice_msg.start_recording()
        self.assertTrue(ok)
        self.assertTrue(self.voice_msg.is_recording)

        # 2. Stop recording
        ok, msg = self.voice_msg.stop_recording()
        self.assertTrue(ok)
        self.assertFalse(self.voice_msg.is_recording)
        self.assertIsNotNone(self.context.pending_voice_message)

        # 3. Unconfirmed send must fail
        ok, msg = self.voice_msg.send_voice_message(confirmed=False)
        self.assertFalse(ok)
        self.assertIn("Are you sure you want to send", msg)

        # 4. Confirmation prompt
        prompt = self.voice_msg.build_confirmation_prompt()
        self.assertIn("Deepa Karki", prompt)

        # 5. Confirmed send
        ok, msg = self.voice_msg.send_voice_message(confirmed=True)
        self.assertTrue(ok)
        self.assertIn("sent successfully", msg)
        self.assertIsNone(self.context.pending_voice_message)

    def test_discard_voice_message(self):
        self.voice_msg.start_recording()
        self.voice_msg.stop_recording()
        self.assertIsNotNone(self.context.pending_voice_message)

        ok, msg = self.voice_msg.discard_voice_message()
        self.assertTrue(ok)
        self.assertIn("discarded", msg)
        self.assertIsNone(self.context.pending_voice_message)


if __name__ == "__main__":
    unittest.main()
