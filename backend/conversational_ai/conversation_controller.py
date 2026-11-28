"""
Conversation Controller for VA Assist Conversational AI.

Routes conversational questions to the configured AI provider, optionally
retrieves background evidence, preserves conversation memory, and formats
search cards for the existing frontend.

Explicit computer/browser operations remain the responsibility of the existing
browser command router; this controller handles conversational requests.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Tuple

from .conversation_memory import CONVERSATION_MEMORY
from .intent_classifier import (
    CORE_INTENT_CLASSIFIER,
    TYPE_A_CONVERSATION,
    TYPE_B_BACKGROUND_SEARCH,
    TYPE_C_EXPLICIT_OPERATION,
)
from .ai_provider import AI_MANAGER
from .dataset_retriever import DATASET_RETRIEVER
from .response_formatter import RESPONSE_FORMATTER
from backend.information_retrieval.search_orchestrator import SEARCH_ORCHESTRATOR
from backend.information_retrieval.search_provider import SearchResult

logger = logging.getLogger(__name__)

EMPTY_INPUT_MESSAGE = "I didn't hear or receive anything. How can I help you?"
AI_FAILURE_MESSAGE = (
    "Conversational AI is currently unavailable, but all voice commands, "
    "web searches, and browser operations remain fully functional."
)


class ConversationController:
    """Orchestrates conversation, retrieval, formatting, and memory."""

    def __init__(
        self,
        memory=CONVERSATION_MEMORY,
        classifier=CORE_INTENT_CLASSIFIER,
        ai_manager=AI_MANAGER,
        retriever=DATASET_RETRIEVER,
        search_orchestrator=SEARCH_ORCHESTRATOR,
        formatter=RESPONSE_FORMATTER,
    ):
        self.memory = memory
        self.classifier = classifier
        self.ai_manager = ai_manager
        self.retriever = retriever
        self.search_orchestrator = search_orchestrator
        self.formatter = formatter

    def is_conversational_request(
        self, raw_input: str
    ) -> Tuple[bool, str, Dict[str, Any]]:
        clean = (raw_input or "").strip()
        req_type, meta = self.classifier.classify_request(clean)
        return (
            req_type in (TYPE_A_CONVERSATION, TYPE_B_BACKGROUND_SEARCH),
            req_type,
            meta,
        )

    @staticmethod
    def _broadcast_status(broadcast_fn, clean_input: str) -> None:
        if not broadcast_fn:
            return
        payload = {
            "status": "thinking",
            "userCommand": clean_input,
            "message": "VA Assist is preparing an answer...",
        }
        try:
            broadcast_fn("status", payload)
        except TypeError:
            try:
                broadcast_fn({"type": "status", **payload})
            except Exception:
                logger.debug("Could not broadcast status.", exc_info=True)
        except Exception:
            logger.debug("Could not broadcast status.", exc_info=True)

    def _save_turn(
        self,
        clean_input: str,
        final_text: str,
        req_type: str,
        search_count: int,
        provider_used: str,
    ) -> None:
        try:
            self.memory.add_turn(
                user_message=clean_input,
                assistant_response=final_text,
                intent_type=req_type,
                metadata={
                    "search_results_count": search_count,
                    "provider": provider_used,
                },
            )
        except Exception:
            logger.exception(
                "[ConversationController] Could not persist conversation turn."
            )

    def handle_user_input(
        self,
        raw_input: str,
        broadcast_fn=None,
    ) -> Tuple[bool, str, List[Dict[str, Any]]]:
        """Return (success, final response text, frontend search result cards)."""
        clean_input = (raw_input or "").strip()
        if not clean_input:
            return False, EMPTY_INPUT_MESSAGE, []

        try:
            resolved_input, was_resolved = self.memory.resolve_pronouns(clean_input)
            effective_query = (
                resolved_input if was_resolved and resolved_input else clean_input
            )
        except Exception:
            logger.debug(
                "Pronoun resolution failed; using original input.", exc_info=True
            )
            effective_query = clean_input

        req_type, _ = self.classifier.classify_request(effective_query)

        # This controller is not an execution engine for explicit computer
        # operations. Keep those commands in browser_control.py.
        if req_type == TYPE_C_EXPLICIT_OPERATION:
            return (
                False,
                "That is a computer or browser action. Please route it through "
                "VA Assist's existing browser command handler.",
                [],
            )

        # Start thinking announcer for long-running operations
        announcement_context = "search" if req_type == TYPE_B_BACKGROUND_SEARCH else "thinking"
        try:
            from .thinking_announcer import THINKING_ANNOUNCER
            THINKING_ANNOUNCER.start(context_type=announcement_context, custom_query=clean_input)
        except Exception:
            pass

        search_results: List[SearchResult] = []
        evidence_context = ""
        search_provider = "not_required"

        # Type B retrieval is useful supplementary evidence. It is no longer a
        # hard gate: the AI provider can still answer
        # if this separate retrieval subsystem is temporarily unavailable.
        if req_type == TYPE_B_BACKGROUND_SEARCH:
            self._broadcast_status(broadcast_fn, clean_input)
            try:
                retrieved = self.search_orchestrator.retrieve_information(
                    effective_query, max_results=5
                )
                if isinstance(retrieved, tuple) and len(retrieved) >= 2:
                    search_results = retrieved[0] or []
                    search_provider = str(retrieved[1] or "unknown")
                else:
                    logger.warning(
                        "[ConversationController] Unexpected retrieval result."
                    )

                if search_results:
                    evidence_context = (
                        self.search_orchestrator.build_evidence_context(
                            search_results
                        )
                        or ""
                    ).strip()
            except Exception:
                logger.exception(
                    "[ConversationController] Background search failed; "
                    "AI provider will still be called."
                )
                search_results = []
                evidence_context = ""

        # Retain the existing dataset guidance feature to provide prompt guidance
        # for conversational answers.
        dataset_guidance = ""
        try:
            matches = self.retriever.find_relevant_guidance(
                effective_query, top_k=1
            )
            if matches:
                match = matches[0]
                dataset_guidance = (
                    f"Example Reference Question: {match.get('user', '')}\n"
                    f"Recommended Guidance: {match.get('response_guidance', '')}"
                )
        except Exception:
            logger.debug(
                "[ConversationController] Dataset lookup failed.", exc_info=True
            )

        try:
            history = self.memory.get_history_for_prompt(max_messages=8)
            ok, ai_answer, provider_used = self.ai_manager.generate(
                user_message=effective_query,
                conversation_history=history,
                evidence_context=evidence_context,
                dataset_guidance=dataset_guidance,
            )
            try:
                from backend.terminal_logger import TERMINAL_LOGGER
                TERMINAL_LOGGER.ai(provider_used or "AI Provider", f"Generated response for '{effective_query[:40]}...'")
            except Exception:
                pass
        except Exception:
            logger.exception("[ConversationController] AI generation failed.")
            ok = False
            ai_answer = AI_FAILURE_MESSAGE
            provider_used = "Unavailable"

        # Stop thinking announcement immediately when generation concludes
        try:
            from .thinking_announcer import THINKING_ANNOUNCER
            THINKING_ANNOUNCER.stop()
        except Exception:
            pass

        # Apply context-appropriate natural emotional expressions
        if ok and ai_answer and ai_answer != AI_FAILURE_MESSAGE:
            try:
                from .emotional_expression_engine import EMOTIONAL_EXPRESSION_ENGINE
                ai_answer, detected_tone, prosody_rate = (
                    EMOTIONAL_EXPRESSION_ENGINE.craft_expressive_response(
                        clean_input, ai_answer, is_command=False
                    )
                )
            except Exception:
                pass

        if not ok or not ai_answer:
            final_text = str(ai_answer or AI_FAILURE_MESSAGE)
            self._save_turn(
                clean_input,
                final_text,
                req_type,
                len(search_results),
                str(provider_used),
            )
            return False, final_text, []

        final_text = str(ai_answer).strip()
        frontend_cards: List[Dict[str, Any]] = []

        if search_results:
            try:
                frontend_cards = (
                    self.formatter.to_frontend_search_results(search_results) or []
                )
                # Keep the existing retrieval citations as well, if available.
                footnote = self.formatter.format_sources_footnote(search_results) or ""
                if footnote and footnote.strip() not in final_text:
                    final_text = f"{final_text}{footnote}"
            except Exception:
                logger.exception(
                    "[ConversationController] Source formatting failed."
                )
                frontend_cards = []

        self._save_turn(
            clean_input,
            final_text,
            req_type,
            len(search_results),
            str(provider_used),
        )
        return True, final_text, frontend_cards


CONVERSATION_CONTROLLER = ConversationController()
