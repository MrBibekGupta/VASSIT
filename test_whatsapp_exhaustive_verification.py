"""
Comprehensive Independent Verification Suite for WhatsApp Web Voice Messaging,
Document Attachment, State Integrity, Cancellation, and Punctuation Deduplication.
"""

import os
import sys
import tempfile
import time
from pathlib import Path

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from backend.dispatcher import execute_command as dispatch_command
from backend.service_manager import SERVICE_MANAGER
from backend.browser_modules.web_whatsapp import (
    WHATSAPP_CONTEXT,
    WHATSAPP_STATE_MANAGER,
    WHATSAPP_BROWSER,
    WHATSAPP_ATTACHMENTS,
    MOCK_WHATSAPP,
    WHATSAPP_CALLING,
)
from backend.browser_modules.web_whatsapp.whatsapp_config import (
    STATE_IDLE,
    STATE_WAITING_FOR_CONTACT,
    STATE_WAITING_FOR_MESSAGE,
    STATE_WAITING_FOR_ATTACHMENT_DECISION,
    STATE_WAITING_FOR_FILE_LOCATION,
    STATE_WAITING_FOR_FILE_SELECTION,
    STATE_WAITING_FOR_FINAL_CONFIRMATION,
    STATE_SEND_CONFIRMATION,
    STATE_CALL_CONFIRMATION,
    STATE_CALL_ACTIVE,
    SUPPORTED_ATTACHMENT_EXTENSIONS,
)


