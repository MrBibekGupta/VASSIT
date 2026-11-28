"""
Cloudflare Workers AI Provider Adapter for VA Assist.
Implements Cloudflare REST API for running models directly on Cloudflare's global network.
"""

from __future__ import annotations

import requests
from typing import Dict, List, Optional, Tuple, Any
from .base_provider import BaseAIProvider
from ..error_classifier import ErrorCategory, ErrorClassifier
from ..config import AccountCredential


class CloudflareProvider(BaseAIProvider):
    BASE_URL = "https://api.cloudflare.com/client/v4/accounts"

    def __init__(self, credential: Optional[AccountCredential] = None, default_model: str = "@cf/meta/llama-3.1-8b-instruct"):
        super().__init__("Cloudflare", credential)
        self.default_model = default_model
        self.account_id = (credential.extra.get("account_id") if credential else "") or ""

    def generate(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.5,
        max_tokens: int = 800,
        timeout: float = 15.0,
    ) -> Tuple[bool, str, Optional[ErrorCategory]]:
        if not self.is_configured or not self.account_id:
            return False, "CLOUDFLARE_CREDENTIALS_INCOMPLETE", ErrorCategory.AUTHENTICATION_FAILED

        target_model = model or (self.credential.extra.get("model") if self.credential else None) or self.default_model
        endpoint = f"{self.BASE_URL}/{self.account_id}/ai/run/{target_model}"

        payload = {
            "messages": messages,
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
                result = data.get("result", {})
                content = result.get("response", "")
                return True, str(content or "").strip() or "Cloudflare returned an empty response.", None

            category, _, _ = ErrorClassifier.classify_status_code(resp.status_code, resp.text)
            return False, f"Cloudflare error ({resp.status_code}): {resp.text[:120]}", category

        except Exception as exc:
            category, _, _ = ErrorClassifier.classify_exception(exc)
            return False, f"Cloudflare network exception: {exc}", category
