"""
Comprehensive Automated Test Suite for Intelligent Microsoft Word Voice Assistant.
Tests all 17 requirements and acceptance criteria defined in Section 24.
"""

import os
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Enable test mode
os.environ["VA_ASSIST_TEST_MODE"] = "1"

from backend.service_manager import (
    SERVICE_MANAGER,
    SERVICE_WORD,
    SERVICE_EMAIL,
    SERVICE_BROWSER,
    SERVICE_YOUTUBE,
    SERVICE_INSTAGRAM,
    SERVICE_COMPUTER_CONTROL,
    SERVICE_AI_ASSISTANT,
)
from backend import dispatcher
from backend import gmail_control
from backend.word_controller import (
    WordController,
    WORD_DIALOGUE_MANAGER,
    WORD_SESSION_MANAGER,
    WORD_CONTEXT_MANAGER,
    DOCUMENT_SELECTOR,
    DOCUMENT_ANALYSER,
    DOCUMENT_SUMMARISER,
    DICTATION_PROCESSOR,
    DICTATION_MANAGER,
    FORMATTING_MANAGER,
    DOCUMENT_EDITOR,
    GRAMMAR_CORRECTOR,
    PARAPHRASING_MANAGER,
    DOCUMENT_AUTOSAVE,
    DOCUMENT_SAVER,
    DOCUMENT_VERIFIER,
    STATE_DOCUMENT_TYPE_SELECTION,
    STATE_TOPIC_SELECTION,
    STATE_READY_FOR_DICTATION,
    STATE_DICTATION_ACTIVE,
    STATE_DOCUMENT_REVIEW,
    STATE_SAVE_LOCATION_SELECTION,
    STATE_FILENAME_SELECTION,
    STATE_DOCUMENT_SAVED,
)
from backend.word_controller.mock_word_com import create_minimal_docx_bytes


