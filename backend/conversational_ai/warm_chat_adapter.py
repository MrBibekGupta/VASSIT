"""
warm_chat_adapter.py (Backend Bridge)
Bridge connecting VA Assist backend to datasets/warm-chat-12k adapter.
Ensures zero-cost fallback and absolute service isolation.
"""

from __future__ import annotations
import sys
import logging
from pathlib import Path
from typing import Optional, Tuple, Dict, Any, List

logger = logging.getLogger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_WARM_CHAT_DIR = _PROJECT_ROOT / "datasets" / "warm-chat-12k"

if str(_WARM_CHAT_DIR) not in sys.path and _WARM_CHAT_DIR.exists():
    sys.path.insert(0, str(_WARM_CHAT_DIR))

try:
    from warm_chat_adapter import WARM_CHAT_ADAPTER, WarmChatAdapter
    _ADAPTER_LOADED = True
except Exception as _e:
    logger.debug(f"[WarmChatBridge] Adapter could not be loaded: {_e}")
    WARM_CHAT_ADAPTER = None
    _ADAPTER_LOADED = False

def is_warm_chat_model_enabled() -> bool:
    if not _ADAPTER_LOADED or WARM_CHAT_ADAPTER is None:
        return False
    return WARM_CHAT_ADAPTER.enabled and WARM_CHAT_ADAPTER.is_available()

def try_get_warm_chat_response(
    query: str,
    history: Optional[List[Dict[str, str]]] = None,
    min_confidence: Optional[float] = None
) -> Tuple[bool, Optional[str], float, Dict[str, Any]]:
    """
    Attempts to get a response from the Warm Chat 12K model.
    Returns:
        (handled: bool, response_text: Optional[str], confidence: float, metadata: dict)
    """
    if not is_warm_chat_model_enabled():
        return False, None, 0.0, {"handled": False, "reason": "model_disabled_or_unavailable"}

    resp, score, meta = WARM_CHAT_ADAPTER.get_warm_response(
        query=query,
        history=history,
        override_threshold=min_confidence
    )
    if resp is not None and score >= meta.get("threshold", 0.50):
        meta["handled"] = True
        return True, resp, score, meta

    meta["handled"] = False
    return False, None, score, meta
