from collections import defaultdict, deque
import threading
import time

from app.config import get_settings


class SlidingWindowRateLimiter:
    """Thread-safe sliding window rate limiter keyed by IP and per-widget."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._ip_hits: dict[str, deque[float]] = defaultdict(deque)
        self._widget_hits: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, bucket: deque[float], cutoff: float) -> None:
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

    def check_and_record(self, client_ip: str, widget_id: str) -> tuple[bool, int]:
        settings = get_settings()
        window = float(settings.RATE_LIMIT_WINDOW_SECONDS)
        ip_max = settings.RATE_LIMIT_IP_MAX
        widget_max = settings.RATE_LIMIT_WIDGET_MAX
        now = time.monotonic()
        cutoff = now - window

        with self._lock:
            ip_bucket = self._ip_hits[client_ip]
            self._prune(ip_bucket, cutoff)
            if len(ip_bucket) >= ip_max:
                retry_after = max(1, int(window - (now - ip_bucket[0])) + 1)
                return False, retry_after

            widget_key = f"{client_ip}:{widget_id}"
            widget_bucket = self._widget_hits[widget_key]
            self._prune(widget_bucket, cutoff)
            if len(widget_bucket) >= widget_max:
                retry_after = max(1, int(window - (now - widget_bucket[0])) + 1)
                return False, retry_after

            ip_bucket.append(now)
            widget_bucket.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._ip_hits.clear()
            self._widget_hits.clear()


rate_limiter = SlidingWindowRateLimiter()
