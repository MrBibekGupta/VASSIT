"""Unit tests for Contact and Group Search, Ranking, Disambiguation & Verification."""

import unittest
from backend.browser_modules.web_whatsapp.mock_whatsapp_adapter import MOCK_WHATSAPP
from backend.browser_modules.web_whatsapp.whatsapp_context import WhatsAppContext
from backend.browser_modules.web_whatsapp.whatsapp_contacts import WhatsAppContacts
from backend.browser_modules.web_whatsapp.whatsapp_browser import WhatsAppBrowser


class TestContacts(unittest.TestCase):
    def setUp(self):
        MOCK_WHATSAPP.reset()
        self.context = WhatsAppContext()
        self.browser = WhatsAppBrowser(force_mock=True)
        self.contacts = WhatsAppContacts(browser=self.browser, context=self.context)

    def test_exact_contact_search_and_heading_verification(self):
        status, candidates, msg = self.contacts.search_and_resolve("Alice Sharma")
        self.assertEqual(status, "EXACT_MATCH")
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0]["name"], "Alice Sharma")

        # Open chat and verify heading
        ok, open_msg = self.contacts.open_verified_chat(candidates[0])
        self.assertTrue(ok)
        self.assertIn("Alice Sharma", open_msg)
        self.assertEqual(self.context.verified_recipient, "Alice Sharma")

    def test_group_search(self):
        status, candidates, msg = self.contacts.search_and_resolve("Project Alpha Team")
        self.assertEqual(status, "EXACT_MATCH")
        self.assertTrue(candidates[0].get("is_group"))
        self.assertEqual(candidates[0]["name"], "Project Alpha Team")

    def test_multiple_matches_disambiguation(self):
        status, candidates, msg = self.contacts.search_and_resolve("Sharma")
        self.assertEqual(status, "MULTIPLE_MATCHES")
        self.assertGreaterEqual(len(candidates), 2)
        self.assertIn("matching contacts", msg)
        self.assertEqual(len(self.context.pending_candidates), len(candidates))

        # Disambiguate using ordinal resolution
        resolved = self.context.resolve_ordinal_candidate("the second one")
        self.assertIsNotNone(resolved)
        self.assertEqual(resolved["name"], candidates[1]["name"])

    def test_nonexistent_contact(self):
        status, candidates, msg = self.contacts.search_and_resolve("NonExistentPersonXYZ")
        self.assertEqual(status, "NO_MATCH")
        self.assertEqual(len(candidates), 0)
        self.assertIn("couldn't find any contact", msg.lower())


if __name__ == "__main__":
    unittest.main()
