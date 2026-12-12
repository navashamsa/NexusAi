"""Small, dependency-free request rate limiter for operational mutations."""

from collections import defaultdict, deque
from threading import Lock
from time import monotonic


class RequestRateLimiter:
    """Track bounded request timestamps per caller key in a sliding window."""

    def __init__(self):
        self._requests: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def allow(self, key: str, limit: int, window_seconds: float) -> tuple[bool, int]:
        now = monotonic()
        cutoff = now - window_seconds
        with self._lock:
            timestamps = self._requests[key]
            while timestamps and timestamps[0] <= cutoff:
                timestamps.popleft()
            if len(timestamps) >= limit:
                retry_after = max(1, int(timestamps[0] + window_seconds - now))
                return False, retry_after
            timestamps.append(now)
            return True, 0

    def reset(self):
        with self._lock:
            self._requests.clear()


request_rate_limiter = RequestRateLimiter()
