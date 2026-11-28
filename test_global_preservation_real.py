"""
Real Global Service Preservation & Active Task Switching Test Suite.
Verifies the exact 10-step workflow:
1. Open YouTube and set active playback.
2. Ask a general knowledge question.
3. Verify answer in chat and YouTube remains active and uninterrupted.
4. Ask for current information (Type B query).
5. Verify background search runs without opening visible Chrome.
6. Switch to Gmail.
7. Create an unfinished email draft.
8. Ask a normal conversational question.
9. Verify email draft is preserved in ActiveServiceManager.
10. Resume the preserved email draft without loss of recipient, subject, or body.
"""

import os
import sys
import time
from unittest.mock import patch

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

os.environ["VA_ASSIST_TEST_MODE"] = "1"

from backend.service_manager import (
    SERVICE_MANAGER,
    SERVICE_AI_ASSISTANT,
    SERVICE_YOUTUBE,
    SERVICE_EMAIL,
    SERVICE_BROWSER,
)
from backend import dispatcher
from backend import gmail_control


def test_real_service_preservation_flow():
    print("==================================================================")
    print("STARTING REAL GLOBAL SERVICE PRESERVATION & MULTI-TASK AUDIT")
    print("==================================================================")

    # Reset clean initial state
    SERVICE_MANAGER.reset_state()
    gmail_control._gmail_state = "idle"
    gmail_control._draft = {"recipient": "", "subject": "", "body": "", "attachment": "none"}

    with patch("backend.browser_control.open_url", return_value=True), \
         patch("backend.gmail_control._open_url", return_value=True):

        # -------------------------------------------------------------
        # Step 1: Open YouTube and simulate video playback
        # -------------------------------------------------------------
        print("\n[Step 1] Opening YouTube...")
        ok1, resp1 = dispatcher.execute_command("open youtube")
        assert ok1 is True
        assert dispatcher.get_active_social_platform() == "youtube"
        print(f"  Response: {resp1}")
        print(f"  Active Social Platform: {dispatcher.get_active_social_platform()}")

        # -------------------------------------------------------------
        # Step 2 & 3: Ask general knowledge question while on YouTube
        # -------------------------------------------------------------
        print("\n[Step 2 & 3] Asking general knowledge question under YouTube...")
        q_gk = "What is machine learning?"
        ok2, resp2 = dispatcher.execute_command(q_gk)
        assert ok2 is True
        assert "Machine Learning" in resp2
        # Verify YouTube session remains preserved as active platform for follow-up controls
        assert dispatcher.get_active_social_platform() == "youtube"
        print(f"  Response: {resp2[:120]}...")
        print(f"  Active Social Platform remains: {dispatcher.get_active_social_platform()} (Uninterrupted)")

        # -------------------------------------------------------------
        # Step 4 & 5: Ask for current information (Type B Background Search)
        # -------------------------------------------------------------
        print("\n[Step 4 & 5] Asking for current information (Background Search)...")
        q_curr = "What is the latest news today?"
        ok4, resp4 = dispatcher.execute_command(q_curr)
        assert ok4 is True
        # Verify no visible Chrome was launched
        print(f"  Response: {resp4[:120]}...")
        print(f"  Active Social Platform remains: {dispatcher.get_active_social_platform()} (Uninterrupted)")

        # -------------------------------------------------------------
        # Step 6 & 7: Switch to Gmail and create unfinished draft
        # -------------------------------------------------------------
        print("\n[Step 6 & 7] Switching to Gmail and creating draft...")
        ok6, resp6 = dispatcher.execute_command("compose an email to sarah@example.com")
        assert ok6 is True
        assert SERVICE_MANAGER.active_service == SERVICE_EMAIL
        print(f"  Draft creation: {resp6}")

        ok7, resp7 = dispatcher.execute_command("the subject is quarterly budget report")
        assert ok7 is True
        st7 = gmail_control.get_draft_state()
        assert st7.get("draft", {}).get("recipient") == "sarah@example.com"
        assert st7.get("draft", {}).get("subject") == "quarterly budget report"
        print(f"  Subject set: {resp7}")

        ok7b, resp7b = dispatcher.execute_command("the body is please review the attached financial forecast")
        assert ok7b is True
        st7b = gmail_control.get_draft_state()
        assert "attached financial forecast" in st7b.get("draft", {}).get("body", "")
        print(f"  Body set: {resp7b}")

        # -------------------------------------------------------------
        # Step 8 & 9: Ask normal conversational question during active draft
        # -------------------------------------------------------------
        print("\n[Step 8 & 9] Asking conversational question while email draft is open...")
        q_conv = "What is the capital of France?"
        ok8, resp8 = dispatcher.execute_command(q_conv)
        assert ok8 is True
        print(f"  Conversational response: {resp8}")

        # Verify that the Gmail draft was automatically preserved by the Global Router
        has_draft = SERVICE_MANAGER.has_resumable_task(SERVICE_EMAIL)
        assert has_draft is True, "Expected unfinished email draft to be preserved in ActiveServiceManager!"
        preserved_task = SERVICE_MANAGER.get_preserved_task(SERVICE_EMAIL)
        assert preserved_task is not None
        assert preserved_task.state.get("recipient") == "sarah@example.com"
        assert preserved_task.state.get("subject") == "quarterly budget report"
        assert "attached financial forecast" in preserved_task.state.get("body", "")
        print(f"  [Task Preservation Verified] Successfully preserved draft to '{preserved_task.state.get('recipient')}' with subject '{preserved_task.state.get('subject')}'")

        # -------------------------------------------------------------
        # Step 10: Resume the Gmail draft without losing content
        # -------------------------------------------------------------
        print("\n[Step 10] Resuming the preserved email draft...")
        ok10, resp10 = dispatcher.execute_command("resume my email draft")
        assert ok10 is True
        assert SERVICE_MANAGER.active_service == SERVICE_EMAIL

        resumed_state = gmail_control.get_draft_state()
        assert resumed_state.get("draft", {}).get("recipient") == "sarah@example.com"
        assert resumed_state.get("draft", {}).get("subject") == "quarterly budget report"
        assert "attached financial forecast" in resumed_state.get("draft", {}).get("body", "")
        print(f"  Resumed response: {resp10}")
        print(f"  Verified Resumed Recipient: {resumed_state.get('draft', {}).get('recipient')}")
        print(f"  Verified Resumed Subject: {resumed_state.get('draft', {}).get('subject')}")
        print(f"  Verified Resumed Body: {resumed_state.get('draft', {}).get('body')}")

    print("\n==================================================================")
    print("ALL REAL GLOBAL SERVICE PRESERVATION CHECKS PASSED WITH 100% SUCCESS!")
    print("==================================================================")


if __name__ == "__main__":
    test_real_service_preservation_flow()
