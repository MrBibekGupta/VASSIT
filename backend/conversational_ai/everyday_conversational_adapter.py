"""
Bridge module connecting VA Assist backend to the Simple Everyday Conversations adapter.
Maintains absolute modular isolation and safe zero-cost fallback.
"""

from __future__ import annotations
import sys
import logging
from pathlib import Path
from typing import Optional, Tuple, Dict, Any, List

logger = logging.getLogger(__name__)

# Ensure simple_everyday_conversation directory is in sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_EVERYDAY_DIR = _PROJECT_ROOT / "simple_everyday_conversation"
if str(_EVERYDAY_DIR) not in sys.path and _EVERYDAY_DIR.exists():
    sys.path.insert(0, str(_EVERYDAY_DIR))

try:
    from conversational_adapter import EVERYDAY_CONVERSATIONAL_ADAPTER, EverydayConversationalAdapter
    _ADAPTER_LOADED = True
except Exception as _e:
    logger.debug(f"[EverydayBridge] Adapter could not be loaded: {_e}")
    EVERYDAY_CONVERSATIONAL_ADAPTER = None
    _ADAPTER_LOADED = False


def is_everyday_model_enabled() -> bool:
    if not _ADAPTER_LOADED or EVERYDAY_CONVERSATIONAL_ADAPTER is None:
        return False
    return EVERYDAY_CONVERSATIONAL_ADAPTER.enabled and EVERYDAY_CONVERSATIONAL_ADAPTER.is_available()


def try_get_everyday_response(
    query: str,
    history: Optional[List[Dict[str, str]]] = None,
    min_confidence: Optional[float] = None
) -> Tuple[bool, Optional[str], float, Dict[str, Any]]:
    """
    Attempts to get a high-confidence response from the trained Everyday Conversations model.
    Returns:
        (handled: bool, response_text: Optional[str], confidence: float, metadata: dict)
    If disabled or below threshold, handled is False and response_text is None.
    """
    if not is_everyday_model_enabled():
        return False, None, 0.0, {"handled": False, "reason": "model_disabled_or_unavailable"}

    resp, score, meta = EVERYDAY_CONVERSATIONAL_ADAPTER.get_conversational_response(
        query=query,
        history=history,
        override_threshold=min_confidence
    )
    if resp is not None and score >= meta.get("threshold", 0.48):
        meta["handled"] = True
        return True, resp, score, meta

    meta["handled"] = False
    return False, None, score, meta