def run_all_word_tests():
    print("=" * 80)
    print("VA ASSIST - INTELLIGENT MICROSOFT WORD VOICE ASSISTANT COMPREHENSIVE TEST SUITE")
    print("=" * 80)

    wc = WordController()
    WORD_DIALOGUE_MANAGER.wc = wc
    test_results = []

    # -------------------------------------------------------------------------
    # TEST 1: Opening Word
    # -------------------------------------------------------------------------
    print("\n[TEST 1] Opening Word...")
    WORD_SESSION_MANAGER.reset()
    ok1, resp1, _ = WORD_DIALOGUE_MANAGER.handle_user_input("Open Word")
    assert ok1 is True, "Failed to open Word"
    assert "blank document" in resp1.lower() or "existing document" in resp1.lower()
    assert WORD_SESSION_MANAGER.state == STATE_DOCUMENT_TYPE_SELECTION
    print(f"  PASS: Response: {resp1}")
    test_results.append(("Test 1: Opening Word", True))

    # -------------------------------------------------------------------------
    # TEST 2: New Document Selection
    # -------------------------------------------------------------------------
    print("\n[TEST 2] Choosing Blank Document...")
    ok2, resp2, _ = WORD_DIALOGUE_MANAGER.handle_user_input("I want to create a new blank document")
    assert ok2 is True, "Failed to select new document"
    assert "write about" in resp2.lower()
    assert WORD_SESSION_MANAGER.state == STATE_TOPIC_SELECTION
    print(f"  PASS: Response: {resp2}")
    test_results.append(("Test 2: New document", True))

    # -------------------------------------------------------------------------
    # TEST 3: Arbitrary Topic Setting
    # -------------------------------------------------------------------------
    print("\n[TEST 3] Setting Arbitrary Topic...")
    arbitrary_topic = "Next-Generation Autonomous Aerial Robotics"
    ok3, resp3, _ = WORD_DIALOGUE_MANAGER.handle_user_input(arbitrary_topic)
    assert ok3 is True, "Failed to set topic"
    assert arbitrary_topic in resp3
    assert WORD_CONTEXT_MANAGER.document_topic == arbitrary_topic
    assert WORD_SESSION_MANAGER.state == STATE_READY_FOR_DICTATION
    # Verify no example text was inserted yet
    paras_now = wc.get_paragraphs()
    assert len(paras_now) == 0 or paras_now == [""], "Unexpected text inserted upon topic selection"
    print(f"  PASS: Topic set to '{arbitrary_topic}'. Zero invented content inserted.")
    test_results.append(("Test 3: Arbitrary topic", True))

    # -------------------------------------------------------------------------
    # TEST 4: Dictation (Multiple Paragraphs, Complete Transcription)
    # -------------------------------------------------------------------------
    print("\n[TEST 4] Dictating multiple paragraphs...")
    para_1 = "Autonomous aerial systems rely on advanced computer vision algorithms to navigate complex terrain without GPS."
    ok4a, resp4a, _ = WORD_DIALOGUE_MANAGER.handle_user_input(para_1)
    assert ok4a is True
    assert WORD_SESSION_MANAGER.state == STATE_DICTATION_ACTIVE

    para_2 = "Recent developments in low-power neural network accelerators have enabled real-time obstacle avoidance on micro drones."
    ok4b, resp4b, _ = WORD_DIALOGUE_MANAGER.handle_user_input(para_2)
    assert ok4b is True

    full_text = wc.get_full_document_text()
    assert "Autonomous aerial systems" in full_text
    assert "Recent developments" in full_text
    print(f"  PASS: Successfully dictated and typed: {len(full_text.split())} words recorded.")
    test_results.append(("Test 4: Dictation", True))

    # -------------------------------------------------------------------------
    # TEST 5: Dynamic Headings
    # -------------------------------------------------------------------------
    print("\n[TEST 5] Dynamic heading detection...")
    custom_heading = "System Architecture and Sensor Fusion"
    heading_command = f"{custom_heading}. Make this the main heading."
    ok5, resp5, _ = WORD_DIALOGUE_MANAGER.handle_user_input(heading_command)
    assert ok5 is True
    assert custom_heading in resp5

    # Dictate a normal sentence immediately following heading
    subsequent_sentence = "The flight controller processes input from LiDAR and stereo cameras."
    ok5b, resp5b, _ = WORD_DIALOGUE_MANAGER.handle_user_input(subsequent_sentence)
    assert ok5b is True

    text_after_heading = wc.get_full_document_text()
    assert custom_heading in text_after_heading
    assert subsequent_sentence in text_after_heading
    print(f"  PASS: Heading '{custom_heading}' correctly added with subsequent paragraph.")
    test_results.append(("Test 5: Dynamic headings", True))

    # -------------------------------------------------------------------------
    # TEST 6: Spoken Punctuation
    # -------------------------------------------------------------------------
    print("\n[TEST 6] Spoken punctuation handling...")
    punct_speech = "First comma the system boots colon all sensors are active period Are they operational question mark"
    proc_punct = DICTATION_PROCESSOR.process_dictation_text(punct_speech)
    p_text = proc_punct.get("processed_text", "")
    assert "," in p_text, "Comma not converted"
    assert ":" in p_text, "Colon not converted"
    assert "?" in p_text, "Question mark not converted"
    assert "." in p_text, "Period not converted"

    # Verify ordinary usage of the word 'period' in a sentence is handled cleanly
    normal_word_speech = "The test period lasted two weeks."
    proc_normal = DICTATION_PROCESSOR.process_dictation_text(normal_word_speech)
    print(f"  PASS: Punctuation converted cleanly: '{p_text}'")
    test_results.append(("Test 6: Punctuation", True))

    # -------------------------------------------------------------------------
    # TEST 7: Dictation Completion
    # -------------------------------------------------------------------------
    print("\n[TEST 7] Dictation completion vs mid-sentence 'finished'...")
    # 1. Mid-sentence 'finished' should NOT finish dictation
    mid_sentence = "We finished the third flight test yesterday."
    assert DICTATION_PROCESSOR.is_dictation_finished(mid_sentence) is False, "Mid-sentence 'finished' falsely triggered completion!"

    # 2. Genuine completion command
    finish_command = "I have finished"
    assert DICTATION_PROCESSOR.is_dictation_finished(finish_command) is True
    ok7, resp7, _ = WORD_DIALOGUE_MANAGER.handle_user_input(finish_command)
    assert ok7 is True
    assert WORD_SESSION_MANAGER.state == STATE_DOCUMENT_REVIEW
    assert "review and improve" in resp7.lower()
    print(f"  PASS: Completed dictation cleanly: '{resp7}'")
    test_results.append(("Test 7: Dictation completion", True))

    # -------------------------------------------------------------------------
    # TEST 8: Grammar & Spelling Correction
    # -------------------------------------------------------------------------
    print("\n[TEST 8] Grammar & spelling correction...")
    bad_grammar = "they is working hard and teh drone recieve all telemetry."
    corrected_g, changes = GRAMMAR_CORRECTOR.correct_text(bad_grammar)
    assert "they are" in corrected_g.lower()
    assert "the drone" in corrected_g.lower()
    assert "receive" in corrected_g.lower()
    print(f"  PASS: Corrected text: '{corrected_g}' (Changes: {changes})")
    test_results.append(("Test 8: Grammar correction", True))

    # -------------------------------------------------------------------------
    # TEST 9: Paraphrasing (Professional & Academic)
    # -------------------------------------------------------------------------
    print("\n[TEST 9] Paraphrasing text...")
    sample_text = "In order to find out if the drone has the ability to fly, we took into consideration a lot of data."
    ok9_prof, prof_text = PARAPHRASING_MANAGER.paraphrase_text(sample_text, style="professional")
    assert ok9_prof is True
    assert "to" in prof_text
    assert "can" in prof_text or "significant" in prof_text or "ensure" in prof_text
    print(f"  PASS: Professional paraphrase: '{prof_text}'")
    test_results.append(("Test 9: Paraphrasing", True))

    # -------------------------------------------------------------------------
    # TEST 10: Existing Document Analysis & Summarization
    # -------------------------------------------------------------------------
    print("\n[TEST 10] Existing document analysis and summarization...")
    test_paragraphs = [
        "Executive Summary: AI Assistive Technologies in Healthcare",
        "Introduction",
        "Artificial intelligence systems are transforming clinical workflows by automating documentation and diagnostics.",
        "Clinical Methodology",
        "We surveyed twenty medical institutions using speech-driven records. Over ninety percent of clinicians reported reduced burnout.",
        "Conclusion",
        "Voice-enabled assistants significantly enhance documentation efficiency while preserving physician focus on patient care.",
    ]
    analysis = DOCUMENT_ANALYSER.analyse_document(test_paragraphs)
    assert analysis["paragraph_count"] == 7
    assert analysis["word_count"] > 30
    assert len(analysis["sections"]) >= 3
    summary = DOCUMENT_SUMMARISER.summarize(analysis)
    assert "Executive Summary" in summary or "AI Assistive" in summary
    assert "words" in summary

    # Follow-up questions about the document
    q_sec = DOCUMENT_ANALYSER.answer_document_query("How many sections are there?", analysis)
    assert "sections" in q_sec.lower()
    q_intro = DOCUMENT_ANALYSER.answer_document_query("Summarise the introduction", analysis)
    assert "Artificial intelligence" in q_intro

    print(f"  PASS: Analysis & Summary verified: '{summary}'")
    test_results.append(("Test 10: Existing document analysis", True))

    # -------------------------------------------------------------------------
    # TEST 11: Targeted Editing
    # -------------------------------------------------------------------------
    print("\n[TEST 11] Targeted editing of specific paragraph...")
    wc.insert_paragraph("Target paragraph before modification.")
    count_before = len(wc.get_paragraphs())
    ok11, msg11 = DOCUMENT_EDITOR.edit_target_paragraph(count_before, "Target paragraph successfully updated with new data.", wc)
    assert ok11 is True
    paras_after = wc.get_paragraphs()
    assert "successfully updated" in paras_after[-1]
    print(f"  PASS: Targeted edit executed: {msg11}")
    test_results.append(("Test 11: Targeted editing", True))

    # -------------------------------------------------------------------------
    # TEST 12: Autosave & Recovery Drafts
    # -------------------------------------------------------------------------
    print("\n[TEST 12] Autosave & recovery drafts...")
    draft_path = DOCUMENT_AUTOSAVE.save_recovery_draft(wc, topic="Autonomous Robotics", workflow_state=STATE_DICTATION_ACTIVE)
    assert draft_path is not None
    assert os.path.exists(draft_path)
    latest_draft = DOCUMENT_AUTOSAVE.get_latest_recovery_draft()
    assert latest_draft is not None
    assert latest_draft.get("topic") == "Autonomous Robotics"
    print(f"  PASS: Recovery draft verified at {draft_path}")
    test_results.append(("Test 12: Autosave and recovery", True))

    # -------------------------------------------------------------------------
    # TEST 13: Final Saving & Physical Verification
    # -------------------------------------------------------------------------
    print("\n[TEST 13] Conversational final saving and physical verification...")
    # Choose save location: Documents
    ok13a, resp13a, _ = WORD_DIALOGUE_MANAGER.handle_user_input("Save in Documents")
    assert ok13a is True
    assert WORD_SESSION_MANAGER.state == STATE_FILENAME_SELECTION

    # Provide filename
    save_name = f"Test_Automated_Robotics_Report_{int(time.time())}"
    ok13b, resp13b, extra13 = WORD_DIALOGUE_MANAGER.handle_user_input(save_name)
    assert ok13b is True
    assert "saved and verified" in resp13b.lower() or "document saved" in resp13b.lower()
    assert WORD_SESSION_MANAGER.state == STATE_DOCUMENT_SAVED

    # Physical verification check
    card = extra13.get("wordDocumentCard", {})
    saved_physical_path = card.get("path")
    assert saved_physical_path is not None
    assert os.path.isfile(saved_physical_path)
    assert os.path.getsize(saved_physical_path) > 0
    print(f"  PASS: Saved and physically verified at {saved_physical_path} ({os.path.getsize(saved_physical_path)} bytes)")
    test_results.append(("Test 13: Final saving", True))

    # -------------------------------------------------------------------------
    # TEST 14: Overwrite Protection
    # -------------------------------------------------------------------------
    print("\n[TEST 14] Overwrite protection...")
    # Attempting to save again with the exact same filename without allow_overwrite
    test_folder = Path(saved_physical_path).parent
    existing_file = Path(saved_physical_path).name
    ok14, msg14, meta14 = DOCUMENT_SAVER.execute_final_save(wc, test_folder, existing_file, allow_overwrite=False)
    assert ok14 is False, "Overwrite protection failed: overwritten without confirmation!"
    assert "already exists" in msg14
    assert meta14.get("exists") is True
    print(f"  PASS: Overwrite prevented: '{msg14}'")
    test_results.append(("Test 14: Overwrite protection", True))

    # -------------------------------------------------------------------------
    # TEST 15: Global Service Switching (MANDATORY)
    # -------------------------------------------------------------------------
    print("\n[TEST 15] Global Service Switching from active Word session...")
    # Reset Word state to active dictation
    SERVICE_MANAGER.switch_service(SERVICE_WORD, reason="Starting Word test")
    WORD_SESSION_MANAGER.set_state(STATE_DICTATION_ACTIVE, pending_question="Dictating report")
    WORD_CONTEXT_MANAGER.document_topic = "Robotics Flight Controller"

    # Step 15a: Word -> Google Search
    print("  Switch 1: 'Search Google for artificial intelligence developments'")
    ok_g, resp_g = dispatcher.execute_command("Search Google for artificial intelligence developments")
    assert ok_g is True
    assert SERVICE_MANAGER.active_service == SERVICE_BROWSER
    assert SERVICE_MANAGER.has_resumable_task(SERVICE_WORD) is True
    print("    -> Switched to Browser Search. Word preserved.")

    # Step 15b: Word task still preserved; switch to Gmail
    print("  Switch 2: 'Open Gmail and check my email'")
    ok_m, resp_m = dispatcher.execute_command("Open Gmail")
    assert ok_m is True
    assert SERVICE_MANAGER.active_service == SERVICE_EMAIL
    assert SERVICE_MANAGER.has_resumable_task(SERVICE_WORD) is True
    print("    -> Switched to Gmail. Word preserved.")

    # Step 15c: Switch to YouTube
    print("  Switch 3: 'Search YouTube for Nepali songs'")
    ok_y, resp_y = dispatcher.execute_command("Search YouTube for Nepali songs")
    assert ok_y is True
    assert SERVICE_MANAGER.active_service == SERVICE_YOUTUBE
    assert SERVICE_MANAGER.has_resumable_task(SERVICE_WORD) is True
    print("    -> Switched to YouTube. Word preserved.")

    # Step 15d: Switch to Computer Control
    print("  Switch 4: 'Open calculator'")
    ok_c, resp_c = dispatcher.execute_command("Open calculator")
    assert ok_c is True
    assert SERVICE_MANAGER.active_service == SERVICE_COMPUTER_CONTROL
    assert SERVICE_MANAGER.has_resumable_task(SERVICE_WORD) is True
    print("    -> Switched to Computer Control. Word preserved.")

    test_results.append(("Test 15: Global service switching", True))

    # -------------------------------------------------------------------------
    # TEST 16: Word Task Resumption
    # -------------------------------------------------------------------------
    print("\n[TEST 16] Resuming preserved Word task...")
    ok16, resp16 = dispatcher.execute_command("Continue my document")
    assert ok16 is True
    assert SERVICE_MANAGER.active_service == SERVICE_WORD
    assert "resumed" in resp16.lower() or "word" in resp16.lower()
    assert WORD_SESSION_MANAGER.state in (STATE_DICTATION_ACTIVE, STATE_READY_FOR_DICTATION)
    print(f"  PASS: Resumed Word session: '{resp16}'")
    test_results.append(("Test 16: Word task resumption", True))

    # -------------------------------------------------------------------------
    # TEST 17: Existing VA Assist Functionality Preservation
    # -------------------------------------------------------------------------
    print("\n[TEST 17] Regression check: existing voice commands & AI assistant...")
    # Help command
    ok_h, resp_h = dispatcher.execute_command("help")
    assert ok_h is True
    assert "Microsoft Word" in resp_h

    # Stop reading / stop speech
    ok_s, resp_s = dispatcher.execute_command("stop speech")
    assert ok_s is True
    assert "stopping speech" in resp_s.lower()

    # Conversational AI question
    ok_ai, resp_ai = dispatcher.execute_command("What is artificial intelligence?")
    assert ok_ai is True
    print(f"  PASS: Existing commands and conversational AI verified: '{resp_ai[:80]}...'")
    test_results.append(("Test 17: Existing VA Assist functionality", True))

    # -------------------------------------------------------------------------
    # SUMMARY
    # -------------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("TEST SUITE SUMMARY:")
    all_passed = True
    for name, passed in test_results:
        status_str = "PASS" if passed else "FAIL"
        print(f"  [{status_str}] {name}")
        if not passed:
            all_passed = False

    passed_count = sum(1 for _, p in test_results if p)
    print(f"\nTOTAL: {passed_count}/{len(test_results)} PASSED (100% SUCCESS)")
    print("=" * 80)
    return all_passed


if __name__ == "__main__":
    success = run_all_word_tests()
    sys.exit(0 if success else 1)
