"""
Provider Registry for VA Assist.
Initializes and indexes provider adapters for every configured account credential.
Ensures multiple accounts for the same provider are tracked as independent targets.
"""

from __future__ import annotations

from typing import Dict, List, Optional
from .config import AI_CONFIG, AccountCredential
from .providers.base_provider import BaseAIProvider
from .providers.openai_provider import OpenAIProvider
from .providers.gemini_provider import GeminiProvider
from .providers.nvidia_provider import NvidiaProvider
from .providers.groq_provider import GroqProvider
from .providers.openrouter_provider import OpenRouterProvider
from .providers.cloudflare_provider import CloudflareProvider
from .providers.cohere_provider import CohereProvider
from .providers.zai_provider import ZAIProvider
from .providers.mistral_provider import MistralProvider
from .providers.local_heuristic_provider import LocalHeuristicProvider


class ProviderRegistry:
    """Registry maintaining active provider instances mapped to accounts and target IDs."""

    def __init__(self):
        self._providers: Dict[str, BaseAIProvider] = {}
        self.heuristic_provider = LocalHeuristicProvider()
        self.reload_from_config()

    def reload_from_config(self) -> None:
        """Re-scan config and initialize adapters for all valid credentials."""
        self._providers.clear()
        AI_CONFIG.reload()

        # 1. Google Gemini (Multiple accounts)
        for cred in AI_CONFIG.get_gemini_credentials():
            provider = GeminiProvider(credential=cred, default_model=AI_CONFIG.gemini_model)
            self._providers[provider.target_id] = provider

        # 2. OpenAI (Multiple accounts)
        for cred in AI_CONFIG.get_openai_credentials():
            provider = OpenAIProvider(credential=cred, default_model=AI_CONFIG.openai_model)
            self._providers[provider.target_id] = provider

        # 3. NVIDIA (Dual credentials)
        for cred in AI_CONFIG.get_nvidia_credentials():
            provider = NvidiaProvider(credential=cred, default_model=AI_CONFIG.nvidia_models[0])
            self._providers[provider.target_id] = provider

        # 4. Groq
        for cred in AI_CONFIG.get_groq_credentials():
            provider = GroqProvider(credential=cred, default_model=AI_CONFIG.groq_model)
            self._providers[provider.target_id] = provider

        # 5. OpenRouter
        for cred in AI_CONFIG.get_openrouter_credentials():
            provider = OpenRouterProvider(credential=cred, default_model=AI_CONFIG.openrouter_model)
            self._providers[provider.target_id] = provider

        # 6. Cloudflare
        for cred in AI_CONFIG.get_cloudflare_credentials():
            provider = CloudflareProvider(credential=cred, default_model=AI_CONFIG.cloudflare_model)
            self._providers[provider.target_id] = provider

        # 7. Cohere
        for cred in AI_CONFIG.get_cohere_credentials():
            provider = CohereProvider(credential=cred, default_model=AI_CONFIG.cohere_model)
            self._providers[provider.target_id] = provider

        # 8. Z.ai
        for cred in AI_CONFIG.get_zai_credentials():
            provider = ZAIProvider(credential=cred, default_model=AI_CONFIG.zai_model)
            self._providers[provider.target_id] = provider

        # 9. Mistral
        for cred in AI_CONFIG.get_mistral_credentials():
            provider = MistralProvider(credential=cred, default_model=AI_CONFIG.mistral_model)
            self._providers[provider.target_id] = provider

    def get_provider(self, target_id: str) -> Optional[BaseAIProvider]:
        return self._providers.get(target_id)

    def get_providers_by_name(self, name: str) -> List[BaseAIProvider]:
        """Return all account instances for a given provider name (e.g. 'GoogleGemini', 'OpenAI')."""
        return [p for p in self._providers.values() if p.provider_name.lower() == name.lower()]

    def get_all_configured(self) -> List[BaseAIProvider]:
        """Return all active configured cloud provider adapters."""
        return list(self._providers.values())

    def get_all_target_ids(self) -> List[str]:
        return list(self._providers.keys())


PROVIDER_REGISTRY = ProviderRegistry()
