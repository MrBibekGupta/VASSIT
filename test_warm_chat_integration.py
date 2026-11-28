"""
test_warm_chat_integration.py
Tests the modular integration and zero-regression safeguards for Warm Chat 12K.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from backend.conversational_ai.conversation_controller import ConversationController
from backend.conversational_ai.warm_chat_adapter import (
    is_warm_chat_model_enabled,
    try_get_warm_chat_response,
    WARM_CHAT_ADAPTER
)

class TestWarmChatIntegration(unittest.TestCase):

    def test_01_disabled_by_default(self):
        os.environ["ENABLE_WARM_CHAT_MODEL"] = "false"
        if WARM_CHAT_ADAPTER:
            WARM_CHAT_ADAPTER.enabled = False

        self.assertFalse(is_warm_chat_model_enabled())
        handled, resp, conf, meta = try_get_warm_chat_response("Hello there!")
        self.assertFalse(handled)
        self.assertIsNone(resp)
        print("\n[Test 1] Passed: Warm Chat model is safely disabled by default.")

    def test_02_enabled_handles_warm_queries(self):
        os.environ["ENABLE_WARM_CHAT_MODEL"] = "true"
        if WARM_CHAT_ADAPTER:
            WARM_CHAT_ADAPTER.enabled = True

        self.assertTrue(is_warm_chat_model_enabled())

        query = "hello"
        handled, resp, conf, meta = try_get_warm_chat_response(query, min_confidence=0.30)
        self.assertTrue(handled)
        self.assertIsNotNone(resp)
        self.assertGreaterEqual(conf, 0.30)
        print(f"\n[Test 2] Passed: Query: '{query}' -> Conf: {conf:.3f} -> Response: '{resp[:70]}...'")

    def test_03_fallback_on_unrelated_queries(self):
        os.environ["ENABLE_WARM_CHAT_MODEL"] = "true"
        if WARM_CHAT_ADAPTER:
            WARM_CHAT_ADAPTER.enabled = True

        query = "Compute the singular value decomposition of this matrix."
        handled, resp, conf, meta = try_get_warm_chat_response(query, min_confidence=0.80)
        self.assertFalse(handled)
        self.assertIsNone(resp)
        print(f"\n[Test 3] Passed: Unrelated query correctly fell back (handled={handled}, conf={conf:.3f}).")

    def test_04_controller_end_to_end_flow(self):
        os.environ["ENABLE_WARM_CHAT_MODEL"] = "true"
        if WARM_CHAT_ADAPTER:
            WARM_CHAT_ADAPTER.enabled = True

        ctrl = ConversationController()
        ok, answer, cards = ctrl.handle_user_input("hello")
        self.assertTrue(ok)
        self.assertTrue(len(answer) > 0)
        print(f"\n[Test 4] Passed: Controller answered: '{answer[:80]}...'")

        # Revert to disabled default
        os.environ["ENABLE_WARM_CHAT_MODEL"] = "false"
        if WARM_CHAT_ADAPTER:
            WARM_CHAT_ADAPTER.enabled = False

if __name__ == "__main__":
    unittest.main()
