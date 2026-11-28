"""
Comprehensive Regression Test Suite:
Separation of WhatsApp and Search Engine Responsibilities.

Validates all commands specified in Section 5 of user request:
- Search tests 1-8
- WhatsApp tests 1-6
- Cross-module tests 1-6
"""

import unittest
from backend.dispatcher import execute_command, intent_engine
from backend.service_manager import SERVICE_MANAGER, SERVICE_BROWSER, SERVICE_WHATSAPP
from backend.browser_modules.web_whatsapp import WHATSAPP_DIALOGUE_MANAGER, STATE_IDLE

WHATSAPP_WELCOME = "WhatsApp is ready. You can find contacts, compose messages, send attachments, or start a voice call."

class TestSearchWhatsAppSeparation(unittest.TestCase):

    def setUp(self):
        WHATSAPP_DIALOGUE_MANAGER.set_dialogue_state(STATE_IDLE)
        WHATSAPP_DIALOGUE_MANAGER.context.current_draft = ""
        WHATSAPP_DIALOGUE_MANAGER.context.verified_recipient = ""
        WHATSAPP_DIALOGUE_MANAGER.context.pending_confirmation = None

    def test_search_01_online_khabar(self):
        SERVICE_MANAGER.switch_service(SERVICE_WHATSAPP, reason="Test WhatsApp active before search")
        ok, msg = execute_command("search for Online Khabar")
        self.assertTrue(ok)
        self.assertNotIn(WHATSAPP_WELCOME, msg)
        self.assertIn("online khabar", msg.lower())
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_BROWSER)

    def test_search_02_kantipur_news(self):
        SERVICE_MANAGER.switch_service(SERVICE_WHATSAPP, reason="Test WhatsApp active before search")
        ok, msg = execute_command("search for Kantipur news")
        self.assertTrue(ok)
        self.assertNotIn(WHATSAPP_WELCOME, msg)
        self.assertIn("kantipur", msg.lower())
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_BROWSER)

    def test_search_03_bbc_news(self):
        SERVICE_MANAGER.switch_service(SERVICE_WHATSAPP, reason="Test WhatsApp active before search")
        ok, msg = execute_command("search for BBC news")
        self.assertTrue(ok)
        self.assertNotIn(WHATSAPP_WELCOME, msg)
        self.assertIn("bbc", msg.lower())
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_BROWSER)

    def test_search_04_python_tutorials(self):
        SERVICE_MANAGER.switch_service(SERVICE_WHATSAPP, reason="Test WhatsApp active before search")
        ok, msg = execute_command("search for Python tutorials")
        self.assertTrue(ok)
        self.assertNotIn(WHATSAPP_WELCOME, msg)
        self.assertIn("python", msg.lower())
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_BROWSER)

    def test_search_05_google(self):
        SERVICE_MANAGER.switch_service(SERVICE_WHATSAPP, reason="Test WhatsApp active before search")
        ok, msg = execute_command("search for Google")
        self.assertTrue(ok)
        self.assertNotIn(WHATSAPP_WELCOME, msg)
        self.assertIn("google", msg.lower())
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_BROWSER)

    def test_search_06_search_for_incomplete(self):
        SERVICE_MANAGER.switch_service(SERVICE_WHATSAPP, reason="Test WhatsApp active before search")
        ok, msg = execute_command("search for")
        self.assertTrue(ok)
        self.assertNotIn(WHATSAPP_WELCOME, msg)
        self.assertTrue(any(phrase in msg.lower() for phrase in ("what would you like to search for", "what you want to search for")))
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_BROWSER)

    def test_search_07_search_then_open_first_result(self):
        ok, msg = execute_command("search for Online Khabar")
        self.assertTrue(ok)
        self.assertNotIn(WHATSAPP_WELCOME, msg)
        ok_open, msg_open = execute_command("open the first result")
        self.assertTrue(ok_open)
        self.assertNotIn(WHATSAPP_WELCOME, msg_open)

    def test_search_08_search_then_read_headlines(self):
        ok, msg = execute_command("search for Kantipur")
        self.assertTrue(ok)
        self.assertNotIn(WHATSAPP_WELCOME, msg)
        ok_read, msg_read = execute_command("read the headlines")
        self.assertTrue(ok_read)
        self.assertNotIn(WHATSAPP_WELCOME, msg_read)

    def test_whatsapp_workflow_complete(self):
        # 1. Open WhatsApp
        ok, msg = execute_command("open whatsapp")
        self.assertTrue(ok)
        self.assertIn("WhatsApp", msg)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_WHATSAPP)

        # 2. Select Web
        ok, msg = execute_command("Web")
        self.assertTrue(ok)
        self.assertIn("WhatsApp Web is open", msg)

        # 3. Find / open chat with contact
        ok, msg = execute_command("find contact Ekraj Dhamala")
        self.assertTrue(ok)
        self.assertIn("Ekraj Dhamala", msg)

        # 4. Compose message
        ok, msg = execute_command("Hello Ekraj, see you soon.")
        self.assertTrue(ok)
        self.assertIn("Hello Ekraj, see you soon.", msg)

        # 5. Attachment decision: No
        ok, msg = execute_command("no")
        self.assertTrue(ok)
        self.assertIn("ready. Can I send it?", msg)

        # 6. Confirm and send
        ok, msg = execute_command("yes")
        self.assertTrue(ok)
        self.assertIn("sent successfully", msg)

    def test_cross_module_switching(self):
        # 1. Search for Online Khabar
        ok1, msg1 = execute_command("search for Online Khabar")
        self.assertTrue(ok1)
        self.assertNotIn(WHATSAPP_WELCOME, msg1)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_BROWSER)

        # 2. Open WhatsApp
        ok2, msg2 = execute_command("open whatsapp")
        self.assertTrue(ok2)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_WHATSAPP)

        # 3. Search for Kantipur (WHATSAPP MUST NOT INTERCEPT)
        ok3, msg3 = execute_command("search for Kantipur")
        self.assertTrue(ok3)
        self.assertNotIn(WHATSAPP_WELCOME, msg3)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_BROWSER)

        # 4. Open a WhatsApp contact
        ok4, msg4 = execute_command("open chat with Ekraj Dhamala")
        self.assertTrue(ok4)
        self.assertIn("Ekraj Dhamala", msg4)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_WHATSAPP)

        # 5. Search for Python (WHATSAPP MUST NOT INTERCEPT)
        ok5, msg5 = execute_command("search for Python")
        self.assertTrue(ok5)
        self.assertNotIn(WHATSAPP_WELCOME, msg5)
        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_BROWSER)

if __name__ == "__main__":
    unittest.main()
