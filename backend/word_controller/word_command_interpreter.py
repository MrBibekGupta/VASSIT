"""
Word Command Interpreter for Microsoft Word Assistant.
Interprets natural language utterances within the Microsoft Word context,
distinguishing dictation content, formatting commands, review requests,
editing directives, save instructions, and service switches.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class WordCommandInterpreter:
    """Classifies user instructions and determines intent within Word workflow."""

    def interpret(self, raw_command: str, current_state: str) -> Dict[str, Any]:
        """
        Produce a structured intent descriptor for user input:
        {
            "intent": str,
            "params": dict,
            "is_explicit_command": bool,
            "is_dictation_content": bool,
            "raw_text": str,
        }
        """
        clean = str(raw_command or "").strip()
        lower = clean.lower()

        # -----------------------------------------------------------------
        # 1. Opening, Closing & Dictation Mode Variations
        # -----------------------------------------------------------------
        if any(lower == p for p in (
            "close word", "close microsoft word", "close ms word",
            "exit word", "exit microsoft word", "quit word", "quit microsoft word",
        )):
            return {"intent": "close_word", "params": {}, "is_explicit_command": True, "raw_text": clean}

        if any(p in lower for p in ("polished mode", "professional dictation mode", "enable polished dictation", "polish dictation")):
            return {"intent": "set_dictation_mode", "params": {"mode": "polished"}, "is_explicit_command": True, "raw_text": clean}

        if any(p in lower for p in ("verbatim mode", "exact dictation mode", "disable polished dictation")):
            return {"intent": "set_dictation_mode", "params": {"mode": "verbatim"}, "is_explicit_command": True, "raw_text": clean}

        if any(lower == p or lower.startswith(p) for p in (
            "open word", "launch word", "open microsoft word", "start microsoft word",
            "start word", "start ms word", "open ms word", "launch microsoft word", "launch ms word",
            "open a new word document", "open new word document", "open a word document",
            "create new word document", "create a new word document",
            "i want to write something", "let's create a document", "let us create a document",
            "i need to work on my report", "open my writing application",
            "वर्ड खोल्नुहोस्", "माइक्रोसफ्ट वर्ड खोल्नुहोस्", "डकुमेन्ट खोल्नुहोस्"
        )):
            return {"intent": "open_word", "params": {}, "is_explicit_command": True, "raw_text": clean}

        # Document choice: New vs Existing
        if any(w in lower for w in ("new document", "blank document", "create new", "new blank", "fresh document", "नयाँ डकुमेन्ट")):
            return {"intent": "choose_new_document", "params": {}, "is_explicit_command": True, "raw_text": clean}

        if any(w in lower for w in ("existing document", "open existing", "open previous", "open an existing", "पुरानो डकुमेन्ट", "फाइल खोल्नुहोस्")):
            return {"intent": "choose_existing_document", "params": {}, "is_explicit_command": True, "raw_text": clean}

        # -----------------------------------------------------------------
        # 2. Saving Instructions
        # -----------------------------------------------------------------
        if any(p in lower for p in (
            "exit word mode", "stop working in word", "i don't want to work in word anymore",
            "i dont want to work in word anymore", "leave word mode",
        )):
            return {"intent": "exit_word_mode", "params": {}, "is_explicit_command": True, "raw_text": clean}

        m_save_loc = re.match(r"^save(?:\s+(?:the\s+|it\s+)?(?:document|file))?(?:\s+(?:in|to|into|on))?\s+(?:my\s+)?(desktop|documents|downloads)$", lower)
        if m_save_loc:
            return {"intent": "save_to_location", "params": {"folder": m_save_loc.group(1)}, "is_explicit_command": True, "raw_text": clean}

        m_save_as_loc = re.match(
            r"^save(?:\s+(?:it|the\s+document|the\s+file|document|file))?\s+(?:as|with\s+name)\s+(.+?)\s+(?:on|in|to|into)\s+(?:my\s+)?(desktop|documents|downloads)$",
            lower,
        )
        if m_save_as_loc:
            return {
                "intent": "save_as",
                "params": {"filename": m_save_as_loc.group(1).strip(), "folder": m_save_as_loc.group(2).strip()},
                "is_explicit_command": True,
                "raw_text": clean,
            }

        m_save_as = re.match(r"^(?:save\s+(?:(?:it|the\s+document|the\s+file|document|file)\s+)?as|save\s+with\s+name)\s+(.+)$", lower)
        if m_save_as:
            return {"intent": "save_as", "params": {"filename": m_save_as.group(1).strip()}, "is_explicit_command": True, "raw_text": clean}

        if any(lower == p or lower.startswith(p + " ") for p in ("save document", "save my file", "save word file", "save this document", "save", "डकुमेन्ट सेभ गर्नुहोस्", "सेभ गर")):
            return {"intent": "save_document", "params": {}, "is_explicit_command": True, "raw_text": clean}

        # -----------------------------------------------------------------
        # 3. Reading / Text Aloud Instructions
        # -----------------------------------------------------------------
        if any(lower == p or lower.startswith(p) for p in (
            "read document", "read document aloud", "read my document", "read this word document",
            "what is written in my document", "read out document content", "read the document to me",
            "डकुमेन्ट पढेर सुनाउनुहोस्"
        )):
            return {"intent": "read_document", "params": {}, "is_explicit_command": True, "raw_text": clean}

        # -----------------------------------------------------------------
        # 4. Review & Grammar Improvements
        # -----------------------------------------------------------------
        if any(w in lower for w in ("review document", "review my document", "improve document", "check grammar", "correct grammar", "correct spelling", "fix grammar", "proofread")):
            return {"intent": "review_and_improve", "params": {}, "is_explicit_command": True, "raw_text": clean}

        if any(w in lower for w in ("academic style", "make it academic", "academic writing", "rewrite academically")):
            return {"intent": "paraphrase", "params": {"style": "academic"}, "is_explicit_command": True, "raw_text": clean}

        if any(w in lower for w in ("professional style", "make it professional", "professional tone", "rewrite professionally")):
            return {"intent": "paraphrase", "params": {"style": "professional"}, "is_explicit_command": True, "raw_text": clean}

        if any(w in lower for w in ("paraphrase", "rephrase", "rewrite this", "rewrite paragraph")):
            return {"intent": "paraphrase", "params": {"style": "clarity"}, "is_explicit_command": True, "raw_text": clean}

        # -----------------------------------------------------------------
        # 5. Dictation Completion Phrases
        # -----------------------------------------------------------------
        if any(lower == p for p in (
            "i have finished", "i am finished", "i'm finished", "i finished",
            "i have done", "i'm done", "i am done", "that's all", "that is all",
            "finish dictation", "stop dictation", "completed writing", "done",
            "डकुमेन्ट सकियो", "सकियो"
        )):
            return {"intent": "finish_dictation", "params": {}, "is_explicit_command": True, "raw_text": clean}

        # -----------------------------------------------------------------
        # 6. Formatting Instructions
        # -----------------------------------------------------------------
        if any(fmt in lower for fmt in (
            "make it bold", "bold text", "bold selection", "toggle bold",
            "make it italic", "italic text", "italic selection", "toggle italic",
            "underline text", "underline selection", "toggle underline",
            "make it a heading", "make this a heading", "heading style", "apply heading",
            "add bullet points", "bulleted list", "insert bullets", "apply bullets",
            "clear formatting", "remove formatting"
        )):
            return {"intent": "apply_formatting", "params": {"format": clean}, "is_explicit_command": True, "raw_text": clean}

        # -----------------------------------------------------------------
        # 7. Document Analysis & Structural Questions
        # -----------------------------------------------------------------
        if any(w in lower for w in (
            "what is this document about", "summarise the introduction", "summarize the introduction",
            "read the conclusion", "how many sections are there", "how many words", "what does the second section explain",
            "summarise document", "summarize document"
        )):
            return {"intent": "document_analysis_query", "params": {"query": clean}, "is_explicit_command": True, "raw_text": clean}

        # -----------------------------------------------------------------
        # 8. State-Dependent Workflow Input
        # -----------------------------------------------------------------
        # Default: content being dictated or workflow answer
        return {
            "intent": "workflow_turn",
            "params": {},
            "is_explicit_command": False,
            "is_dictation_content": True,
            "raw_text": clean,
        }


WORD_COMMAND_INTERPRETER = WordCommandInterpreter()
