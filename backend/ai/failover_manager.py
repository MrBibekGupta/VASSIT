"""
Sequential Failover Orchestrator for VA Assist.
Coordinates orderly sequential retries across accounts and providers,
updates circuit breakers, and falls back to deterministic local knowledge.
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional, Tuple, Any
from .ai_router import AI_ROUTER
from .provider_registry import PROVIDER_REGISTRY
from .circuit_breaker import CIRCUIT_BREAKER
from .error_classifier import ErrorCategory, ErrorClassifier

logger = logging.getLogger(__name__)


class FailoverManager:
    """Manages sequential failover across accounts, models, and providers."""

    def __init__(self, router=AI_ROUTER, registry=PROVIDER_REGISTRY, circuit_breaker=CIRCUIT_BREAKER):
        self.router = router
        self.registry = registry
        self.circuit_breaker = circuit_breaker

    def execute_with_failover(
        self,
        messages: List[Dict[str, str]],
        query: str,
        evidence_context: str = "",
        metadata: Optional[Dict[str, Any]] = None,
        timeout_per_attempt: float = 12.0,
    ) -> Tuple[bool, str, str]:
        """
        Execute request trying preferred models/accounts first, then failing over sequentially.
        Returns: (success: bool, final_response: str, provider_meta: str)
        """
        # 1. Build prioritized execution plan
        plan = self.router.build_execution_plan(query, evidence_context, metadata)
        last_failure_reason = ""
        attempt_count = 0

        # 2. Iterate through plan candidates sequentially
        for provider, model_id in plan:
            attempt_count += 1
            target_id = provider.target_id
            logger.info("[FailoverManager] Attempt %d: Querying %s (%s)...", attempt_count, target_id, model_id)

            ok, response_or_err, error_category = provider.generate(
                messages=messages,
                model=model_id,
                timeout=timeout_per_attempt,
            )

            if ok and response_or_err.strip():
                # Success! Reset circuit breaker for this account
                self.circuit_breaker.record_success(target_id)
                provider_desc = f"{provider.provider_name} ({model_id})"
                logger.info("[FailoverManager] Success from %s on attempt %d.", provider_desc, attempt_count)
                return True, response_or_err.strip(), provider_desc

            # Failure occurred: record in circuit breaker and classify
            category_str = error_category.value if error_category else "UNKNOWN_ERROR"
            cooldown = self.circuit_breaker.record_failure(target_id, error_category=category_str)
            last_failure_reason = category_str

            logger.warning(
                "[FailoverManager] Provider %s failed with %s (Cooldown: %.1fs). Failing over...",
                target_id,
                category_str,
                cooldown,
            )

            # Do not switch providers if error is strictly user content violation or unrecoverable token size
            if error_category == ErrorCategory.CONTEXT_LENGTH_EXCEEDED:
                return False, "The requested prompt exceeds the maximum context length for processing.", target_id

        # 3. All cloud providers in plan failed or none configured: Fall back to Local Heuristic AI
        logger.info("[FailoverManager] Cloud plan exhausted. Falling back to Local Heuristic AI...")
        ok_local, answer_local, _ = self.registry.heuristic_provider.generate(messages)
        if ok_local and answer_local.strip():
            return True, answer_local.strip(), "LocalHeuristicAI"

        # 4. If all fail, construct user-friendly response without internal stack traces
        if not plan:
            error_msg = (
                "Conversational AI is operating in offline mode. No external AI provider is currently reachable. "
                "Voice commands, web search, and browser operations are working normally."
            )
        elif "AUTHENTICATION_FAILED" in last_failure_reason:
            error_msg = (
                "Conversational AI is currently unavailable due to an authorization issue with the upstream provider. "
                "Voice commands, web search, and browser operations are working normally."
            )
        elif "RATE_LIMIT_EXCEEDED" in last_failure_reason or "QUOTA_EXCEEDED" in last_failure_reason:
            error_msg = (
                "Conversational AI is temporarily unavailable because the upstream rate limit or quota was exceeded. "
                "Voice commands, web search, and browser operations are working normally."
            )
        elif "NETWORK_TIMEOUT" in last_failure_reason or "NETWORK_CONNECTION_ERROR" in last_failure_reason:
            error_msg = (
                "Conversational AI is currently offline due to a network connection issue. "
                "Voice commands, web search, and browser operations are working normally."
            )
        else:
            error_msg = (
                "Conversational AI is currently unavailable. "
                "Voice commands, web search, and browser operations are working normally."
            )

        return False, error_msg, "none"


FAILOVER_MANAGER = FailoverManager()
