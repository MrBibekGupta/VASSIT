"""
Circuit Breaker and Health Tracking Engine for VA Assist.
Tracks per-credential and per-model failure counts, applies exponential backoff,
manages cooldown periods, and performs automatic recovery.
"""

from __future__ import annotations

import time
import threading
from typing import Dict, Any, Optional
from dataclasses import dataclass


@dataclass
class CircuitState:
    target_id: str
    consecutive_failures: int = 0
    total_failures: int = 0
    total_successes: int = 0
    last_failure_time: float = 0.0
    last_success_time: float = 0.0
    cooldown_until: float = 0.0
    last_error_category: str = ""
    is_healthy: bool = True


class CircuitBreaker:
    """Thread-safe circuit breaker with exponential backoff and automatic recovery."""

    def __init__(self, failure_threshold: int = 2, base_cooldown: float = 30.0, max_cooldown: float = 3600.0):
        self.failure_threshold = failure_threshold
        self.base_cooldown = base_cooldown
        self.max_cooldown = max_cooldown
        self._states: Dict[str, CircuitState] = {}
        self._lock = threading.Lock()

    def _get_state(self, target_id: str) -> CircuitState:
        if target_id not in self._states:
            self._states[target_id] = CircuitState(target_id=target_id)
        return self._states[target_id]

    def is_available(self, target_id: str) -> bool:
        """Check if target (account/model) is healthy and not in cooldown."""
        with self._lock:
            state = self._get_state(target_id)
            now = time.time()
            if state.cooldown_until > now:
                return False
            # Cooldown expired, tentatively open for trial
            return True

    def record_success(self, target_id: str) -> None:
        """Register a successful request and reset consecutive failure count."""
        with self._lock:
            state = self._get_state(target_id)
            state.consecutive_failures = 0
            state.total_successes += 1
            state.last_success_time = time.time()
            state.cooldown_until = 0.0
            state.is_healthy = True

    def record_failure(self, target_id: str, error_category: str = "", suggested_cooldown: Optional[float] = None) -> float:
        """Register a failure, calculate exponential backoff, and set cooldown period."""
        with self._lock:
            state = self._get_state(target_id)
            state.consecutive_failures += 1
            state.total_failures += 1
            state.last_failure_time = time.time()
            state.last_error_category = error_category

            # Determine cooldown duration
            if suggested_cooldown and suggested_cooldown > 0:
                cooldown = suggested_cooldown
            else:
                exponent = min(state.consecutive_failures - 1, 5)
                cooldown = min(self.base_cooldown * (2 ** exponent), self.max_cooldown)

            state.cooldown_until = state.last_failure_time + cooldown
            state.is_healthy = False
            return cooldown

    def get_status_summary(self) -> Dict[str, Any]:
        """Return non-sensitive status report for all tracked targets."""
        with self._lock:
            now = time.time()
            summary = {}
            for target_id, s in self._states.items():
                in_cooldown = s.cooldown_until > now
                remaining = max(0.0, s.cooldown_until - now)
                summary[target_id] = {
                    "is_healthy": s.is_healthy and not in_cooldown,
                    "in_cooldown": in_cooldown,
                    "cooldown_remaining_sec": round(remaining, 1),
                    "consecutive_failures": s.consecutive_failures,
                    "total_successes": s.total_successes,
                    "total_failures": s.total_failures,
                    "last_error": s.last_error_category,
                }
            return summary


CIRCUIT_BREAKER = CircuitBreaker()
