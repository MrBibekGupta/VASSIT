"""
Microsoft Word Conversational Assistant Package for VA Assist.
"""

from .word_config import (
    SERVICE_WORD,
    SERVICE_WORD_NAME,
    SERVICE_WORD_SHORT,
    DOCUMENTS_DIR,
    DESKTOP_DIR,
    DOWNLOADS_DIR,
    RECOVERY_DIR,
)
from .word_controller import WordController
from .word_context_manager import WordContextManager, WORD_CONTEXT_MANAGER
from .word_session_manager import (
    WordSessionManager,
    WORD_SESSION_MANAGER,
    STATE_IDLE,
    STATE_DOCUMENT_TYPE_SELECTION,
    STATE_TOPIC_SELECTION,
    STATE_EXISTING_DOCUMENT_SELECTION,
    STATE_DOCUMENT_ANALYSIS,
    STATE_READY_FOR_DICTATION,
    STATE_DICTATION_ACTIVE,
    STATE_DICTATION_PAUSED,
    STATE_DICTATION_FINISHED,
    STATE_DOCUMENT_REVIEW,
    STATE_EDITING_INSTRUCTIONS,
    STATE_SAVE_CONFIRMATION,
    STATE_SAVE_LOCATION_SELECTION,
    STATE_FILENAME_SELECTION,
    STATE_DOCUMENT_SAVED,
    STATE_PAUSED_FOR_OTHER_SERVICE,
)
from .word_command_interpreter import WordCommandInterpreter, WORD_COMMAND_INTERPRETER
from .word_dialogue_manager import WordDialogueManager, WORD_DIALOGUE_MANAGER
from .document_selector import DocumentSelector, DOCUMENT_SELECTOR
from .document_analyser import DocumentAnalyser, DOCUMENT_ANALYSER
from .document_summariser import DocumentSummariser, DOCUMENT_SUMMARISER
from .dictation_processor import DictationProcessor, DICTATION_PROCESSOR
from .dictation_manager import DictationManager, DICTATION_MANAGER
from .formatting_manager import FormattingManager, FORMATTING_MANAGER
from .document_editor import DocumentEditor, DOCUMENT_EDITOR
from .grammar_corrector import GrammarCorrector, GRAMMAR_CORRECTOR
from .paraphrasing_manager import ParaphrasingManager, PARAPHRASING_MANAGER
from .document_autosave import DocumentAutosave, DOCUMENT_AUTOSAVE
from .document_saver import DocumentSaver, DOCUMENT_SAVER
from .document_verifier import DocumentVerifier, DOCUMENT_VERIFIER
from .word_response_manager import WordResponseManager, WORD_RESPONSE_MANAGER

__all__ = [
    "SERVICE_WORD",
    "SERVICE_WORD_NAME",
    "SERVICE_WORD_SHORT",
    "DOCUMENTS_DIR",
    "DESKTOP_DIR",
    "DOWNLOADS_DIR",
    "RECOVERY_DIR",
    "WordController",
    "WordContextManager",
    "WORD_CONTEXT_MANAGER",
    "WordSessionManager",
    "WORD_SESSION_MANAGER",
    "WordCommandInterpreter",
    "WORD_COMMAND_INTERPRETER",
    "WordDialogueManager",
    "WORD_DIALOGUE_MANAGER",
    "DocumentSelector",
    "DOCUMENT_SELECTOR",
    "DocumentAnalyser",
    "DOCUMENT_ANALYSER",
    "DocumentSummariser",
    "DOCUMENT_SUMMARISER",
    "DictationProcessor",
    "DICTATION_PROCESSOR",
    "DictationManager",
    "DICTATION_MANAGER",
    "FormattingManager",
    "FORMATTING_MANAGER",
    "DocumentEditor",
    "DOCUMENT_EDITOR",
    "GrammarCorrector",
    "GRAMMAR_CORRECTOR",
    "ParaphrasingManager",
    "PARAPHRASING_MANAGER",
    "DocumentAutosave",
    "DOCUMENT_AUTOSAVE",
    "DocumentSaver",
    "DOCUMENT_SAVER",
    "DocumentVerifier",
    "DOCUMENT_VERIFIER",
    "WordResponseManager",
    "WORD_RESPONSE_MANAGER",
]
