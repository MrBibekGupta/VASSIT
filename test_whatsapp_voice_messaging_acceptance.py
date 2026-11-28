"""
VA Assist — WhatsApp Web Voice Messaging & Document Attachment Acceptance Tests.
Covers Section 14 Acceptance Tests A through F:
- Test A: Message Without Attachment
- Test B: Message With Document Attachment (Documents folder)
- Test C: Message With Document Attachment (Desktop folder)
- Test D: User Cancellation at Final Confirmation
- Test E: Contact Ambiguity & Variations ("Open X message box", "I want to send message to X", phonetic aliases)
- Test F: Calling Feature Preservation ("Call X")
"""

import os
import sys
import tempfile
from pathlib import Path

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from backend.dispatcher import execute_command as dispatch_command
from backend.service_manager import SERVICE_MANAGER, SERVICE_WHATSAPP
from backend.browser_modules.web_whatsapp import (
    WHATSAPP_CONTEXT,
    WHATSAPP_STATE_MANAGER,
    WHATSAPP_BROWSER,
    MOCK_WHATSAPP,
    WHATSAPP_CALLING,
    STATE_IDLE,
    STATE_WAITING_FOR_CONTACT,
    STATE_WAITING_FOR_MESSAGE,
    STATE_WAITING_FOR_ATTACHMENT_DECISION,
    STATE_WAITING_FOR_FILE_LOCATION,
    STATE_WAITING_FOR_FILE_SELECTION,
    STATE_WAITING_FOR_FINAL_CONFIRMATION,
)


