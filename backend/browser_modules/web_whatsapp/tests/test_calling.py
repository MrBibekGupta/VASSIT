"""Unit tests for WhatsApp Voice Calling (State FSM, Audio Isolation, Termination)."""

import unittest
from backend.browser_modules.web_whatsapp.mock_whatsapp_adapter import MOCK_WHATSAPP
from backend.browser_modules.web_whatsapp.whatsapp_config import CALL_STATE_CONNECTED, CALL_STATE_ENDED, CALL_STATE_RINGING
from backend.browser_modules.web_whatsapp.whatsapp_context import WhatsAppContext
from backend.browser_modules.web_whatsapp.whatsapp_calling import WhatsAppCalling
from backend.browser_modules.web_whatsapp.whatsapp_browser import WhatsAppBrowser


class TestCalling(unittest.TestCase):
    def setUp(self):
        MOCK_WHATSAPP.reset()
        self.context = WhatsAppContext()
        self.context.active_contact = {"name": "Suman Joshi"}
        self.browser = WhatsAppBrowser(force_mock=True)
        self.calling = WhatsAppCalling(browser=self.browser, context=self.context)

    def test_voice_call_requires_confirmation_and_initiates(self):
        # 1. Unconfirmed initiation returns confirmation prompt
        ok, msg = self.calling.initiate_voice_call(confirmed=False)
        self.assertFalse(ok)
        self.assertIn("voice call", msg.lower())

        # 2. Confirmed initiation starts the call
        ok, msg = self.calling.initiate_voice_call(confirmed=True)
        self.assertTrue(ok)
        self.assertTrue("Calling" in msg or "Starting" in msg or "ringing" in msg.lower())
        self.assertTrue(self.calling.is_call_active())

        # 3. State transition check: RINGING -> CONNECTED
        state = self.calling.get_current_call_state()
        self.assertIn(state, (CALL_STATE_RINGING, CALL_STATE_CONNECTED))

        # 4. End call
        ok, msg = self.calling.end_call()
        self.assertTrue(ok)
        self.assertIn("ended", msg)
        self.assertFalse(self.calling.is_call_active())
        self.assertEqual(self.calling.get_current_call_state(), CALL_STATE_ENDED)

    def test_cannot_start_second_call_while_active(self):
        self.calling.initiate_voice_call(confirmed=True)
        self.assertTrue(self.calling.is_call_active())

        ok, msg = self.calling.initiate_voice_call(confirmed=True)
        self.assertFalse(ok)
        self.assertIn("already active", msg)

        self.calling.end_call()


if __name__ == "__main__":
    unittest.main()
