"""
warm_chat_adapter.py
Modular, feature-flagged adapter for the Warm Chat 12K model.
Provides zero-cost fallback and safe isolation.
"""

import os
import sys
import logging
from pathlib import Path
from typing import Optional, Tuple, List, Dict, Any
import joblib

logger = logging.getLogger(__name__)

WORKSPACE_ROOT = Path(__file__).resolve().parent
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))

try:
    from model import WarmChatSemanticModel
except ImportError:
    WarmChatSemanticModel = None

MODEL_PATH = WORKSPACE_ROOT / "models" / "final" / "warm_chat_model.joblib"

class WarmChatAdapter:
    def __init__(self, model_path: Optional[Path] = None):
        self.model_path = model_path or MODEL_PATH
        self._model = None
        self._is_loaded = False
        self._enabled_override = None
        self.min_confidence = float(os.getenv("WARM_CHAT_MIN_CONFIDENCE", "0.50"))

    @property
    def enabled(self) -> bool:
        if self._enabled_override is not None:
            return self._enabled_override
        return os.getenv("ENABLE_WARM_CHAT_MODEL", "false").lower() in ("true", "1", "yes")

    @enabled.setter
    def enabled(self, val: Optional[bool]):
        self._enabled_override = val

    def is_available(self) -> bool:
        return self.model_path.exists()

    def _ensure_loaded(self) -> bool:
        if self._is_loaded and self._model is not None:
            return True
        if not self.is_available():
            return False
        try:
            logger.info(f"[WarmChatAdapter] Loading model from {self.model_path.name}...")
            self._model = joblib.load(self.model_path)
            self._is_loaded = True
            logger.info(f"[WarmChatAdapter] Loaded {len(self._model.responses):,} responses.")
            return True
        except Exception as e:
            logger.error(f"[WarmChatAdapter] Load error: {e}")
            return False

    def get_warm_response(
        self,
        query: str,
        history: Optional[List[Dict[str, str]]] = None,
        override_threshold: Optional[float] = None
    ) -> Tuple[Optional[str], float, Dict[str, Any]]:
        threshold = override_threshold if override_threshold is not None else self.min_confidence
        meta = {
            "model": "WarmChatSemanticModel",
            "dataset": "minas2025/warm-chat-12k",
            "enabled": self.enabled,
            "threshold": threshold,
            "matched_context": "",
            "dialogue_id": "",
            "source_teacher": ""
        }

        if not self.enabled or not self._ensure_loaded():
            return None, 0.0, meta

        try:
            effective_query = query.strip()
            if history:
                recent_user = [h.get("content", "") for h in history if h.get("role") == "user"][-2:]
                if recent_user:
                    effective_query = " ".join(recent_user + [effective_query])

            preds = self._model.predict(effective_query, top_k=1)
            if not preds:
                return None, 0.0, meta

            top_pred = preds[0]
            score = top_pred.get("score", 0.0)
            meta["confidence"] = score
            meta["matched_context"] = top_pred.get("matched_context", "")
            meta["dialogue_id"] = top_pred.get("dialogue_id", "")
            meta["source_teacher"] = top_pred.get("source", "")

            if score >= threshold:
                return top_pred.get("response", ""), score, meta
            return None, score, meta

        except Exception as e:
            logger.warning(f"[WarmChatAdapter] Prediction error: {e}")
            return None, 0.0, meta

WARM_CHAT_ADAPTER = WarmChatAdapter()
