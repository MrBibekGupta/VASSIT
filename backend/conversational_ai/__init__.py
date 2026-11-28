"""
Conversational AI Package for VA Assist.
"""

from .conversation_controller import CONVERSATION_CONTROLLER, ConversationController
from .intent_classifier import (
    CORE_INTENT_CLASSIFIER,
    CoreIntentClassifier,
    TYPE_A_CONVERSATION,
    TYPE_B_BACKGROUND_SEARCH,
    TYPE_C_EXPLICIT_OPERATION,
)
IntentClassifier = CoreIntentClassifier
from .conversation_memory import CONVERSATION_MEMORY, ConversationMemory
from .ai_provider import AI_MANAGER, AIProviderManager, BaseAIProvider
from .dataset_retriever import DATASET_RETRIEVER, DatasetRetriever
from .response_formatter import RESPONSE_FORMATTER, ResponseFormatter
from .thinking_announcer import THINKING_ANNOUNCER, ThinkingAnnouncer
from .emotional_expression_engine import (
    EMOTIONAL_EXPRESSION_ENGINE,
    EmotionalExpressionEngine,
    ALL_30_EXPRESSIONS,
)

__all__ = [
    "CONVERSATION_CONTROLLER",
    "ConversationController",
    "CORE_INTENT_CLASSIFIER",
    "CoreIntentClassifier",
    "TYPE_A_CONVERSATION",
    "TYPE_B_BACKGROUND_SEARCH",
    "TYPE_C_EXPLICIT_OPERATION",
    "CONVERSATION_MEMORY",
    "ConversationMemory",
    "AI_MANAGER",
    "AIProviderManager",
    "BaseAIProvider",
    "DATASET_RETRIEVER",
    "DatasetRetriever",
    "RESPONSE_FORMATTER",
    "ResponseFormatter",
    "THINKING_ANNOUNCER",
    "ThinkingAnnouncer",
    "EMOTIONAL_EXPRESSION_ENGINE",
    "EmotionalExpressionEngine",
    "ALL_30_EXPRESSIONS",
]
