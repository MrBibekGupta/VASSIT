"""Unit tests for WhatsApp opening (Web & Desktop)."""

import unittest
from backend.browser_modules.web_whatsapp.whatsapp_config import PLATFORM_WEB, PLATFORM_DESKTOP
from backend.browser_modules.web_whatsapp.mock_whatsapp_adapter import MOCK_WHATSAPP
from backend.browser_modules.web_whatsapp.whatsapp_browser import WhatsAppBrowser
from backend.browser_modules.web_whatsapp.whatsapp_desktop import WhatsAppDesktop


class TestWhatsAppOpen(unittest.TestCase):
    def setUp(self):
        MOCK_WHATSAPP.reset()
        self.browser = WhatsAppBrowser(force_mock=True)
        self.desktop = WhatsAppDesktop(force_mock=True)

    def test_open_whatsapp_web_preserves_authenticated_session(self):
        ok, msg = self.browser.open_whatsapp_web()
        self.assertTrue(ok)
        self.assertIn("WhatsApp Web is open", msg)
        auth = self.browser.check_auth_status()
        self.assertTrue(auth["authenticated"])
        self.assertFalse(auth["qr_required"])

    def test_open_whatsapp_desktop(self):
        is_inst = self.desktop.is_installed()
        self.assertTrue(is_inst)
        ok, msg = self.desktop.open_desktop()
        self.assertTrue(ok)
        self.assertIn("WhatsApp Desktop", msg)


if __name__ == "__main__":
    unittest.main()