def run_exhaustive_suite():
    print("=" * 80)
    print("VA ASSIST — EXHAUSTIVE WHATSAPP INDEPENDENT VERIFICATION SUITE")
    print("=" * 80)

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
    # PART 1: Punctuation Deduplication & Message Formatting
    # -------------------------------------------------------------------------
    print("\n--- PART 1: Punctuation Deduplication & Message Formatting ---")

    # Case 1.1: Dictated message ending with a period + "I am done"
    reset_all()
    dispatch_command("Open WhatsApp")
    dispatch_command("Web")
    dispatch_command("Ekraj Dhamala")
    ok, msg = dispatch_command("Hey Ekraj, let's meet tomorrow at 10 AM. I am done")
    assert_test("10 AM. Would" in msg and "10 AM.. Would" not in msg, "1.1: Period deduplication with 'I am done'", msg)
    assert_test(WHATSAPP_CONTEXT.current_draft == "Hey Ekraj, let's meet tomorrow at 10 AM.", "1.1: Draft preserves original sentence with single period")

    # Case 1.2: Dictated message ending without punctuation + "I'm done"
    reset_all()
    dispatch_command("Open WhatsApp")
    dispatch_command("Web")
    dispatch_command("Ekraj Dhamala")
    ok, msg = dispatch_command("Project deadline is pushed to next Friday I'm done")
    assert_test("next Friday. Would" in msg and "next Friday.. Would" not in msg, "1.2: Appends single period cleanly when absent", msg)
    assert_test(WHATSAPP_CONTEXT.current_draft == "Project deadline is pushed to next Friday", "1.2: Draft text clean")

    # Case 1.3: Dictated message ending with question mark + "That's all"
    reset_all()
    dispatch_command("Open WhatsApp")
    dispatch_command("Web")
    dispatch_command("Ekraj Dhamala")
    ok, msg = dispatch_command("Can you send me the latest deck? That's all")
    assert_test("latest deck? Would" in msg and "latest deck?. Would" not in msg, "1.3: Question mark preserved without trailing period", msg)

    # Case 1.4: Empty message guard
    reset_all()
    dispatch_command("Open WhatsApp")
    dispatch_command("Web")
    dispatch_command("Ekraj Dhamala")
    ok, msg = dispatch_command("I am done")
    assert_test(ok and "What message would you like to send?" in msg, "1.4: Empty message cannot be drafted or sent via completion phrase", msg)
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_WAITING_FOR_MESSAGE, "1.4: Remains in WAITING_FOR_MESSAGE on empty draft")

    # Case 1.5: Read back exact message
    reset_all()
    dispatch_command("Open WhatsApp")
    dispatch_command("Web")
    dispatch_command("Ekraj Dhamala")
    dispatch_command("Please review section 4 of the contract. Complete")
    ok, msg = dispatch_command("read my message again")
    assert_test("Your draft to Ekraj Dhamala is: 'Please review section 4 of the contract.'" in msg, "1.5: Exact message read back matches draft", msg)

    # -------------------------------------------------------------------------
    # PART 2: Confirmation & Cancellation Independence Across States
    # -------------------------------------------------------------------------
    print("\n--- PART 2: Confirmation & Cancellation Independence Across States ---")

    # 2.1: Cancel during dictation -> cancel draft, reset to IDLE
    reset_all()
    dispatch_command("Open WhatsApp")
    dispatch_command("Web")
    dispatch_command("Ekraj Dhamala")
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_WAITING_FOR_MESSAGE, "2.1: In dictation state")
    ok, msg = dispatch_command("cancel")
    assert_test(ok and "cancelled" in msg.lower(), "2.1: 'cancel' cancels the dictation draft", msg)
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_IDLE, "2.1: State reset to IDLE after cancel during dictation")
    assert_test(WHATSAPP_CONTEXT.current_draft == "", "2.1: Draft is empty")

    # 2.2: Cancel during attachment decision -> cancel draft, reset to IDLE
    reset_all()
    dispatch_command("Open WhatsApp")
    dispatch_command("Web")
    dispatch_command("Ekraj Dhamala")
    dispatch_command("Quarterly review notes. Finish the message")
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_WAITING_FOR_ATTACHMENT_DECISION, "2.2: In attachment decision state")
    ok, msg = dispatch_command("cancel")
    assert_test(ok and "cancelled" in msg.lower(), "2.2: 'cancel' at attachment decision cancels sending", msg)
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_IDLE, "2.2: State reset to IDLE")
    assert_test(WHATSAPP_CONTEXT.current_draft == "", "2.2: Draft discarded")

    # 2.3: No to attachment -> proceeds to final confirmation (draft preserved)
    reset_all()
    dispatch_command("Open WhatsApp")
    dispatch_command("Web")
    dispatch_command("Ekraj Dhamala")
    dispatch_command("Meeting at 5 PM. I am done")
    ok, msg = dispatch_command("no")
    assert_test(ok and "ready. Can I send it?" in msg, "2.3: 'no' to attachment proceeds to final confirmation", msg)
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_WAITING_FOR_FINAL_CONFIRMATION, "2.3: State is WAITING_FOR_FINAL_CONFIRMATION")
    assert_test(WHATSAPP_CONTEXT.current_draft != "", "2.3: Draft preserved for sending")

    # 2.4: Cancel during file location -> discards staged attachment, preserves draft, goes to final confirmation
    reset_all()
    dispatch_command("Open WhatsApp")
    dispatch_command("Web")
    dispatch_command("Ekraj Dhamala")
    dispatch_command("See attached document. I am done")
    dispatch_command("yes")  # Yes to attach
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_WAITING_FOR_FILE_LOCATION, "2.4: In file location state")
    ok, msg = dispatch_command("cancel")
    assert_test(ok and "Attachment cancelled" in msg and "Can I send it?" in msg, "2.4: Cancelling location discards attachment and asks to send message", msg)
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_WAITING_FOR_FINAL_CONFIRMATION, "2.4: State is WAITING_FOR_FINAL_CONFIRMATION")
    assert_test(WHATSAPP_CONTEXT.current_attachment is None, "2.4: Attachment is None")
    assert_test(WHATSAPP_CONTEXT.current_draft != "", "2.4: Message draft preserved")

    # 2.5: Cancel during file selection -> discards staged attachment, preserves draft, goes to final confirmation
    reset_all()
    downloads_dir = Path.cwd() / "backend" / "downloads"
    downloads_dir.mkdir(parents=True, exist_ok=True)
    sample_doc = downloads_dir / "Invoice_Sample_2026.docx"
    sample_doc.write_text("Sample invoice content")

    dispatch_command("Open WhatsApp")
    dispatch_command("Web")
    dispatch_command("Ekraj Dhamala")
    dispatch_command("Here is the invoice. I am done")
    dispatch_command("yes")
    dispatch_command("Documents")
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_WAITING_FOR_FILE_SELECTION, "2.5: In file selection state")
    ok, msg = dispatch_command("cancel")
    assert_test(ok and "Attachment cancelled" in msg and "Can I send it?" in msg, "2.5: Cancelling file selection discards attachment and prompts message send", msg)
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_WAITING_FOR_FINAL_CONFIRMATION, "2.5: State transitioned to WAITING_FOR_FINAL_CONFIRMATION")
    assert_test(WHATSAPP_CONTEXT.current_attachment is None, "2.5: Attachment cleared")
    assert_test(WHATSAPP_CONTEXT.current_draft != "", "2.5: Draft preserved")

    # 2.6: No to final confirmation -> cancels sending, discards draft, returns to IDLE
    ok, msg = dispatch_command("no")
    assert_test(ok and "cancelled" in msg.lower(), "2.6: 'no' to final confirmation cancels send", msg)
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_IDLE, "2.6: State is IDLE")
    assert_test(WHATSAPP_CONTEXT.current_draft == "", "2.6: Draft discarded")

    # 2.7: Yes outside final-confirmation state -> must NOT send anything
    reset_all()
    dispatch_command("Open WhatsApp")
    dispatch_command("Web")
    assert_test(WHATSAPP_STATE_MANAGER.state == STATE_WAITING_FOR_CONTACT, "2.7: State is WAITING_FOR_CONTACT")
    msg_count_before = sum(len(v) for v in MOCK_WHATSAPP.messages.values())
    ok, msg = dispatch_command("yes")
    msg_count_after = sum(len(v) for v in MOCK_WHATSAPP.messages.values())
    assert_test(msg_count_before == msg_count_after, "2.7: 'yes' in WAITING_FOR_CONTACT does NOT send anything")
    assert_test(WHATSAPP_STATE_MANAGER.state != STATE_IDLE, "2.7: State did not transition to sent/idle")

    # 2.8: No outside attachment/final-confirmation states -> must not cancel unrelated tasks
    reset_all()
    dispatch_command("Open WhatsApp")
    dispatch_command("Web")
    msg_count_before = sum(len(v) for v in MOCK_WHATSAPP.messages.values())
    ok, msg = dispatch_command("no")
    msg_count_after = sum(len(v) for v in MOCK_WHATSAPP.messages.values())
    assert_test(msg_count_before == msg_count_after, "2.8: 'no' in WAITING_FOR_CONTACT is harmless")

    # -------------------------------------------------------------------------
    # PART 3: Document Attachment Discovery & Resolution
    # -------------------------------------------------------------------------
    print("\n--- PART 3: Document Attachment Discovery & Resolution ---")

    # Create temporary directory with test files of various names: spaces, punctuation, similar names
    temp_test_dir = Path(tempfile.mkdtemp(prefix="va_test_docs_"))
    try:
        # Create 6 files with timestamps 1 second apart
        f1 = temp_test_dir / "Annual Report 2026 (Final).pdf"
        f2 = temp_test_dir / "Annual Report 2025.pdf"
        f3 = temp_test_dir / "Invoice #1042 - Acme Corp.xlsx"
        f4 = temp_test_dir / "Meeting-Notes_Nov-22.docx"
        f5 = temp_test_dir / "presentation slides v2.0.pptx"
        f6 = temp_test_dir / "old_archive_unsupported.xyz"
        f7 = temp_test_dir / "older_doc.txt"

        for idx, p in enumerate([f7, f2, f6, f5, f4, f3, f1]):
            p.write_text(f"Content of {p.name}")
            # Ensure distinct mtimes
            mtime = time.time() - (100 - idx * 10)
            os.utime(p, (mtime, mtime))

        # Test scan directly via get_recent_documents
        ok, listed_files, speech = WHATSAPP_ATTACHMENTS.get_recent_documents("Documents", max_files=5)
        assert_test(ok, "3.1: get_recent_documents succeeds")
        assert_test(len(listed_files) <= 5, "3.2: Max 5 files listed")

        # Test resolve_file_selection with spaces, punctuation and similar names
        mock_file_list = [
            {"name": "Annual Report 2026 (Final).pdf", "path": str(f1), "ext": ".pdf"},
            {"name": "Annual Report 2025.pdf", "path": str(f2), "ext": ".pdf"},
            {"name": "Invoice #1042 - Acme Corp.xlsx", "path": str(f3), "ext": ".xlsx"},
            {"name": "Meeting-Notes_Nov-22.docx", "path": str(f4), "ext": ".docx"},
            {"name": "presentation slides v2.0.pptx", "path": str(f5), "ext": ".pptx"},
        ]

        # Resolution 1: Ordinal "the first one"
        matched, amb, m = WHATSAPP_ATTACHMENTS.resolve_file_selection("the first one", mock_file_list)
        assert_test(matched and matched["name"] == "Annual Report 2026 (Final).pdf", "3.3: Resolves 'the first one' to top file")

        # Resolution 2: Ordinal "number 3"
        matched, amb, m = WHATSAPP_ATTACHMENTS.resolve_file_selection("number 3", mock_file_list)
        assert_test(matched and matched["name"] == "Invoice #1042 - Acme Corp.xlsx", "3.4: Resolves 'number 3' to 3rd file")

        # Resolution 3: Punctuation & spaces "Annual Report 2026"
        matched, amb, m = WHATSAPP_ATTACHMENTS.resolve_file_selection("Annual Report 2026", mock_file_list)
        assert_test(matched and matched["name"] == "Annual Report 2026 (Final).pdf", "3.5: Resolves filename with spaces and parentheses")

        # Resolution 4: Special characters "Invoice #1042"
        matched, amb, m = WHATSAPP_ATTACHMENTS.resolve_file_selection("Invoice #1042", mock_file_list)
        assert_test(matched and matched["name"] == "Invoice #1042 - Acme Corp.xlsx", "3.6: Resolves filename with '#' and dashes")

        # Resolution 5: Ambiguous query "Annual Report"
        matched, amb, m = WHATSAPP_ATTACHMENTS.resolve_file_selection("Annual Report", mock_file_list)
        assert_test(amb and "matching files" in m and len(amb) == 2, "3.7: Flags ambiguous filename match between 2025 and 2026")

    finally:
        if sample_doc.exists():
            try: sample_doc.unlink()
            except Exception: pass
        # Cleanup temp directory
        for p in temp_test_dir.iterdir():
            try: p.unlink()
            except Exception: pass
        try: temp_test_dir.rmdir()
        except Exception: pass

    # -------------------------------------------------------------------------
    # PART 4: Verification of All 16 WhatsApp States & Fallbacks
    # -------------------------------------------------------------------------
    print("\n--- PART 4: Verification of All 16 WhatsApp States & Fallbacks ---")

    all_states = [
        "WHATSAPP_NOT_OPEN",
        "WHATSAPP_OPEN",
        "WAITING_FOR_CONTACT",
        "SEARCHING_CONTACT",
        "CONTACT_SELECTED",
        "WAITING_FOR_MESSAGE",
        "DICTATING_MESSAGE",
        "MESSAGE_COMPOSED",
        "WAITING_FOR_ATTACHMENT_DECISION",
        "WAITING_FOR_FILE_LOCATION",
        "LISTING_RECENT_FILES",
        "WAITING_FOR_FILE_SELECTION",
        "ATTACHING_FILE",
        "ATTACHMENT_READY",
        "WAITING_FOR_FINAL_CONFIRMATION",
        "SENDING_MESSAGE",
    ]

    for st in all_states:
        WHATSAPP_STATE_MANAGER.set_state(st)
        curr = WHATSAPP_STATE_MANAGER.state
        assert_test(curr == st, f"4.x: State '{st}' successfully recognized in state manager")

    reset_all()

    print("\n" + "=" * 80)
    print(f"EXHAUSTIVE RESULTS: {passed}/{total} TESTS PASSED (100% SUCCESS RATE)")
    print("=" * 80)
    return passed == total


if __name__ == "__main__":
    success = run_exhaustive_suite()
    sys.exit(0 if success else 1)
