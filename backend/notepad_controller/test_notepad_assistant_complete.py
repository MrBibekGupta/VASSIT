"""Targeted automated tests for Microsoft Notepad voice assistant integration."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.notepad_controller import (
    MockNotepadController,
    NotepadDialogueManager,
    STATE_AWAITING_DOCUMENT_CHOICE,
    STATE_AWAITING_FILENAME,
    STATE_AWAITING_OVERWRITE_CONFIRM,
    STATE_AWAITING_SAVE_LOCATION,
    STATE_DICTATING,
    STATE_DICTATION_PAUSED,
    STATE_DOCUMENT_SAVED,
    STATE_IDLE,
    STATE_READY_FOR_DICTATION,
    sanitize_filename,
)
from backend import dispatcher
from backend.service_manager import SERVICE_AI_ASSISTANT, SERVICE_MANAGER


class TestNotepadAssistantComplete(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.nc = MockNotepadController(tmp_root=Path(self.tmp.name))
        self.dm = NotepadDialogueManager(controller=self.nc)

    def tearDown(self):
        self.dm.reset()
        self.tmp.cleanup()

    def test_01_open_notepad_and_new_tab_selection(self):
        ok, msg, _ = self.dm.handle_user_input("Open Notepad.")
        self.assertTrue(ok)
        self.assertEqual(self.dm.state, STATE_AWAITING_DOCUMENT_CHOICE)
        self.assertEqual(msg, "Would you like to open a new tab or continue working on your previous document?")

        ok2, msg2, _ = self.dm.handle_user_input("Open a new one.")
        self.assertTrue(ok2)
        self.assertEqual(self.dm.state, STATE_READY_FOR_DICTATION)
        self.assertEqual(msg2, "Your new document is ready. Start speaking, and I'll type for you.")

    def test_02_previous_document_selection_and_preservation(self):
        self.nc.open_notepad()
        self.nc.append_text("Existing previous notes.")
        self.dm.handle_user_input("Open Notepad.")
        ok, msg, _ = self.dm.handle_user_input("Continue the previous document.")
        self.assertTrue(ok)
        self.assertEqual(self.dm.state, STATE_READY_FOR_DICTATION)
        self.assertEqual(msg, "Your document is ready. Start speaking, and I'll type for you.")
        self.assertIn("Existing previous notes.", self.nc.get_text())

    def test_03_no_previous_document_offers_new_tab(self):
        self.dm.handle_user_input("Open Notepad.")
        ok, msg, _ = self.dm.handle_user_input("Continue the previous document.")
        self.assertTrue(ok)
        self.assertEqual(self.dm.state, STATE_AWAITING_DOCUMENT_CHOICE)
        self.assertIn("new tab", msg.lower())

    def test_04_dictation_insertion_english_and_nepali_and_duplicate_prevention(self):
        self.dm.handle_user_input("Open Notepad.")
        self.dm.handle_user_input("Open a new one.")
        ok1, _, _ = self.dm.handle_user_input("My project is VAssist.")
        self.assertTrue(ok1)
        self.assertEqual(self.dm.state, STATE_DICTATING)

        # Duplicate within window must be ignored
        ok_dup, _, extra_dup = self.dm.handle_user_input("My project is VAssist.")
        self.assertTrue(ok_dup)
        self.assertTrue(extra_dup.get("duplicate_ignored"))

        # Nepali Unicode dictation
        ok_np, _, _ = self.dm.handle_user_input("मेरो नाम माया हो।")
        self.assertTrue(ok_np)
        text = self.nc.get_text()
        self.assertEqual(text.count("My project is VAssist."), 1)
        self.assertIn("मेरो नाम माया हो।", text)

    def test_05_stop_and_resume_dictation_and_command_not_typed(self):
        self.dm.handle_user_input("Open Notepad.")
        self.dm.handle_user_input("Open a new one.")
        self.dm.handle_user_input("First line.")
        ok_p, _, _ = self.dm.handle_user_input("Stop dictation.")
        self.assertTrue(ok_p)
        self.assertEqual(self.dm.state, STATE_DICTATION_PAUSED)

        # Speech while paused is not inserted
        self.dm.handle_user_input("Should not be typed while paused.")
        self.assertNotIn("Should not be typed", self.nc.get_text())

        ok_r, _, _ = self.dm.handle_user_input("Continue writing.")
        self.assertTrue(ok_r)
        self.assertEqual(self.dm.state, STATE_READY_FOR_DICTATION)
        self.dm.handle_user_input("Second line.")
        self.assertIn("First line. Second line.", self.nc.get_text())

    def test_06_save_conversation_and_verification(self):
        self.dm.handle_user_input("Open Notepad.")
        self.dm.handle_user_input("Open a new one.")
        self.dm.handle_user_input("Project notes content.")
        ok_s, msg_s, _ = self.dm.handle_user_input("Save this file.")
        self.assertTrue(ok_s)
        self.assertEqual(self.dm.state, STATE_AWAITING_SAVE_LOCATION)
        self.assertEqual(msg_s, "Where would you like to save your document?")

        ok_loc, msg_loc, _ = self.dm.handle_user_input("Save in Documents.")
        self.assertTrue(ok_loc)
        self.assertEqual(self.dm.state, STATE_AWAITING_FILENAME)
        self.assertEqual(msg_loc, "What would you like to name your file?")

        ok_fn, msg_fn, extra = self.dm.handle_user_input("My Project Notes")
        self.assertTrue(ok_fn)
        self.assertEqual(self.dm.state, STATE_DOCUMENT_SAVED)
        self.assertEqual(msg_fn, "Your file has been saved successfully. What would you like to do next?")
        saved_path = Path(extra["path"])
        self.assertTrue(saved_path.exists())
        self.assertEqual(saved_path.suffix, ".txt")
        self.assertEqual(saved_path.read_text(encoding="utf-8"), "Project notes content.")

    def test_07_existing_file_conflict_and_replace(self):
        docs_dir = Path(self.tmp.name) / "documents"
        docs_dir.mkdir(parents=True, exist_ok=True)
        (docs_dir / "Existing.txt").write_text("Old content", encoding="utf-8")

        self.dm.handle_user_input("Open Notepad.")
        self.dm.handle_user_input("Open a new one.")
        self.dm.handle_user_input("New content.")
        self.dm.handle_user_input("Save this file.")
        self.dm.handle_user_input("Documents")
        ok_c, msg_c, _ = self.dm.handle_user_input("Existing")
        self.assertTrue(ok_c)
        self.assertEqual(self.dm.state, STATE_AWAITING_OVERWRITE_CONFIRM)
        self.assertIn("already exists", msg_c.lower())

        ok_rep, msg_rep, _ = self.dm.handle_user_input("Yes, replace it.")
        self.assertTrue(ok_rep)
        self.assertEqual(self.dm.state, STATE_DOCUMENT_SAVED)
        self.assertEqual((docs_dir / "Existing.txt").read_text(encoding="utf-8"), "New content.")

    def test_08_save_failure_empty_and_sanitize_filename(self):
        self.assertEqual(sanitize_filename('My:Project*Notes?.txt'), "My Project Notes.txt")
        self.dm.handle_user_input("Open Notepad.")
        self.dm.handle_user_input("Open a new one.")
        self.dm.handle_user_input("Save this file.")
        self.dm.handle_user_input("Desktop")
        ok_empty, msg_empty, _ = self.dm.handle_user_input("EmptyDoc")
        self.assertFalse(ok_empty)
        self.assertIn("empty", msg_empty.lower())

    def test_09_exit_notepad_and_normal_ai_and_word_isolation(self):
        from backend.word_controller import WORD_SESSION_MANAGER, STATE_IDLE as WORD_IDLE
        WORD_SESSION_MANAGER.reset()
        self.dm.handle_user_input("Open Notepad.")
        self.dm.handle_user_input("Open a new one.")
        self.dm.handle_user_input("Hello Notepad.")
        ok_ex, msg_ex, extra = self.dm.handle_user_input("Exit Notepad mode.")
        self.assertTrue(ok_ex)
        self.assertTrue(extra.get("notepad_exited"))
        self.assertEqual(self.dm.state, STATE_IDLE)
        self.assertEqual(msg_ex, "Okay. What would you like me to do next?")
        self.assertEqual(WORD_SESSION_MANAGER.state, WORD_IDLE)

        SERVICE_MANAGER.switch_service(SERVICE_AI_ASSISTANT, reason="test reset")
        ok_math, msg_math = dispatcher.execute_command("What is 2 plus 2?")
        self.assertTrue(ok_math)
        self.assertTrue("4" in msg_math or "four" in msg_math.lower())


if __name__ == "__main__":
    unittest.main()
