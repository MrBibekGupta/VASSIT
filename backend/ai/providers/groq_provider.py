"""
Groq Provider Adapter for VA Assist.
Ultra-fast inference adapter using OpenAI-compatible interface.
"""

from __future__ import annotations

import requests
from typing import Dict, List, Optional, Tuple, Any
from .base_provider import BaseAIProvider
from ..error_classifier import ErrorCategory, ErrorClassifier
from ..config import AccountCredential


class GroqProvider(BaseAIProvider):
    ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"

    def __init__(self, credential: Optional[AccountCredential] = None, default_model: str = "llama-3.3-70b-versatile"):
        super().__init__("Groq", credential)
        self.default_model = default_model

    def generate(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.5,
        max_tokens: int = 800,
        timeout: float = 12.0,
    ) -> Tuple[bool, str, Optional[ErrorCategory]]:
        if not self.is_configured:
            return False, "NO_API_KEY_CONFIGURED", ErrorCategory.AUTHENTICATION_FAILED

        target_model = model or (self.credential.extra.get("model") if self.credential else None) or self.default_model
        payload = {
            "model": target_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        headers = {
            "Authorization": f"Bearer {self.credential.api_key}",
            "Content-Type": "application/json",
        }

        try:
            resp = requests.post(self.ENDPOINT, json=payload, headers=headers, timeout=timeout)
            if resp.status_code == 200:
                data = resp.json()
                content = data["choices"][0]["message"]["content"]
                return True, str(content or "").strip() or "Groq returned an empty response.", None

            category, _, _ = ErrorClassifier.classify_status_code(resp.status_code, resp.text)
            return False, f"Groq error ({resp.status_code}): {resp.text[:120]}", category

        except Exception as exc:
            category, _, _ = ErrorClassifier.classify_exception(exc)
            return False, f"Groq network exception: {exc}", category
