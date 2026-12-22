"""Centralized per-API-key sliding-window rate limiter (30 req/min/key)."""

import hashlib
import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable


class PerKeyRateLimiter:
    """Thread-safe sliding-window rate limiter scoped per TMS API key."""

    def __init__(
        self,
        max_requests: int = 30,
        window_seconds: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._clock = clock
        self._sleeper = sleeper
        self._lock = threading.Lock()
        self._windows: dict[str, deque[float]] = defaultdict(deque)

    @staticmethod
    def _key_id(api_key: str) -> str:
        return hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:16]

    def acquire(self, api_key: str) -> None:
        """Block until a request slot is available for the given API key."""
        key_id = self._key_id(api_key)
        while True:
            wait_time = 0.0
            with self._lock:
                now = self._clock()
                dq = self._windows[key_id]
                cutoff = now - self.window_seconds
                while dq and dq[0] <= cutoff:
                    dq.popleft()
                if len(dq) < self.max_requests:
                    dq.append(now)
                    return
                wait_time = max(0.01, (dq[0] + self.window_seconds) - now)
            self._sleeper(wait_time)
