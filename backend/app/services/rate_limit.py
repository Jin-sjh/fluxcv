"""In-process rate limiters for the auth endpoints.

State lives in process memory only (single worker in production, see
deploy/docker-compose.yml). A restart clears all counters; the PostgreSQL
migration can replace the storage later without changing the call sites.
"""

from __future__ import annotations

import math
import threading
import time
from typing import Callable, Dict, List, Optional


def _positive_seconds(seconds: float) -> int:
    """Round a wait up to a positive whole number of seconds."""
    return max(1, int(math.ceil(seconds)))


class LoginLockoutLimiter:
    """Counts failed logins in a sliding window and locks the key at the threshold."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        # key -> {"failures": [timestamp, ...], "locked_until": float}
        self._state: Dict[str, Dict[str, object]] = {}

    def _prune(self, entry: Dict[str, object], now: float, window_seconds: float) -> None:
        failures = entry["failures"]
        cutoff = now - window_seconds
        entry["failures"] = [stamp for stamp in failures if stamp > cutoff]

    def retry_after(self, key: str) -> int:
        """Seconds the key is still locked, or 0 when not locked."""
        now = self._clock()
        with self._lock:
            entry = self._state.get(key)
            if entry is None:
                return 0
            locked_until = float(entry["locked_until"])
            if locked_until > now:
                return _positive_seconds(locked_until - now)
            self._prune(entry, now, float(entry.get("window", 0.0)))
            if not entry["failures"]:
                self._state.pop(key, None)
            return 0

    def record_failure(
        self,
        key: str,
        max_failures: int,
        window_seconds: float,
        lockout_seconds: float,
    ) -> int:
        """Record one failure; return the lock duration when the threshold is reached, else 0."""
        now = self._clock()
        with self._lock:
            entry = self._state.get(key)
            if entry is None:
                entry = {"failures": [], "locked_until": 0.0, "window": window_seconds}
                self._state[key] = entry
            entry["window"] = window_seconds
            locked_until = float(entry["locked_until"])
            if locked_until > now:
                return _positive_seconds(locked_until - now)
            self._prune(entry, now, window_seconds)
            failures: List[float] = entry["failures"]  # type: ignore[assignment]
            failures.append(now)
            if len(failures) >= max_failures:
                entry["failures"] = []
                entry["locked_until"] = now + lockout_seconds
                return _positive_seconds(lockout_seconds)
            return 0

    def reset(self, key: str) -> None:
        with self._lock:
            self._state.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._state.clear()


class SlidingWindowLimiter:
    """Records timestamped events per key and rejects events over the limit."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._events: Dict[str, List[float]] = {}
        self._last_purge = 0.0

    def _purge_stale(self, now: float, window_seconds: float) -> None:
        # Lazy cleanup so idle keys do not accumulate forever.
        if now - self._last_purge < window_seconds:
            return
        self._last_purge = now
        cutoff = now - window_seconds
        for key in list(self._events):
            events = [stamp for stamp in self._events[key] if stamp > cutoff]
            if events:
                self._events[key] = events
            else:
                self._events.pop(key, None)

    def acquire(self, key: str, limit: int, window_seconds: float) -> int:
        """Record an attempt when under the limit; return 0 or the wait in seconds."""
        now = self._clock()
        with self._lock:
            self._purge_stale(now, window_seconds)
            cutoff = now - window_seconds
            events = [stamp for stamp in self._events.get(key, []) if stamp > cutoff]
            if len(events) >= limit:
                self._events[key] = events
                return _positive_seconds(events[0] + window_seconds - now)
            events.append(now)
            self._events[key] = events
            return 0

    def reset(self, key: str) -> None:
        with self._lock:
            self._events.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._events.clear()
            self._last_purge = 0.0


login_limiter = LoginLockoutLimiter()
register_limiter = SlidingWindowLimiter()


def clear_limiters() -> None:
    """Reset all auth rate-limit state (used by tests)."""
    login_limiter.clear()
    register_limiter.clear()


__all__ = [
    "LoginLockoutLimiter",
    "SlidingWindowLimiter",
    "login_limiter",
    "register_limiter",
    "clear_limiters",
]
