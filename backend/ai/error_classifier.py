"""
Error Classification Engine for VA Assist AI Providers.
Maps HTTP status codes, network exceptions, rate limits, and provider messages
to standardized error categories with retry/failover decisions.
"""

from __future__ import annotations

import re
from typing import Optional, Tuple
from enum import Enum


class ErrorCategory(str, Enum):
    AUTHENTICATION_FAILED = "AUTHENTICATION_FAILED"      # 401
    PAYMENT_REQUIRED = "PAYMENT_REQUIRED"                # 402
    ACCESS_FORBIDDEN = "ACCESS_FORBIDDEN"                # 403
    NOT_FOUND = "NOT_FOUND"                              # 404
    REQUEST_TIMEOUT = "REQUEST_TIMEOUT"                  # 408
    RATE_LIMIT_EXCEEDED = "RATE_LIMIT_EXCEEDED"          # 429
    QUOTA_EXCEEDED = "QUOTA_EXCEEDED"                    # 429 / billing
    SERVER_ERROR = "SERVER_ERROR"                        # 500
    BAD_GATEWAY = "BAD_GATEWAY"                          # 502
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"          # 503
    GATEWAY_TIMEOUT = "GATEWAY_TIMEOUT"                  # 504
    NETWORK_CONNECTION_ERROR = "NETWORK_CONNECTION_ERROR"
    NETWORK_TIMEOUT = "NETWORK_TIMEOUT"
    CONTEXT_LENGTH_EXCEEDED = "CONTEXT_LENGTH_EXCEEDED"
    CONTENT_FILTERED = "CONTENT_FILTERED"
    UNKNOWN_ERROR = "UNKNOWN_ERROR"


class ErrorClassifier:
    """Classifies provider response failures into actionable failover signals."""

    @staticmethod
    def classify_status_code(status_code: int, response_text: str = "") -> Tuple[ErrorCategory, bool, int]:
        """
        Classify HTTP status code.
        Returns: (ErrorCategory, should_retry_next_provider, suggested_cooldown_seconds)
        """
        lower_txt = (response_text or "").lower()

        if status_code == 401:
            return ErrorCategory.AUTHENTICATION_FAILED, True, 3600  # 1 hour cooldown for invalid key
        if status_code == 402:
            return ErrorCategory.PAYMENT_REQUIRED, True, 1800
        if status_code == 403:
            return ErrorCategory.ACCESS_FORBIDDEN, True, 1800
        if status_code == 404:
            return ErrorCategory.NOT_FOUND, True, 600
        if status_code == 408:
            return ErrorCategory.REQUEST_TIMEOUT, True, 30
        if status_code == 429:
            if any(w in lower_txt for w in ("quota", "credit", "bill", "insufficient")):
                return ErrorCategory.QUOTA_EXCEEDED, True, 300  # 5 min cooldown for quota
            return ErrorCategory.RATE_LIMIT_EXCEEDED, True, 60  # 1 min cooldown for burst rate limit
        if status_code == 500:
            return ErrorCategory.SERVER_ERROR, True, 45
        if status_code == 502:
            return ErrorCategory.BAD_GATEWAY, True, 45
        if status_code == 503:
            return ErrorCategory.SERVICE_UNAVAILABLE, True, 60
        if status_code == 504:
            return ErrorCategory.GATEWAY_TIMEOUT, True, 45

        # Check for context length in response text
        if any(w in lower_txt for w in ("maximum context length", "token limit", "too many tokens")):
            return ErrorCategory.CONTEXT_LENGTH_EXCEEDED, False, 0  # Do not switch provider for oversized prompt

        if status_code >= 400:
            return ErrorCategory.UNKNOWN_ERROR, True, 30

        return ErrorCategory.UNKNOWN_ERROR, False, 0

    @staticmethod
    def classify_exception(exc: Exception) -> Tuple[ErrorCategory, bool, int]:
        """
        Classify client-side network and request exceptions.
        Returns: (ErrorCategory, should_retry_next_provider, suggested_cooldown_seconds)
        """
        exc_str = str(exc).lower()
        exc_name = exc.__class__.__name__.lower()

        if "timeout" in exc_name or "timeout" in exc_str:
            return ErrorCategory.NETWORK_TIMEOUT, True, 30
        if any(w in exc_str for w in ("dns", "getaddrinfo", "name resolution", "connecterror", "connection refused")):
            return ErrorCategory.NETWORK_CONNECTION_ERROR, True, 45
        if "ssl" in exc_str or "tls" in exc_str or "certificate" in exc_str:
            return ErrorCategory.NETWORK_CONNECTION_ERROR, True, 60

        return ErrorCategory.UNKNOWN_ERROR, True, 15
