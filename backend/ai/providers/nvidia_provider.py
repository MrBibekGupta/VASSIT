"""
NVIDIA NIM Provider Adapter for VA Assist.
Supports all 4 preserved NVIDIA models and dual API credentials.
"""

from __future__ import annotations

import re
import requests
from typing import Dict, List, Optional, Tuple, Any
from .base_provider import BaseAIProvider
from ..error_classifier import ErrorCategory, ErrorClassifier
from ..config import AccountCredential


class NvidiaProvider(BaseAIProvider):
    def __init__(self, credential: Optional[AccountCredential] = None, default_model: str = "nvidia/nemotron-3.5-bolt-e4b"):
        super().__init__("NVIDIA", credential)
        self.default_model = default_model
        self.base_url = (credential.extra.get("base_url") if credential else None) or "https://integrate.api.nvidia.com/v1"

    def generate(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.5,
        max_tokens: int = 800,
        timeout: float = 15.0,
    ) -> Tuple[bool, str, Optional[ErrorCategory]]:
        if not self.is_configured:
            return False, "NO_API_KEY_CONFIGURED", ErrorCategory.AUTHENTICATION_FAILED

        target_model = model or self.default_model
        endpoint = f"{self.base_url.rstrip('/')}/chat/completions"

        payload = {
            "model": target_model,
            "messages": messages,
            "temperature": temperature,
            "top_p": 0.95,
            "max_tokens": max_tokens,
        }
        headers = {
            "Authorization": f"Bearer {self.credential.api_key}",
            "Content-Type": "application/json",
        }

        try:
            resp = requests.post(endpoint, json=payload, headers=headers, timeout=timeout)
            if resp.status_code == 200:
                data = resp.json()
                raw = data["choices"][0]["message"]["content"]
                # Clean thinking tokens
                clean = re.sub(r"<think>[\s\S]*?</think>", "", str(raw or "")).strip()
                return True, clean or "NVIDIA returned an empty response.", None

            category, _, _ = ErrorClassifier.classify_status_code(resp.status_code, resp.text)
            return False, f"NVIDIA error ({resp.status_code}): {resp.text[:120]}", category

        except Exception as exc:
            category, _, _ = ErrorClassifier.classify_exception(exc)
            return False, f"NVIDIA network exception: {exc}", category
