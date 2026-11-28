"""
Abstract Base AI Provider for VA Assist.
Defines the standard asynchronous and synchronous generation contracts,
error classification, and response formatting.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Tuple, Any
from ..error_classifier import ErrorCategory, ErrorClassifier
from ..config import AccountCredential


class BaseAIProvider(ABC):
    """Abstract base class for all AI provider adapters."""

    def __init__(self, provider_name: str, credential: Optional[AccountCredential] = None):
        self.provider_name = provider_name
        self.credential = credential
        self.account_id = credential.account_id if credential else "default"

    @property
    def target_id(self) -> str:
        """Unique key for circuit breaker and health tracking."""
        return f"{self.provider_name}::{self.account_id}"

    @property
    def is_configured(self) -> bool:
        return bool(self.credential and self.credential.api_key)

    @abstractmethod
    def generate(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.5,
        max_tokens: int = 800,
        timeout: float = 15.0,
    ) -> Tuple[bool, str, Optional[ErrorCategory]]:
        """
        Execute request against provider API.
        Returns: (success: bool, content_or_error: str, error_category: Optional[ErrorCategory])
        """
        raise NotImplementedError
