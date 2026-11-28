"""Unit tests for WhatsApp Attachments (Validation, Size limit, Preview & Send)."""

import os
import tempfile
import unittest
from backend.browser_modules.web_whatsapp.mock_whatsapp_adapter import MOCK_WHATSAPP
from backend.browser_modules.web_whatsapp.whatsapp_attachments import WhatsAppAttachments
from backend.browser_modules.web_whatsapp.whatsapp_context import WhatsAppContext
from backend.browser_modules.web_whatsapp.whatsapp_browser import WhatsAppBrowser


class TestAttachments(unittest.TestCase):
    def setUp(self):
        MOCK_WHATSAPP.reset()
        self.context = WhatsAppContext()
        self.context.active_contact = {"name": "Charlie Thapa"}
        self.context.verified_recipient = "Charlie Thapa"
        self.browser = WhatsAppBrowser(force_mock=True)
        self.attachments = WhatsAppAttachments(browser=self.browser, context=self.context)

        # Create temporary valid test file
        self.temp_file = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
        self.temp_file.write(b"%PDF-1.4 test content")
        self.temp_file.close()

    def tearDown(self):
        if os.path.exists(self.temp_file.name):
            try:
                os.remove(self.temp_file.name)
            except Exception:
                pass

    def test_stage_and_send_valid_file(self):
        ok, msg = self.attachments.stage_attachment(self.temp_file.name)
        self.assertTrue(ok)
        self.assertIn("Selected attachment", msg)
        self.assertIsNotNone(self.context.pending_attachment)

        # Unconfirmed send must fail
        ok, msg = self.attachments.send_attachment(confirmed=False)
        self.assertFalse(ok)
        self.assertIn("Would you like to send", msg)

        # Confirmation prompt check
        prompt = self.attachments.build_confirmation_prompt()
        self.assertIn("Charlie Thapa", prompt)

        # Confirmed send
        ok, msg = self.attachments.send_attachment(confirmed=True)
        self.assertTrue(ok)
        self.assertIn("sent successfully", msg)
        self.assertIsNone(self.context.pending_attachment)

    def test_unsupported_file_extension(self):
        bad_file = tempfile.NamedTemporaryFile(suffix=".exe", delete=False)
        bad_file.write(b"bad executable")
        bad_file.close()
        try:
            ok, msg = self.attachments.stage_attachment(bad_file.name)
            self.assertFalse(ok)
            self.assertIn("Unsupported file type", msg)
        finally:
            os.remove(bad_file.name)

    def test_nonexistent_file(self):
        ok, msg = self.attachments.stage_attachment("D:\\non_existent_file_xyz.pdf")
        self.assertFalse(ok)
        self.assertIn("File not found", msg)


if __name__ == "__main__":
    unittest.main()
