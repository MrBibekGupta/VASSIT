"""
Cohere Provider Adapter for VA Assist.
Implements Cohere v2 Chat REST API.
"""

from __future__ import annotations

import requests
from typing import Dict, List, Optional, Tuple, Any
from .base_provider import BaseAIProvider
from ..error_classifier import ErrorCategory, ErrorClassifier
from ..config import AccountCredential


class CohereProvider(BaseAIProvider):
    ENDPOINT = "https://api.cohere.com/v2/chat"

    def __init__(self, credential: Optional[AccountCredential] = None, default_model: str = "command-r-plus"):
        super().__init__("Cohere", credential)
        self.default_model = default_model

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

        target_model = model or (self.credential.extra.get("model") if self.credential else None) or self.default_model
        cohere_msgs = []
        for m in messages:
            r = m.get("role", "user")
            c = m.get("content", "")
            if not c:
                continue
            cohere_msgs.append({"role": r, "content": c})

        payload = {
            "model": target_model,
            "messages": cohere_msgs,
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
                msg = data.get("message", {})
                parts = msg.get("content", [])
                if parts and isinstance(parts, list):
                    text = parts[0].get("text", "")
                    return True, str(text or "").strip() or "Cohere returned an empty response.", None
                return True, "Cohere returned an empty response.", None

            category, _, _ = ErrorClassifier.classify_status_code(resp.status_code, resp.text)
            return False, f"Cohere error ({resp.status_code}): {resp.text[:120]}", category

        except Exception as exc:
            category, _, _ = ErrorClassifier.classify_exception(exc)
            return False, f"Cohere network exception: {exc}", category
