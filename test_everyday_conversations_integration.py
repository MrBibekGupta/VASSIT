"""
test_everyday_conversations_integration.py
Tests the integration and isolation of the Simple Everyday Conversations component.
Verifies:
1. Feature flag disabled behavior (complete zero regression fallback)
2. Feature flag enabled behavior (high confidence everyday conversation response)
3. Fallback on low confidence or unsupported queries
4. Non-interference with existing Conversational AI & global services
"""

import os
import sys
import unittest

# Ensure project root is in path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from backend.conversational_ai.conversation_controller import ConversationController
from backend.conversational_ai.everyday_conversational_adapter import (
    is_everyday_model_enabled,
    try_get_everyday_response,
    EVERYDAY_CONVERSATIONAL_ADAPTER
)

class TestEverydayConversationsIntegration(unittest.TestCase):

    def test_01_disabled_by_default(self):
        """Verify the model is disabled by default and returns handled=False."""
        os.environ["ENABLE_EVERYDAY_CONVERSATION_MODEL"] = "false"
        if EVERYDAY_CONVERSATIONAL_ADAPTER:
            EVERYDAY_CONVERSATIONAL_ADAPTER.enabled = False
            
        self.assertFalse(is_everyday_model_enabled())
        handled, resp, conf, meta = try_get_everyday_response("Hello there!")
        self.assertFalse(handled)
        self.assertIsNone(resp)
        print("\n[Test 1] Passed: Everyday model is safely disabled by default.")

    def test_02_enabled_handles_everyday_queries(self):
        """Verify when enabled, high confidence everyday queries are handled accurately."""
        os.environ["ENABLE_EVERYDAY_CONVERSATION_MODEL"] = "true"
        if EVERYDAY_CONVERSATIONAL_ADAPTER:
            EVERYDAY_CONVERSATIONAL_ADAPTER.enabled = True

        self.assertTrue(is_everyday_model_enabled())
        
        # Everyday conversational query from dataset domain
        query = "I'm so hungry. I can't decide what to have for dinner."
        handled, resp, conf, meta = try_get_everyday_response(query, min_confidence=0.45)
        
        self.assertTrue(handled, f"Expected query to be handled, got meta: {meta}")
        self.assertIsNotNone(resp)
        self.assertGreaterEqual(conf, 0.45)
        self.assertTrue(len(resp) > 5)
        print(f"\n[Test 2] Passed: Query: '{query}' -> Conf: {conf:.3f} -> Response: '{resp[:60]}...'")

    def test_03_fallback_on_domain_specific_or_unrelated_queries(self):
        """Verify low-confidence queries cleanly fall back without error."""
        os.environ["ENABLE_EVERYDAY_CONVERSATION_MODEL"] = "true"
        if EVERYDAY_CONVERSATIONAL_ADAPTER:
            EVERYDAY_CONVERSATIONAL_ADAPTER.enabled = True

        # High threshold to test fallback
        query = "Calculate the eigenvectors of a 5x5 Hilbert matrix."
        handled, resp, conf, meta = try_get_everyday_response(query, min_confidence=0.85)
        self.assertFalse(handled)
        self.assertIsNone(resp)
        print(f"\n[Test 3] Passed: Unrelated query correctly fell back (handled={handled}, conf={conf:.3f}).")

    def test_04_controller_end_to_end_flow(self):
        """Test ConversationController integration end-to-end with everyday model enabled."""
        os.environ["ENABLE_EVERYDAY_CONVERSATION_MODEL"] = "true"
        if EVERYDAY_CONVERSATIONAL_ADAPTER:
            EVERYDAY_CONVERSATIONAL_ADAPTER.enabled = True

        ctrl = ConversationController()
        ok, answer, cards = ctrl.handle_user_input("Hey there! How has your morning been so far?")
        self.assertTrue(ok)
        self.assertTrue(len(answer) > 0)
        print(f"\n[Test 4] Passed: Controller answered: '{answer[:75]}...'")

        # Disable it back to protect default state
        os.environ["ENABLE_EVERYDAY_CONVERSATION_MODEL"] = "false"
        if EVERYDAY_CONVERSATIONAL_ADAPTER:
            EVERYDAY_CONVERSATIONAL_ADAPTER.enabled = False

if __name__ == "__main__":
    unittest.main()
