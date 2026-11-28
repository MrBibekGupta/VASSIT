"""Unit tests for Multi-turn Context, Pronoun Resolution, Ordinal Resolution & Serialization."""

import unittest
from backend.browser_modules.web_whatsapp.whatsapp_context import WhatsAppContext


class TestContext(unittest.TestCase):
    def setUp(self):
        self.context = WhatsAppContext()

    def test_pronoun_resolution(self):
        # Male contact
        self.context.active_contact = {"name": "Bob Pradhan", "gender": "male"}
        res = self.context.resolve_pronoun_reference("send him a message")
        self.assertIsNotNone(res)
        self.assertEqual(res["name"], "Bob Pradhan")

        # Female contact
        self.context.active_contact = {"name": "Alice Sharma", "gender": "female"}
        res = self.context.resolve_pronoun_reference("call her")
        self.assertIsNotNone(res)
        self.assertEqual(res["name"], "Alice Sharma")

        # Group contact
        self.context.active_contact = {"name": "Dev Team", "is_group": True}
        res = self.context.resolve_pronoun_reference("message them")
        self.assertIsNotNone(res)
        self.assertEqual(res["name"], "Dev Team")

    def test_ordinal_candidate_resolution(self):
        self.context.pending_candidates = [
            {"name": "Anil KC"},
            {"name": "Anil Shrestha"},
            {"name": "Anil Gurung"},
        ]
        first = self.context.resolve_ordinal_candidate("the first one")
        self.assertEqual(first["name"], "Anil KC")

        second = self.context.resolve_ordinal_candidate("second")
        self.assertEqual(second["name"], "Anil Shrestha")

        third = self.context.resolve_ordinal_candidate("number 3")
        self.assertEqual(third["name"], "Anil Gurung")

    def test_serialization_and_deserialization(self):
        self.context.active_contact = {"name": "Sunita Rai"}
        self.context.verified_recipient = "Sunita Rai"
        self.context.current_draft = "Draft message content."
        self.context.active_platform = "web"

        data = self.context.to_dict()
        self.assertEqual(data["verified_recipient"], "Sunita Rai")
        self.assertEqual(data["current_draft"], "Draft message content.")

        new_ctx = WhatsAppContext.from_dict(data)
        self.assertEqual(new_ctx.verified_recipient, "Sunita Rai")
        self.assertEqual(new_ctx.current_draft, "Draft message content.")
        self.assertEqual(new_ctx.active_platform, "web")


if __name__ == "__main__":
    unittest.main()
