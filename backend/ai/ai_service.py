"""
Unified AI Service Facade for VA Assist.
Serves as the central interface for ConversationController, Dispatcher, and background services.
Coordinates intelligent routing, failover, prompt assembly, and concise speech extraction.
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional, Tuple, Any
from .failover_manager import FAILOVER_MANAGER
from .circuit_breaker import CIRCUIT_BREAKER
from .provider_registry import PROVIDER_REGISTRY
from .model_registry import MODEL_REGISTRY
from .config import AI_CONFIG

logger = logging.getLogger(__name__)

# Standard system instruction for VA Assist voice interactions
SYSTEM_INSTRUCTION = (
    "You are VA Assist, an intelligent, natural, and helpful voice assistant designed "
    "for hands-free computer control, web tasks, everyday conversation, and accessibility. "
    "Guidelines:\n"
    "1. Speak clearly, concisely, and naturally. Normally deliver 1-3 direct sentences "
    "because your response is spoken aloud to the user via TTS.\n"
    "2. If the user asks in Nepali, respond fluently in Nepali Devanagari.\n"
    "3. If the user asks in English, respond in clear English.\n"
    "4. Do not output markdown code blocks, asterisks, bullet markers, or raw URLs in speech summaries.\n"
    "5. When background search evidence is provided, cite facts accurately without speculation."
)


class AIService:
    """Central AI service orchestrating all AI providers, routing, and failover."""

    def __init__(self, failover_manager=FAILOVER_MANAGER):
        self.failover_manager = failover_manager

    def is_available(self) -> bool:
        """Check if any cloud provider or offline heuristic is available."""
        return bool(PROVIDER_REGISTRY.get_all_configured()) or True

    def get_status(self) -> Dict[str, Any]:
        """Return non-sensitive status report of all providers and circuit breakers."""
        return {
            "inventory": AI_CONFIG.get_redacted_inventory(),
            "circuit_breaker": CIRCUIT_BREAKER.get_status_summary(),
            "models_registered": MODEL_REGISTRY.get_all_registered(),
        }

    def generate(
        self,
        user_message: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        evidence_context: str = "",
        dataset_guidance: str = "",
    ) -> Tuple[bool, str, str]:
        """
        Generate response through intelligent task routing and sequential failover.
        Returns: (success: bool, answer_text: str, provider_meta: str)
        """
        # 1. Build messages payload
        messages: List[Dict[str, str]] = [
            {"role": "system", "content": SYSTEM_INSTRUCTION}
        ]

        if dataset_guidance:
            messages.append({
                "role": "system",
                "content": f"Guidance style reference:\n{dataset_guidance}",
            })

        if evidence_context:
            messages.append({
                "role": "system",
                "content": (
                    f"BACKGROUND SEARCH EVIDENCE:\n{evidence_context}\n\n"
                    "Use this evidence carefully. Answer the question accurately."
                ),
            })

        if conversation_history:
            for item in conversation_history[-8:]:
                role = str(item.get("role", "")).lower()
                content = str(item.get("content", "") or "").strip()
                if role in {"user", "assistant", "model"} and content:
                    messages.append({
                        "role": "assistant" if role == "model" else role,
                        "content": content,
                    })

        messages.append({"role": "user", "content": user_message})

        # 2. Execute via Failover Manager
        return self.failover_manager.execute_with_failover(
            messages=messages,
            query=user_message,
            evidence_context=evidence_context,
        )


AI_SERVICE = AIService()
