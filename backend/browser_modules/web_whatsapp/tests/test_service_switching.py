"""Unit tests for Global Service Manager Switching, Task Preservation & Independent Coexistence."""

import unittest
from backend.service_manager import (
    SERVICE_MANAGER,
    SERVICE_WHATSAPP,
    SERVICE_WORD,
    SERVICE_EXCEL,
    SERVICE_EMAIL,
    SERVICE_AI_ASSISTANT,
)
from backend.browser_modules.web_whatsapp import (
    WHATSAPP_STATE_MANAGER,
    WHATSAPP_CONTEXT,
    WHATSAPP_CALLING,
    WHATSAPP_DIALOGUE_MANAGER,
    STATE_MESSAGE_COMPOSITION,
)


class TestServiceSwitching(unittest.TestCase):
    def setUp(self):
        SERVICE_MANAGER.reset_state()
        WHATSAPP_STATE_MANAGER.reset()
        WHATSAPP_CONTEXT.reset()

    def test_whatsapp_to_word_and_back_preservation(self):
        # 1. Start WhatsApp session with draft
        SERVICE_MANAGER.switch_service(SERVICE_WHATSAPP, reason="User opened WhatsApp")
        WHATSAPP_CONTEXT.active_contact = {"name": "Alice Sharma"}
        WHATSAPP_CONTEXT.verified_recipient = "Alice Sharma"
        WHATSAPP_CONTEXT.current_draft = "Draft for Alice."
        WHATSAPP_STATE_MANAGER.set_state(STATE_MESSAGE_COMPOSITION)

        # 2. Switch to Word and preserve WhatsApp
        snapshot = WHATSAPP_STATE_MANAGER.pause_session()
        SERVICE_MANAGER.preserve_task(
            service_id=SERVICE_WHATSAPP,
            task_name="WhatsApp: Alice Sharma",
            task_type="whatsapp_conversation",
            state=snapshot,
        )
        SERVICE_MANAGER.switch_service(SERVICE_WORD, reason="Switched to Word")

        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_WORD)
        self.assertTrue(SERVICE_MANAGER.has_resumable_task(SERVICE_WHATSAPP))

        # 3. Simulate Word drafting and preserve Word
        SERVICE_MANAGER.preserve_task(
            service_id=SERVICE_WORD,
            task_name="Word: Project Report",
            task_type="word_document",
            state={"document_title": "Project Report", "paragraphs": ["Introduction."]},
        )

        # 4. Resume WhatsApp
        self.assertTrue(SERVICE_MANAGER.has_resumable_task(SERVICE_WORD))
        self.assertTrue(SERVICE_MANAGER.has_resumable_task(SERVICE_WHATSAPP))

        resumed_wa = SERVICE_MANAGER.resume_task(SERVICE_WHATSAPP)
        self.assertIsNotNone(resumed_wa)
        ok, msg = WHATSAPP_STATE_MANAGER.resume_session(resumed_wa.state)
        self.assertTrue(ok)
        SERVICE_MANAGER.switch_service(SERVICE_WHATSAPP, reason="Resumed WhatsApp")

        self.assertEqual(SERVICE_MANAGER.active_service, SERVICE_WHATSAPP)
        self.assertEqual(WHATSAPP_CONTEXT.verified_recipient, "Alice Sharma")
        self.assertEqual(WHATSAPP_CONTEXT.current_draft, "Draft for Alice.")
        # Word task is still safely preserved in background!
        self.assertTrue(SERVICE_MANAGER.has_resumable_task(SERVICE_WORD))

    def test_live_call_switch_protection(self):
        # Start a call
        WHATSAPP_CONTEXT.active_contact = {"name": "Bob Pradhan"}
        WHATSAPP_CALLING.initiate_voice_call(confirmed=True)
        self.assertTrue(WHATSAPP_CALLING.is_call_active())

        # When call is active, user asking to open word should prompt protection
        ok, msg = WHATSAPP_DIALOGUE_MANAGER.handle_user_input("open word")
        self.assertFalse(ok)
        self.assertIn("active WhatsApp voice call", msg)
        self.assertTrue(WHATSAPP_CALLING.is_call_active())

        # Clean up call
        WHATSAPP_CALLING.end_call()
        self.assertFalse(WHATSAPP_CALLING.is_call_active())


if __name__ == "__main__":
    unittest.main()
