"""
Google Gemini Provider Adapter for VA Assist.
Implements native REST generateContent API supporting multiple Google accounts.
"""

from __future__ import annotations

import re
import requests
from typing import Dict, List, Optional, Tuple, Any
from .base_provider import BaseAIProvider
from ..error_classifier import ErrorCategory, ErrorClassifier
from ..config import AccountCredential


class GeminiProvider(BaseAIProvider):
    BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

    def __init__(self, credential: Optional[AccountCredential] = None, default_model: str = "gemini-1.5-flash"):
        super().__init__("GoogleGemini", credential)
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
        if not target_model:
            target_model = "gemini-1.5-flash"

        endpoint = f"{self.BASE_URL}/{target_model}:generateContent?key={self.credential.api_key}"

        # Convert messages to Gemini contents structure
        contents = []
        system_instruction_text = ""

        for m in messages:
            role = m.get("role", "user").lower()
            text = m.get("content", "")
            if not text:
                continue

            if role == "system":
                system_instruction_text += text + "\n"
            elif role in ("assistant", "model"):
                contents.append({"role": "model", "parts": [{"text": text}]})
            else:
                contents.append({"role": "user", "parts": [{"text": text}]})

        if not contents:
            contents.append({"role": "user", "parts": [{"text": "Hello"}]})

        payload: Dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            }
        }
        if system_instruction_text.strip():
            payload["systemInstruction"] = {
                "parts": [{"text": system_instruction_text.strip()}]
            }

        try:
            resp = requests.post(endpoint, json=payload, headers={"Content-Type": "application/json"}, timeout=timeout)
            if resp.status_code == 200:
                data = resp.json()
                candidates = data.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts:
                        text = parts[0].get("text", "")
                        return True, text.strip(), None
                return True, "Gemini returned an empty response.", None

            category, _, _ = ErrorClassifier.classify_status_code(resp.status_code, resp.text)
            return False, f"Gemini error ({resp.status_code}): {resp.text[:120]}", category

        except Exception as exc:
            category, _, _ = ErrorClassifier.classify_exception(exc)
            return False, f"Gemini network exception: {exc}", category
