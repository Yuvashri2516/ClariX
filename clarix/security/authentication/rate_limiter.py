"""Configurable thread-safe sliding-window rate limiter for login attempts.

NOTE: This in-process limiter protects single-process hackathon deployments.
Multi-worker production deployments must replace this with a shared store (e.g., Redis).
"""

from __future__ import annotations

import threading
import time
from collections import deque


class LoginRateLimiter:
    """Enforces max failed or attempted logins within a rolling time window."""

    def __init__(self, *, max_attempts: int = 10, window_seconds: int = 60) -> None:
        self._max_attempts = max(1, max_attempts)
        self._window_seconds = max(1, window_seconds)
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    def _prune(self, bucket: deque[float], now: float) -> None:
        cutoff = now - self._window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

    def check_allowed(self, key: str) -> tuple[bool, int]:
        """Return ``(allowed, retry_after_seconds)`` without recording an attempt."""
        now = time.monotonic()
        with self._lock:
            bucket = self._buckets.get(key)
            if not bucket:
                return True, 0
            self._prune(bucket, now)
            if not bucket:
                del self._buckets[key]
                return True, 0
            if len(bucket) >= self._max_attempts:
                retry_after = max(1, int(self._window_seconds - (now - bucket[0])) + 1)
                return False, retry_after
            return True, 0

    def record_failure(self, key: str) -> None:
        """Record a failed login attempt for ``key``."""
        now = time.monotonic()
        with self._lock:
            bucket = self._buckets.setdefault(key, deque())
            self._prune(bucket, now)
            bucket.append(now)

    def clear(self, key: str) -> None:
        """Reset rate-limit state after a successful login."""
        with self._lock:
            self._buckets.pop(key, None)
