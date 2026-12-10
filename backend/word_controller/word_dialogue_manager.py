"""
Word Dialogue Manager for Microsoft Word Assistant.
Orchestrates turn-by-turn conversational interaction for document creation,
existing document selection, topic setting, dictation, review, editing, and saving.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .dictation_manager import DICTATION_MANAGER
from .dictation_processor import DICTATION_PROCESSOR
from .document_analyser import DOCUMENT_ANALYSER
from .document_autosave import DOCUMENT_AUTOSAVE
from .document_editor import DOCUMENT_EDITOR
from .document_saver import DOCUMENT_SAVER
from .document_selector import DOCUMENT_SELECTOR
from .document_summariser import DOCUMENT_SUMMARISER
from .formatting_manager import FORMATTING_MANAGER
from .grammar_corrector import GRAMMAR_CORRECTOR
from .paraphrasing_manager import PARAPHRASING_MANAGER
from .word_command_interpreter import WORD_COMMAND_INTERPRETER
from .word_config import (
    DESKTOP_DIR,
    DOCUMENTS_DIR,
    DOWNLOADS_DIR,
    SERVICE_WORD,
)
from .word_context_manager import WORD_CONTEXT_MANAGER
from .word_controller import WordController
from .word_response_manager import WORD_RESPONSE_MANAGER
from .word_session_manager import (
    STATE_DICTATION_ACTIVE,
    STATE_DICTATION_FINISHED,
    STATE_DOCUMENT_ANALYSIS,
    STATE_DOCUMENT_REVIEW,
    STATE_DOCUMENT_SAVED,
    STATE_DOCUMENT_TYPE_SELECTION,
    STATE_EDITING_INSTRUCTIONS,
    STATE_EXISTING_DOCUMENT_SELECTION,
    STATE_FILENAME_SELECTION,
    STATE_IDLE,
    STATE_READY_FOR_DICTATION,
    STATE_SAVE_CONFIRMATION,
    STATE_SAVE_LOCATION_SELECTION,
    STATE_TOPIC_SELECTION,
    WORD_SESSION_MANAGER,
)

logger = logging.getLogger(__name__)


class WordDialogueManager:
    """Handles multi-turn conversational interactions for Microsoft Word."""

    def __init__(self, controller: Optional[WordController] = None):
        self.wc = controller or WordController()
        self.session = WORD_SESSION_MANAGER
        self.context = WORD_CONTEXT_MANAGER

    def handle_user_input(
        self,
        raw_input: str,
        broadcast_fn: Optional[Any] = None,
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Process user speech within the Word assistant context.
        Returns:
            (success: bool, spoken_response: str, extra_data: dict)
        """
        clean_input = str(raw_input or "").strip()
        lower_input = clean_input.lower()
        current_state = self.session.state

        # Interpret intent
        interpreted = WORD_COMMAND_INTERPRETER.interpret(clean_input, current_state)
        intent = interpreted.get("intent")

        # ---------------------------------------------------------------------
        # 0. Close Word / Switch Dictation Mode
        # ---------------------------------------------------------------------
        if intent == "close_word":
            try:
                self.wc.close_document(save_changes=False)
                if getattr(self.wc, "app", None) is not None and hasattr(self.wc.app, "Quit"):
                    try:
                        self.wc.app.Quit(SaveChanges=False)
                    except Exception:
                        pass
                    self.wc.app = None
            except Exception as e:
                logger.warning(f"Error closing Microsoft Word: {e}")
            self.session.reset()
            still_open = getattr(self.wc, "document", None) is not None
            if still_open:
                return False, "Attempted to close Microsoft Word, but the document reference is still open.", {}
            return True, "Microsoft Word is closed.", {"word_closed": True}

        if intent == "exit_word_mode":
            self.session.reset()
            return True, "Okay. Tell me what you want to do next.", {"word_exited": True}

        if intent == "set_dictation_mode":
            mode = interpreted.get("params", {}).get("mode", "verbatim")
            setattr(self.context, "dictation_mode", mode)
            if mode == "polished":
                return True, "Polished dictation mode enabled. Spoken English will be refined while preserving your meaning.", {}
            return True, "Verbatim dictation mode enabled. Dictated text will be written exactly as spoken.", {}

        # ---------------------------------------------------------------------
        # 1. Opening Word / Launch Request
        # ---------------------------------------------------------------------
        if intent == "open_word" or current_state == STATE_IDLE:
            self.session.reset()
            wants_new = any(w in lower_input for w in ("new", "create", "blank"))
            try:
                if wants_new:
                    self.wc.open_new_document()
                else:
                    self.wc.ensure_document()
                ok_vis, vis_info = self.wc.verify_visible()
                if not ok_vis:
                    return False, f"Microsoft Word launched, but its desktop window could not be verified as visible ({vis_info.get('error', 'hidden/minimized')}).", {}
            except Exception as e:
                logger.error(f"Failed to open Microsoft Word: {e}")
                return False, f"Could not open Microsoft Word visibly: {e}", {}

            self.session.set_state(
                STATE_DOCUMENT_TYPE_SELECTION,
                pending_question="Would you like to create a new blank document or continue working on an existing document?",
            )
            resp = "Microsoft Word is open. Would you like to create a new blank document or continue working on an existing document?"
            return True, resp, {}

        # ---------------------------------------------------------------------
        # 2. Document Type Selection (New vs Existing)
        # ---------------------------------------------------------------------
        if current_state == STATE_DOCUMENT_TYPE_SELECTION:
            if intent == "choose_new_document" or any(w in lower_input for w in ("new", "blank", "create", "fresh")):
                self.context.is_new_document = True
                self.session.set_state(
                    STATE_TOPIC_SELECTION,
                    pending_question="What would you like to write about today?",
                )
                return True, "I've prepared a new blank document. What would you like to write about today?", {}

            if intent == "choose_existing_document" or any(w in lower_input for w in ("existing", "open", "previous", "old", "file")):
                self.context.is_new_document = False
                recent = DOCUMENT_SELECTOR.list_recent_documents(limit=4)
                if not recent:
                    self.session.set_state(
                        STATE_TOPIC_SELECTION,
                        pending_question="What would you like to write about today?",
                    )
                    return True, "I couldn't find any recent Word documents. Let's create a new blank document. What would you like to write about today?", {}

                self.session.pending_candidates = recent
                file_names = ", ".join(f["name"] for f in recent[:3])
                self.session.set_state(
                    STATE_EXISTING_DOCUMENT_SELECTION,
                    pending_question=f"Which document would you like to open? Available files include: {file_names}",
                )
                extra = WORD_RESPONSE_MANAGER.format_candidates_payload(recent, clean_input)
                return True, f"Which document would you like to open? For example: {file_names}.", extra

            # If user directly provided a topic or filename instead of saying new/existing
            if len(clean_input.split()) > 1:
                # Treat as topic for new document
                self.context.set_topic(clean_input)
                self.context.is_new_document = True
                self.session.set_state(
                    STATE_READY_FOR_DICTATION,
                    pending_question="Please start dictating whenever you're ready.",
                )
                return True, f"The document topic is set to '{clean_input}'. Please start dictating whenever you're ready.", {}

            return True, "Please let me know if you want to create a new blank document or open an existing document.", {}

        # ---------------------------------------------------------------------
        # 3. Existing Document Selection
        # ---------------------------------------------------------------------
        if current_state == STATE_EXISTING_DOCUMENT_SELECTION:
            match_res = DOCUMENT_SELECTOR.match_document(clean_input)
            status = match_res.get("status")

            if status in ("exact_match", "best_match"):
                file_path = match_res["matched_path"]
                try:
                    resolved = self.wc.open_existing_document(file_path)
                    self.context.active_file_path = resolved
                    self.context.is_new_document = False

                    # Extract and analyze content
                    paras = self.wc.get_paragraphs()
                    tables = self.wc.get_tables_data()
                    analysis = DOCUMENT_ANALYSER.analyse_document(paras, tables, resolved)
                    self.context.update_from_analysis(analysis)

                    summary = DOCUMENT_SUMMARISER.summarize(analysis)
                    self.session.set_state(
                        STATE_READY_FOR_DICTATION,
                        pending_question="What would you like to add, change, or improve?",
                    )
                    extra = WORD_RESPONSE_MANAGER.format_document_summary_payload(analysis, summary)
                    return True, f"Opened {match_res['matched_name']}. {summary} What would you like to add, change, or improve?", extra

                except Exception as e:
                    logger.error(f"Error opening existing document: {e}")
                    return False, f"Could not open {match_res.get('matched_name')}: {e}", {}

            if status == "ambiguous":
                candidates = match_res.get("candidates", [])
                c_names = ", ".join(c["name"] for c in candidates[:3])
                self.session.pending_candidates = candidates
                extra = WORD_RESPONSE_MANAGER.format_candidates_payload(candidates, clean_input)
                return True, f"I found multiple matching documents: {c_names}. Which one would you like to open?", extra

            # Not found
            recent = match_res.get("candidates", [])
            r_names = ", ".join(c["name"] for c in recent[:3]) if recent else "None"
            return True, f"I couldn't find a document matching '{clean_input}'. Would you like to open one of these: {r_names}, or create a new blank document?", {}

        # ---------------------------------------------------------------------
        # 4. Topic Selection for New Document
        # ---------------------------------------------------------------------
        if current_state == STATE_TOPIC_SELECTION:
            self.context.set_topic(clean_input)
            self.session.set_state(
                STATE_READY_FOR_DICTATION,
                pending_question="Please start dictating whenever you're ready.",
            )
            return True, f"The topic is set to '{clean_input}'. Please start dictating whenever you're ready.", {}

        # ---------------------------------------------------------------------
        # 5. Document Analysis & Structural Query (e.g. "What is this document about?")
        # ---------------------------------------------------------------------
        if intent == "document_analysis_query":
            paras = self.wc.get_paragraphs()
            tables = self.wc.get_tables_data()
            analysis = DOCUMENT_ANALYSER.analyse_document(paras, tables, self.context.active_file_path)
            ans = DOCUMENT_ANALYSER.answer_document_query(clean_input, analysis)
            return True, ans, {}

        # ---------------------------------------------------------------------
        # 6. Explicit Save Command (e.g. "Save document", "Save as [Name]", "Save in Documents")
        # ---------------------------------------------------------------------
        if intent == "save_to_location":
            folder_name = interpreted.get("params", {}).get("folder", "documents")
            folder = DOCUMENT_SAVER.resolve_destination_folder(folder_name)
            self.session.pending_save_folder = folder
            self.session.set_state(
                STATE_FILENAME_SELECTION,
                pending_question="What filename would you like to use for your document?",
            )
            return True, f"Selected {folder.name}. What filename would you like to use for your document?", {}

        if intent == "save_as":
            filename = interpreted.get("params", {}).get("filename", "")
            folder_name = interpreted.get("params", {}).get("folder", "")
            self.session.pending_save_filename = filename
            if folder_name:
                folder = DOCUMENT_SAVER.resolve_destination_folder(folder_name)
                self.session.pending_save_folder = folder
                return self._finalize_save(folder, filename)
            self.session.set_state(
                STATE_SAVE_LOCATION_SELECTION,
                pending_question="Where would you like to save it? You can choose Desktop, Documents, or Downloads.",
            )
            return True, f"Filename set to '{filename}'. Where would you like to save it? Desktop, Documents, or Downloads?", {}

        if intent == "save_document":
            self.session.set_state(
                STATE_SAVE_LOCATION_SELECTION,
                pending_question="Where would you like to save your document? Desktop, Documents, or Downloads?",
            )
            return True, "Where would you like to save your document? You can choose Desktop, Documents, or Downloads.", {}

        # ---------------------------------------------------------------------
        # 7. Explicit Read Aloud Command
        # ---------------------------------------------------------------------
        if intent == "read_document":
            content = self.wc.read_document_content(max_paragraphs=5)
            return True, f"Document content: {content}", {}

        # ---------------------------------------------------------------------
        # 8. Formatting Command (e.g. "Make it bold", "Heading 1")
        # ---------------------------------------------------------------------
        if intent == "apply_formatting":
            fmt = interpreted.get("params", {}).get("format", clean_input)
            res = FORMATTING_MANAGER.apply_spoken_formatting(fmt, self.wc)
            return True, res, {}

        # ---------------------------------------------------------------------
        # 9. Review and Grammar Correction
        # ---------------------------------------------------------------------
        if intent == "review_and_improve":
            full_text = self.wc.get_full_document_text()
            if not full_text:
                return True, "The document is currently empty.", {}

            corrected_text, changes = GRAMMAR_CORRECTOR.correct_text(full_text)
            if changes:
                # Update document with corrected text
                self.wc.document.Content.Text = corrected_text
                DOCUMENT_AUTOSAVE.mark_dirty()
                ch_summary = "; ".join(changes[:3])
                return True, f"Reviewed and improved the document: {ch_summary}. Would you like to save the file now?", {}
            else:
                return True, "The document grammar and spelling look clean. Would you like to save the file now?", {}

        # ---------------------------------------------------------------------
        # 10. Paraphrasing Command (e.g. "make it professional", "academic style")
        # ---------------------------------------------------------------------
        if intent == "paraphrase":
            style = interpreted.get("params", {}).get("style", "professional")
            paras = self.wc.get_paragraphs()
            if not paras:
                return True, "The document is currently empty.", {}

            target_idx = len(paras)  # Default to last paragraph
            target_text = paras[-1]
            ok, rewritten = PARAPHRASING_MANAGER.paraphrase_text(target_text, style=style)
            if ok:
                self.wc.replace_paragraph(target_idx, rewritten)
                DOCUMENT_AUTOSAVE.mark_dirty()
                return True, f"Rewritten in {style} tone: '{rewritten}'. Would you like to keep this change?", {}
            return False, "Could not paraphrase the text.", {}

        # ---------------------------------------------------------------------
        # 11. Dictation Finish Command
        # ---------------------------------------------------------------------
        if intent == "finish_dictation" or (current_state in (STATE_DICTATION_ACTIVE, STATE_READY_FOR_DICTATION) and DICTATION_PROCESSOR.is_dictation_finished(clean_input)):
            self.session.set_state(
                STATE_DOCUMENT_REVIEW,
                pending_question="You have finished dictating. Would you like me to review and improve your document before saving?",
            )
            # Autosave draft
            DOCUMENT_AUTOSAVE.save_recovery_draft(self.wc, topic=self.context.document_topic or "", workflow_state=self.session.state)
            return True, "You have finished dictating. Would you like me to review and improve your document before saving?", {}

        # ---------------------------------------------------------------------
        # 12. Review State Flow
        # ---------------------------------------------------------------------
        if current_state == STATE_DOCUMENT_REVIEW:
            if any(w in lower_input for w in ("yes", "review", "improve", "check", "correct", "sure", "please")):
                full_text = self.wc.get_full_document_text()
                corrected, changes = GRAMMAR_CORRECTOR.correct_text(full_text)
                if changes:
                    self.wc.document.Content.Text = corrected
                    DOCUMENT_AUTOSAVE.mark_dirty()
                self.session.set_state(
                    STATE_SAVE_LOCATION_SELECTION,
                    pending_question="Where would you like to save the document? Desktop, Documents, or Downloads?",
                )
                ch_msg = f"Applied improvements: {'; '.join(changes[:2])}." if changes else "The text looks great."
                return True, f"{ch_msg} Where would you like to save the document? Desktop, Documents, or Downloads?", {}

            if any(w in lower_input for w in ("no", "save", "don't review", "skip", "just save")):
                self.session.set_state(
                    STATE_SAVE_LOCATION_SELECTION,
                    pending_question="Where would you like to save the document? Desktop, Documents, or Downloads?",
                )
                return True, "Where would you like to save the document? You can choose Desktop, Documents, or Downloads.", {}

        # ---------------------------------------------------------------------
        # 13. Save Location Selection Flow
        # ---------------------------------------------------------------------
        if current_state == STATE_SAVE_LOCATION_SELECTION:
            folder = DOCUMENT_SAVER.resolve_destination_folder(clean_input)
            self.session.pending_save_folder = folder

            if self.session.pending_save_filename:
                # Filename already known
                return self._finalize_save(folder, self.session.pending_save_filename)

            self.session.set_state(
                STATE_FILENAME_SELECTION,
                pending_question="What filename would you like to use for your document?",
            )
            return True, f"Selected {folder.name}. What filename would you like to use for your document?", {}

        # ---------------------------------------------------------------------
        # 14. Save Filename Selection Flow
        # ---------------------------------------------------------------------
        if current_state == STATE_FILENAME_SELECTION:
            folder = self.session.pending_save_folder or DOCUMENTS_DIR
            filename = clean_input
            return self._finalize_save(folder, filename)

        if current_state == STATE_DOCUMENT_SAVED:
            if any(w in lower_input for w in ("no", "nope", "no thanks", "finished", "exit", "stop working", "don't want to work", "dont want to work")):
                self.session.reset()
                return True, "Okay. Tell me what you want to do next.", {"word_exited": True}
            if any(w in lower_input for w in ("yes", "yeah", "yep", "sure", "continue", "keep working")):
                self.session.set_state(
                    STATE_READY_FOR_DICTATION,
                    pending_question="What would you like to do next in your Word document?",
                )
                return True, "Okay, continuing in your existing Word document. What would you like to do next?", {}
            return True, "Your document is saved. Do you want to work in Word anymore? Say 'yes' to continue or 'no' to exit Word mode.", {}

        # ---------------------------------------------------------------------
        # 15. Active Dictation & Content Typing (Default)
        # ---------------------------------------------------------------------
        if current_state in (STATE_READY_FOR_DICTATION, STATE_DICTATION_ACTIVE):
            self.session.set_state(STATE_DICTATION_ACTIVE)
            dictated_text = clean_input
            if getattr(self.context, "dictation_mode", "verbatim") == "polished" and not DICTATION_PROCESSOR.is_dictation_finished(clean_input):
                try:
                    polished, _ = GRAMMAR_CORRECTOR.correct_text(clean_input)
                    if polished and polished.strip():
                        dictated_text = polished.strip()
                except Exception:
                    pass
            status, msg = DICTATION_MANAGER.handle_dictation_turn(dictated_text, self.wc)

            if status == "finished":
                self.session.set_state(
                    STATE_DOCUMENT_REVIEW,
                    pending_question="You have finished dictating. Would you like me to review and improve your document before saving?",
                )
                DOCUMENT_AUTOSAVE.save_recovery_draft(self.wc, topic=self.context.document_topic or "", workflow_state=self.session.state)
                return True, "You have finished dictating. Would you like me to review and improve your document before saving?", {}

            # Mark dirty for autosave
            DOCUMENT_AUTOSAVE.mark_dirty()

            # Record turn in context
            self.context.record_dictation_turn(clean_input, is_heading=(status == "heading"))

            return True, msg, {}

        # Fallback turn
        return True, "Microsoft Word is active. You can dictate text, apply formatting, or ask me to save.", {}

    def _finalize_save(self, folder: Path, filename: str, allow_overwrite: bool = False) -> Tuple[bool, str, Dict[str, Any]]:
        """Complete the final save and verification."""
        ok, msg, meta = DOCUMENT_SAVER.execute_final_save(
            wc=self.wc,
            folder=folder,
            filename=filename,
            allow_overwrite=allow_overwrite,
        )
        if ok:
            self.session.set_state(
                STATE_DOCUMENT_SAVED,
                pending_question="Your document has been saved successfully. Do you want to work in Word anymore?",
            )
            DOCUMENT_AUTOSAVE.mark_clean()
            extra = WORD_RESPONSE_MANAGER.format_saved_file_payload(
                filename=meta.get("filename", filename),
                path=meta.get("file_path", str(folder / filename)),
                size_bytes=meta.get("size_bytes", 0),
            )
            full_msg = f"{msg} Your document has been saved successfully. Do you want to work in Word anymore?"
            return True, full_msg, extra
        else:
            return False, msg, meta


WORD_DIALOGUE_MANAGER = WordDialogueManager()
