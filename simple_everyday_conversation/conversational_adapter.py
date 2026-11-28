"""
conversational_adapter.py
Everyday Conversational Model Adapter for VA Assist.
Provides a clean, modular, feature-flagged interface between the trained Simple Everyday Conversations
model and the VA Assist chatbot pipeline.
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

import model
FINAL_MODEL_PATH = WORKSPACE_ROOT / "models" / "final" / "everyday_conversational_model.joblib"

class EverydayConversationalAdapter:
    def __init__(self, model_path: Optional[Path] = None):
        self.model_path = model_path or FINAL_MODEL_PATH
        self._model = None
        self._is_loaded = False
        self._enabled_override = None
        self.min_confidence = float(os.getenv("EVERYDAY_MODEL_MIN_CONFIDENCE", "0.48"))

    @property
    def enabled(self) -> bool:
        if self._enabled_override is not None:
            return self._enabled_override
        return os.getenv("ENABLE_EVERYDAY_CONVERSATION_MODEL", "false").lower() in ("true", "1", "yes")

    @enabled.setter
    def enabled(self, val: Optional[bool]):
        self._enabled_override = val

    def is_available(self) -> bool:
        """Check if model artifact exists and can be used."""
        return self.model_path.exists()

    def _ensure_loaded(self) -> bool:
        if self._is_loaded and self._model is not None:
            return True
        if not self.is_available():
            logger.debug(f"[EverydayAdapter] Model artifact not found at {self.model_path}")
            return False
        try:
            logger.info(f"[EverydayAdapter] Loading conversational model from {self.model_path.name}...")
            self._model = joblib.load(self.model_path)
            self._is_loaded = True
            logger.info(f"[EverydayAdapter] Model loaded successfully ({len(self._model.responses):,} responses).")
            return True
        except Exception as e:
            logger.error(f"[EverydayAdapter] Failed to load model: {e}")
            return False

    def get_conversational_response(
        self,
        query: str,
        history: Optional[List[Dict[str, str]]] = None,
        override_threshold: Optional[float] = None
    ) -> Tuple[Optional[str], float, Dict[str, Any]]:
        """
        Attempts to generate a conversational response.
        Returns:
            (response_text: Optional[str], confidence: float, metadata: dict)
        If the model is disabled, not loaded, or confidence is below threshold, returns (None, score, metadata).
        """
        threshold = override_threshold if override_threshold is not None else self.min_confidence
        meta = {
            "model": "EverydayConversationalModel",
            "enabled": self.enabled,
            "threshold": threshold,
            "matched_context": "",
            "dialogue_id": ""
        }

        if not self.enabled:
            return None, 0.0, meta

        if not self._ensure_loaded():
            return None, 0.0, meta

        try:
            # Build query with recent history context if available
            effective_query = query.strip()
            if history:
                recent_user = [h.get("content", "") for h in history if h.get("role") == "user"][-2:]
                if recent_user:
                    effective_query = " ".join(recent_user + [effective_query])

            preds = self._model.predict(effective_query, top_k=3)
            if not preds:
                return None, 0.0, meta

            top_pred = preds[0]
            score = top_pred.get("score", 0.0)
            meta["confidence"] = score
            meta["matched_context"] = top_pred.get("matched_context", "")
            meta["dialogue_id"] = top_pred.get("dialogue_id", "")

            if score >= threshold:
                response = top_pred.get("response", "")
                return response, score, meta
            else:
                return None, score, meta

        except Exception as e:
            logger.warning(f"[EverydayAdapter] Prediction error: {e}")
            return None, 0.0, meta

EVERYDAY_CONVERSATIONAL_ADAPTER = EverydayConversationalAdapter()
