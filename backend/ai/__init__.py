"""
VA Assist Centralized Multi-Provider AI Architecture.
Exposes AI_SERVICE, AI_CONFIG, AI_ROUTER, CIRCUIT_BREAKER, and PROVIDER_REGISTRY.
"""

from .config import AI_CONFIG, mask_secret
from .circuit_breaker import CIRCUIT_BREAKER
from .error_classifier import ErrorCategory, ErrorClassifier
from .model_registry import MODEL_REGISTRY, TaskCategory, LatencyTier
from .provider_registry import PROVIDER_REGISTRY
from .ai_router import AI_ROUTER
from .failover_manager import FAILOVER_MANAGER
from .ai_service import AI_SERVICE

__all__ = [
    "AI_CONFIG",
    "mask_secret",
    "CIRCUIT_BREAKER",
    "ErrorCategory",
    "ErrorClassifier",
    "MODEL_REGISTRY",
    "TaskCategory",
    "LatencyTier",
    "PROVIDER_REGISTRY",
    "AI_ROUTER",
    "FAILOVER_MANAGER",
    "AI_SERVICE",
]
