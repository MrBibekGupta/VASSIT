"""
Model Registry and Task Mapping for VA Assist.
Registers all configured models across providers with task affinities,
latency tiers, context limits, and language capabilities.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from enum import Enum


class TaskCategory(str, Enum):
    CONVERSATION = "CONVERSATION"                    # Everyday chatting, greetings, short Q&A
    COMPLEX_REASONING = "COMPLEX_REASONING"          # Deep logic, math, multi-step thought
    WEB_SEARCH_SUMMARY = "WEB_SEARCH_SUMMARY"        # Summarizing retrieved web snippets
    WEBSITE_READING = "WEBSITE_READING"              # Article & webpage reading
    CODING_ASSISTANCE = "CODING_ASSISTANCE"          # Programming, syntax, debugging
    SOCIAL_COMMANDS = "SOCIAL_COMMANDS"              # Natural language interpretation for social actions
    NEPALI_LANGUAGE = "NEPALI_LANGUAGE"              # Queries in or demanding Nepali output
    MULTILINGUAL = "MULTILINGUAL"                    # Mixed English-Nepali / international queries
    GENERAL = "GENERAL"                              # Default factual & conceptual queries


class LatencyTier(str, Enum):
    ULTRA_FAST = "ULTRA_FAST"   # < 1.0s
    FAST = "FAST"               # 1.0 - 2.5s
    STANDARD = "STANDARD"       # 2.5 - 5.0s
    HEAVY = "HEAVY"             # 5.0s+ (Ultra/Deep models)


@dataclass
class ModelDescriptor:
    model_id: str
    provider_name: str
    friendly_name: str
    latency_tier: LatencyTier
    task_affinities: List[TaskCategory] = field(default_factory=list)
    supports_thinking: bool = False
    context_window: int = 8192
    nepali_capability: float = 0.8  # Score 0.0 to 1.0


class ModelRegistry:
    """Central registry of all configured models and their task suitability."""

    def __init__(self):
        self._models: Dict[str, ModelDescriptor] = {}
        self._register_default_models()

    def _register_default_models(self) -> None:
        # 1. NVIDIA Models (Preserving all 4 configured models)
        self.register(ModelDescriptor(
            model_id="nvidia/nemotron-3.5-bolt-e4b",
            provider_name="NVIDIA",
            friendly_name="Nemotron 3.5 Bolt (Fast)",
            latency_tier=LatencyTier.ULTRA_FAST,
            task_affinities=[
                TaskCategory.CONVERSATION,
                TaskCategory.GENERAL,
                TaskCategory.SOCIAL_COMMANDS,
                TaskCategory.WEB_SEARCH_SUMMARY,
                TaskCategory.NEPALI_LANGUAGE,
                TaskCategory.MULTILINGUAL,
            ],
            supports_thinking=True,
            context_window=8192,
            nepali_capability=0.88,
        ))

        self.register(ModelDescriptor(
            model_id="nvidia/nemotron-3.5-lightning-30b-a3b",
            provider_name="NVIDIA",
            friendly_name="Nemotron 3.5 Lightning (Balanced)",
            latency_tier=LatencyTier.FAST,
            task_affinities=[
                TaskCategory.COMPLEX_REASONING,
                TaskCategory.GENERAL,
                TaskCategory.WEB_SEARCH_SUMMARY,
                TaskCategory.WEBSITE_READING,
                TaskCategory.MULTILINGUAL,
            ],
            supports_thinking=True,
            context_window=16384,
            nepali_capability=0.85,
        ))

        self.register(ModelDescriptor(
            model_id="nvidia/nemotron-3-ultra-550b-a55b",
            provider_name="NVIDIA",
            friendly_name="Nemotron 3 Ultra 550B (Deep)",
            latency_tier=LatencyTier.HEAVY,
            task_affinities=[
                TaskCategory.COMPLEX_REASONING,
                TaskCategory.CODING_ASSISTANCE,
            ],
            supports_thinking=True,
            context_window=32768,
            nepali_capability=0.82,
        ))

        self.register(ModelDescriptor(
            model_id="nvidia/llama-3.1-nemotron-70b-instruct",
            provider_name="NVIDIA",
            friendly_name="Llama 3.1 Nemotron 70B (Coding & Instruct)",
            latency_tier=LatencyTier.STANDARD,
            task_affinities=[
                TaskCategory.CODING_ASSISTANCE,
                TaskCategory.COMPLEX_REASONING,
                TaskCategory.WEBSITE_READING,
            ],
            supports_thinking=False,
            context_window=32768,
            nepali_capability=0.80,
        ))

        # 2. Google Gemini Models
        self.register(ModelDescriptor(
            model_id="gemini-1.5-flash",
            provider_name="GoogleGemini",
            friendly_name="Gemini 1.5 Flash",
            latency_tier=LatencyTier.ULTRA_FAST,
            task_affinities=[
                TaskCategory.CONVERSATION,
                TaskCategory.GENERAL,
                TaskCategory.NEPALI_LANGUAGE,
                TaskCategory.MULTILINGUAL,
                TaskCategory.WEB_SEARCH_SUMMARY,
                TaskCategory.WEBSITE_READING,
                TaskCategory.SOCIAL_COMMANDS,
            ],
            supports_thinking=False,
            context_window=128000,
            nepali_capability=0.96,
        ))

        # 3. OpenAI Models
        self.register(ModelDescriptor(
            model_id="gpt-4o-mini",
            provider_name="OpenAI",
            friendly_name="GPT-4o Mini",
            latency_tier=LatencyTier.FAST,
            task_affinities=[
                TaskCategory.CONVERSATION,
                TaskCategory.GENERAL,
                TaskCategory.NEPALI_LANGUAGE,
                TaskCategory.MULTILINGUAL,
                TaskCategory.WEB_SEARCH_SUMMARY,
                TaskCategory.CODING_ASSISTANCE,
            ],
            supports_thinking=False,
            context_window=128000,
            nepali_capability=0.92,
        ))

        # 4. Groq Models
        self.register(ModelDescriptor(
            model_id="llama-3.3-70b-versatile",
            provider_name="Groq",
            friendly_name="Llama 3.3 70B (Groq Fast)",
            latency_tier=LatencyTier.ULTRA_FAST,
            task_affinities=[
                TaskCategory.CONVERSATION,
                TaskCategory.GENERAL,
                TaskCategory.CODING_ASSISTANCE,
                TaskCategory.SOCIAL_COMMANDS,
            ],
            supports_thinking=False,
            context_window=32768,
            nepali_capability=0.78,
        ))

        # 5. OpenRouter Models
        self.register(ModelDescriptor(
            model_id="meta-llama/llama-3.3-70b-instruct",
            provider_name="OpenRouter",
            friendly_name="Llama 3.3 70B (OpenRouter)",
            latency_tier=LatencyTier.FAST,
            task_affinities=[
                TaskCategory.GENERAL,
                TaskCategory.COMPLEX_REASONING,
                TaskCategory.CODING_ASSISTANCE,
            ],
            supports_thinking=False,
            context_window=32768,
            nepali_capability=0.80,
        ))

        # 6. Cloudflare Models
        self.register(ModelDescriptor(
            model_id="@cf/meta/llama-3.1-8b-instruct",
            provider_name="Cloudflare",
            friendly_name="Cloudflare Workers AI Llama 3.1 8B",
            latency_tier=LatencyTier.FAST,
            task_affinities=[
                TaskCategory.CONVERSATION,
                TaskCategory.GENERAL,
            ],
            supports_thinking=False,
            context_window=8192,
            nepali_capability=0.70,
        ))

        # 7. Cohere Models
        self.register(ModelDescriptor(
            model_id="command-r-plus",
            provider_name="Cohere",
            friendly_name="Cohere Command R+",
            latency_tier=LatencyTier.STANDARD,
            task_affinities=[
                TaskCategory.COMPLEX_REASONING,
                TaskCategory.WEBSITE_READING,
                TaskCategory.WEB_SEARCH_SUMMARY,
                TaskCategory.MULTILINGUAL,
            ],
            supports_thinking=False,
            context_window=64000,
            nepali_capability=0.85,
        ))

        # 8. Z.ai Models
        self.register(ModelDescriptor(
            model_id="glm-4-flash",
            provider_name="ZAI",
            friendly_name="GLM 4 Flash",
            latency_tier=LatencyTier.FAST,
            task_affinities=[
                TaskCategory.CONVERSATION,
                TaskCategory.GENERAL,
            ],
            supports_thinking=False,
            context_window=32768,
            nepali_capability=0.75,
        ))

    def register(self, desc: ModelDescriptor) -> None:
        self._models[desc.model_id] = desc

    def get(self, model_id: str) -> Optional[ModelDescriptor]:
        return self._models.get(model_id)

    def get_models_for_task(self, task: TaskCategory) -> List[ModelDescriptor]:
        """Return descriptors that support the given task category."""
        matches = [m for m in self._models.values() if task in m.task_affinities]
        # Sort by latency tier (faster models first)
        tier_order = {
            LatencyTier.ULTRA_FAST: 1,
            LatencyTier.FAST: 2,
            LatencyTier.STANDARD: 3,
            LatencyTier.HEAVY: 4,
        }
        matches.sort(key=lambda m: tier_order.get(m.latency_tier, 5))
        return matches

    def get_all_registered(self) -> List[str]:
        return list(self._models.keys())


MODEL_REGISTRY = ModelRegistry()
