"""
Intelligent Model and Provider Router for VA Assist.
Classifies user intent into task categories and constructs a prioritized,
healthy execution plan across providers, accounts, and models.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple, Any
from .model_registry import MODEL_REGISTRY, TaskCategory, ModelDescriptor
from .provider_registry import PROVIDER_REGISTRY
from .providers.base_provider import BaseAIProvider
from .circuit_breaker import CIRCUIT_BREAKER

# Regex for detecting Nepali / Devanagari script
DEVANAGARI_REGEX = re.compile(r"[\u0900-\u097F]")


class AIRouter:
    """Task-aware router that matches queries to optimal provider-model pairs."""

    @staticmethod
    def classify_task(query: str, evidence_context: str = "", metadata: Optional[Dict[str, Any]] = None) -> TaskCategory:
        """Analyze query and context to identify the dominant task category."""
        text = (query or "").strip()
        lower = text.lower()

        # 1. Nepali Language check
        if DEVANAGARI_REGEX.search(text) or any(w in lower for w in ("in nepali", "nepalima", "nepali ma", "नेपालीमा")):
            return TaskCategory.NEPALI_LANGUAGE

        # 2. Web search summarization
        if evidence_context and len(evidence_context.strip()) > 30:
            return TaskCategory.WEB_SEARCH_SUMMARY

        # 3. Coding assistance
        coding_signals = (
            "code", "python", "javascript", "function", "class", "syntax",
            "debug", "error", "traceback", "exception", "algorithm", "html", "css",
            "sql", "api endpoint", "write a script", "refactor"
        )
        if any(w in lower for w in coding_signals):
            return TaskCategory.CODING_ASSISTANCE

        # 4. Complex reasoning & math
        reasoning_signals = (
            "compare", "difference between", "why does", "explain step by step",
            "calculate", "solve", "which is larger", "which is bigger", "logic puzzle",
            "pros and cons", "evaluate"
        )
        if any(w in lower for w in reasoning_signals):
            return TaskCategory.COMPLEX_REASONING

        # 5. Social commands interpretation
        social_signals = (
            "facebook", "instagram", "youtube", "tiktok", "reels", "shorts",
            "comment", "like the video", "send message", "mute video"
        )
        if any(w in lower for w in social_signals):
            return TaskCategory.SOCIAL_COMMANDS

        # 6. Reading webpage / long text
        if any(w in lower for w in ("read this page", "summarize article", "read headline")):
            return TaskCategory.WEBSITE_READING

        # 7. Short conversation vs General
        if len(text.split()) <= 6 or any(w in lower for w in ("hi", "hello", "how are you", "who are you", "tell a joke")):
            return TaskCategory.CONVERSATION

        return TaskCategory.GENERAL

    def build_execution_plan(
        self,
        query: str,
        evidence_context: str = "",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[Tuple[BaseAIProvider, str]]:
        """
        Build an ordered list of (provider_adapter, model_id) candidates.
        Excludes targets currently in circuit breaker cooldown unless all are down.
        """
        task = self.classify_task(query, evidence_context, metadata)
        candidate_models = MODEL_REGISTRY.get_models_for_task(task)

        # Plan list: [(provider, model_id)]
        primary_plan: List[Tuple[BaseAIProvider, str]] = []
        cooldown_plan: List[Tuple[BaseAIProvider, str]] = []

        seen_targets = set()

        for model_desc in candidate_models:
            prov_name = model_desc.provider_name
            matching_providers = PROVIDER_REGISTRY.get_providers_by_name(prov_name)

            for prov in matching_providers:
                if not prov.is_configured:
                    continue

                pair_key = (prov.target_id, model_desc.model_id)
                if pair_key in seen_targets:
                    continue
                seen_targets.add(pair_key)

                # Check circuit breaker health
                is_available = CIRCUIT_BREAKER.is_available(prov.target_id)
                if is_available:
                    primary_plan.append((prov, model_desc.model_id))
                else:
                    cooldown_plan.append((prov, model_desc.model_id))

        # Also append any remaining configured providers as general fallbacks
        all_providers = PROVIDER_REGISTRY.get_all_configured()
        for prov in all_providers:
            default_mod = getattr(prov, "default_model", "")
            seen_key = (prov.target_id, default_mod)
            if seen_key not in seen_targets and prov.is_configured:
                seen_targets.add(seen_key)
                if CIRCUIT_BREAKER.is_available(prov.target_id):
                    primary_plan.append((prov, default_mod))
                else:
                    cooldown_plan.append((prov, default_mod))

        # Return healthy candidates first; if all are in cooldown, include cooldown candidates as last resort
        if primary_plan:
            return primary_plan
        return cooldown_plan


AI_ROUTER = AIRouter()
