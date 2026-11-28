"""
Microsoft Word Control Adapter for VA Assist.
Re-exports the upgraded WordController from backend.word_controller
to maintain 100% backward compatibility for existing callers.
"""

from .word_controller import (
    WordController,
    WORD_DIALOGUE_MANAGER,
    WORD_SESSION_MANAGER,
    WORD_CONTEXT_MANAGER,
    DOCUMENT_SELECTOR,
    DOCUMENT_SAVER,
    DOCUMENT_VERIFIER,
    DOCUMENT_ANALYSER,
    DOCUMENT_SUMMARISER,
    DICTATION_MANAGER,
    FORMATTING_MANAGER,
    GRAMMAR_CORRECTOR,
)

__all__ = [
    "WordController",
    "WORD_DIALOGUE_MANAGER",
    "WORD_SESSION_MANAGER",
    "WORD_CONTEXT_MANAGER",
    "DOCUMENT_SELECTOR",
    "DOCUMENT_SAVER",
    "DOCUMENT_VERIFIER",
    "DOCUMENT_ANALYSER",
    "DOCUMENT_SUMMARISER",
    "DICTATION_MANAGER",
    "FORMATTING_MANAGER",
    "GRAMMAR_CORRECTOR",
]