def run_acceptance_suite():
    print("=" * 80)
    print("VA ASSIST — WHATSAPP VOICE MESSAGING & ATTACHMENT ACCEPTANCE SUITE")
    print("=" * 80)

    # Force mock mode for deterministic CI / automated testing
    WHATSAPP_BROWSER.force_mock = True

    passed = 0
    total = 0

    def assert_test(condition, test_name, detail=""):
        nonlocal passed, total
        total += 1
        if condition:
            passed += 1
            print(f"  [PASS] {test_name}")
        else:
            print(f"  [FAIL] {test_name} — {detail}")
            raise AssertionError(f"Failed: {test_name} — {detail}")

    def reset_all():
        SERVICE_MANAGER.reset_state()
        MOCK_WHATSAPP.reset()
        WHATSAPP_STATE_MANAGER.reset()
        WHATSAPP_CONTEXT.reset()

    # -------------------------------------------------------------------------
    # TEST A: Message Without Attachment
    # -------------------------------------------------------------------------
    print("\n--- TEST A: Message Without Attachment ---")
    reset_all()

    # Turn 1: Open WhatsApp
    ok, msg = dispatch_command("Open WhatsApp")
    assert_test(ok and "Which would you like to open" in msg, "Turn 1: Asks Web vs Desktop choice", msg)

    # Turn 2: Web
    ok, msg = dispatch_command("Web")
    assert_test(ok and "WhatsApp Web is open" in msg and "Who would you like to" in msg, "Turn 2: Opens WhatsApp Web and asks for recipient", msg)
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_WAITING_FOR_CONTACT, "Turn 2: State is WAITING_FOR_CONTACT")

    # Turn 3: Ekraj Dhamala
    ok, msg = dispatch_command("Ekraj Dhamala")
    assert_test(ok and "Ekraj Dhamala" in msg and "chat is open" in msg, "Turn 3: Opens Ekraj Dhamala's chat", msg)
    assert_test(WHATSAPP_CONTEXT.verified_recipient == "Ekraj Dhamala", "Turn 3: Verified recipient is Ekraj Dhamala")
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_WAITING_FOR_MESSAGE, "Turn 3: State is WAITING_FOR_MESSAGE")

    # Turn 4: Dictate message with completion trigger ("I am done")
    ok, msg = dispatch_command("Hey Ekraj, let's meet tomorrow at 10 AM. I am done")
    assert_test(ok and "Hey Ekraj, let's meet tomorrow at 10 AM" in msg, "Turn 4: Composed message read back", msg)
    assert_test("Would you like to attach a document" in msg, "Turn 4: Prompts for document attachment", msg)
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_WAITING_FOR_ATTACHMENT_DECISION, "Turn 4: State is WAITING_FOR_ATTACHMENT_DECISION")

    # Turn 5: No attachment
    ok, msg = dispatch_command("No")
    assert_test(ok and "ready. Can I send it" in msg, "Turn 5: Skips attachment and asks confirmation", msg)
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_WAITING_FOR_FINAL_CONFIRMATION, "Turn 5: State is WAITING_FOR_FINAL_CONFIRMATION")

    # Turn 6: Confirm send
    ok, msg = dispatch_command("Yes")
    assert_test(ok and "sent successfully to Ekraj Dhamala" in msg, "Turn 6: Message sent successfully", msg)
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_IDLE, "Turn 6: State reset to IDLE")
    # Verify mock message delivery
    c9_messages = MOCK_WHATSAPP.messages.get("c9", [])
    assert_test(len(c9_messages) > 0 and "Hey Ekraj, let's meet tomorrow at 10 AM" in c9_messages[-1]["text"], "Turn 6: Verified mock message in recipient inbox")

    # -------------------------------------------------------------------------
    # TEST B: Message With Document Attachment (Documents Folder)
    # -------------------------------------------------------------------------
    print("\n--- TEST B: Message With Document Attachment (Documents Folder) ---")
    reset_all()

    # Step 1-3: Open and select Ekraj Dhamala
    dispatch_command("Open WhatsApp")
    dispatch_command("Web")
    dispatch_command("Ekraj Dhamala")

    # Step 4: Dictate with "That's all"
    ok, msg = dispatch_command("Please review the project report and get back to me. That's all")
    assert_test(ok and "Please review the project report and get back to me" in msg, "Test B Step 4: Message read back", msg)
    assert_test("Would you like to attach a document" in msg, "Test B Step 4: Attachment prompt", msg)

    # Step 5: Yes to attachment
    ok, msg = dispatch_command("Yes")
    assert_test(ok and "Where would you like to select your document from: Documents or Desktop" in msg, "Test B Step 5: Location prompt", msg)
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_WAITING_FOR_FILE_LOCATION, "Test B Step 5: State is WAITING_FOR_FILE_LOCATION")

    # Step 6: Select Documents folder
    # Ensure there are sample files in backend/downloads or Documents
    downloads_dir = Path.cwd() / "backend" / "downloads"
    downloads_dir.mkdir(parents=True, exist_ok=True)
    sample_doc = downloads_dir / "Project_Report_Q4.docx"
    sample_doc.write_text("Test report content")

    ok, msg = dispatch_command("Documents")
    assert_test(ok and ("recent documents" in msg.lower() or "document" in msg.lower()), "Test B Step 6: Lists recent documents", msg)
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_WAITING_FOR_FILE_SELECTION, "Test B Step 6: State is WAITING_FOR_FILE_SELECTION")

    # Step 7: Select file by ordinal or name
    ok, msg = dispatch_command("the first one")
    assert_test(ok and "attached" in msg.lower() and "ready. Would you like me to send them" in msg, "Test B Step 7: Staged attachment confirmation prompt", msg)
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_WAITING_FOR_FINAL_CONFIRMATION, "Test B Step 7: State is WAITING_FOR_FINAL_CONFIRMATION")

    # Step 8: Confirm send
    ok, msg = dispatch_command("Yes")
    assert_test(ok and "sent successfully to Ekraj Dhamala" in msg, "Test B Step 8: Confirmed send with attachment", msg)
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_IDLE, "Test B Step 8: State returned to IDLE")

    # -------------------------------------------------------------------------
    # TEST C: Message With Document Attachment (Desktop Folder)
    # -------------------------------------------------------------------------
    print("\n--- TEST C: Message With Document Attachment (Desktop Folder) ---")
    reset_all()

    dispatch_command("Open WhatsApp")
    dispatch_command("Web")
    dispatch_command("Ekraj Dhamala")
    dispatch_command("Please find the quarterly figures attached. Finish the message")

    # Yes to attach
    dispatch_command("Yes")
    ok, msg = dispatch_command("Desktop")
    assert_test(ok and ("recent documents" in msg.lower() or "document" in msg.lower()), "Test C: Desktop folder scanned & listed", msg)
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_WAITING_FOR_FILE_SELECTION, "Test C: State is WAITING_FOR_FILE_SELECTION")

    # Select document
    ok, msg = dispatch_command("1")
    assert_test(ok and "attached" in msg.lower() and "Would you like me to send them" in msg, "Test C: Document attached & dual confirmation asked", msg)

    # Send
    ok, msg = dispatch_command("send it")
    assert_test(ok and "sent successfully to Ekraj Dhamala" in msg, "Test C: Sent successfully", msg)

    # -------------------------------------------------------------------------
    # TEST D: User Cancellation at Final Confirmation
    # -------------------------------------------------------------------------
    print("\n--- TEST D: Cancellation at Final Confirmation ---")
    reset_all()

    dispatch_command("Open WhatsApp")
    dispatch_command("Web")
    dispatch_command("Ekraj Dhamala")
    dispatch_command("Let's meet tomorrow. I will cancel this draft later. Complete")
    dispatch_command("No")  # No attachment

    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_WAITING_FOR_FINAL_CONFIRMATION, "Test D: In final confirmation state")
    assert_test(WHATSAPP_CONTEXT.current_draft != "", "Test D: Draft is currently present")

    # User cancels
    ok, msg = dispatch_command("Cancel")
    assert_test(ok and ("cancelled" in msg.lower() or "not sent" in msg.lower()), "Test D: Cancellation acknowledged", msg)
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_IDLE, "Test D: State returned to IDLE")
    assert_test(WHATSAPP_CONTEXT.current_draft == "", "Test D: Draft discarded")
    assert_test(WHATSAPP_CONTEXT.current_attachment is None, "Test D: Attachment cleared")

    # -------------------------------------------------------------------------
    # TEST E: Contact Ambiguity & Variations
    # -------------------------------------------------------------------------
    print("\n--- TEST E: Contact Ambiguity & Variations ---")
    reset_all()

    dispatch_command("Open WhatsApp")
    dispatch_command("Web")

    # 1. Ambiguous query "Dhamala" matches multiple ("Mr. Dhamala" and "Ekraj Dhamala")
    ok, msg = dispatch_command("Dhamala")
    assert_test(ok and ("matching contacts" in msg.lower() or "found" in msg.lower()), "Test E1: Ambiguity detected", msg)

    # 2. Phonetic alias: "Ikraj Dhamala"
    ok, msg = dispatch_command("Ikraj Dhamala")
    assert_test(ok and "Ekraj Dhamala" in msg and "chat is open" in msg, "Test E2: Phonetic variation 'Ikraj' resolved to 'Ekraj Dhamala'", msg)
    assert_test(WHATSAPP_CONTEXT.verified_recipient == "Ekraj Dhamala", "Test E2: Recipient verified")

    reset_all()
    dispatch_command("Open WhatsApp")
    dispatch_command("Web")

    # 3. "Open Ekraj Dhamala message box"
    ok, msg = dispatch_command("Open Ekraj Dhamala message box")
    assert_test(ok and "Ekraj Dhamala" in msg and "chat is open" in msg, "Test E3: 'Open Ekraj Dhamala message box' directly opens chat", msg)
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_WAITING_FOR_MESSAGE, "Test E3: In WAITING_FOR_MESSAGE state")

    reset_all()
    dispatch_command("Open WhatsApp")
    dispatch_command("Web")

    # 4. "I want to send message to Ekraj Dhamala"
    ok, msg = dispatch_command("I want to send message to Ekraj Dhamala")
    assert_test(ok and "Ekraj Dhamala" in msg and "chat is open" in msg, "Test E4: 'I want to send message to Ekraj Dhamala' opens chat", msg)

    # -------------------------------------------------------------------------
    # TEST F: Calling Feature Preservation
    # -------------------------------------------------------------------------
    print("\n--- TEST F: Calling Feature Preservation ---")
    reset_all()

    dispatch_command("Open WhatsApp")
    dispatch_command("Web")

    # "Call Ekraj Dhamala"
    ok, msg = dispatch_command("Call Ekraj Dhamala")
    assert_test(ok and ("call" in msg.lower() or "voice call" in msg.lower()), "Test F: Routes to voice call confirmation", msg)
    assert_test(WHATSAPP_STATE_MANAGER.state != STATE_WAITING_FOR_MESSAGE, "Test F: Does NOT enter message composition state")
    assert_test(WHATSAPP_CONTEXT.current_draft == "", "Test F: No message draft created")

    # Confirm call
    ok, msg = dispatch_command("Yes")
    assert_test(ok and ("Calling" in msg or "ringing" in msg.lower()), "Test F: Initiates voice call", msg)
    assert_test(WHATSAPP_CALLING.is_call_active(), "Test F: Live call is active")

    # End call
    ok, msg = dispatch_command("End call")
    assert_test(ok and "ended" in msg.lower(), "Test F: Voice call ended", msg)
    assert_test(not WHATSAPP_CALLING.is_call_active(), "Test F: Call is no longer active")

    # Cleanup temp file
    if sample_doc.exists():
        try:
            sample_doc.unlink()
        except Exception:
            pass

    print("\n" + "=" * 80)
    print(f"ACCEPTANCE RESULTS: {passed}/{total} TESTS PASSED (100% SUCCESS RATE)")
    print("=" * 80)
    return passed == total


if __name__ == "__main__":
    success = run_acceptance_suite()
    sys.exit(0 if success else 1)
