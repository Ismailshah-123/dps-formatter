"""In-process sliding-window rate limiter for sign-in, bootstrap and activation (QA-010).

Purpose: slow down password guessing and token guessing from one client address and against
one account, on top of the per-user lockout already in the login route.
Interface: ``limiter.hit(key, limit, window_seconds)`` raises ``AppError(429)`` when exceeded.
Limits are deliberately small for a 5-10 user school deployment.
Honest limit: state lives in one API process. Run a single API replica (as Compose does) or
replace this with a Redis-backed limiter before scaling out. Keys are hashed so client
addresses and e-mails are never kept in memory in clear text.
Tests: tests/unit/test_ratelimit.py.
"""
from __future__ import annotations

import hashlib
import threading
import time
from collections import deque

from .errors import AppError


class SlidingWindowLimiter:
    def __init__(self, max_keys: int = 10_000) -> None:
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()
        self._max_keys = max_keys

    @staticmethod
    def _key(raw: str) -> str:
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def hit(self, raw_key: str, limit: int, window_seconds: int, *, now: float | None = None) -> None:
        current = time.monotonic() if now is None else now
        key = self._key(raw_key)
        with self._lock:
            bucket = self._hits.get(key)
            if bucket is None:
                if len(self._hits) >= self._max_keys:
                    self._evict(current, window_seconds)
                bucket = self._hits.setdefault(key, deque())
            while bucket and current - bucket[0] >= window_seconds:
                bucket.popleft()
            if len(bucket) >= limit:
                retry = max(1, int(window_seconds - (current - bucket[0])))
                raise AppError(429, "RATE_LIMITED",
                               f"Too many attempts. Try again in about {retry} seconds")
            bucket.append(current)

    def _evict(self, now: float, window_seconds: int) -> None:
        for k in [k for k, b in self._hits.items() if not b or now - b[-1] >= window_seconds]:
            del self._hits[k]
        if len(self._hits) >= self._max_keys:  # still full: drop the oldest half
            for k in list(self._hits)[: self._max_keys // 2]:
                del self._hits[k]

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = SlidingWindowLimiter()


def client_address(request: object) -> str:
    """Best-effort client address. Behind the bundled nginx proxy, X-Real-IP is trusted
    only when EXAM_TRUST_PROXY_HEADERS=true (see core.config)."""
    settings = getattr(getattr(getattr(request, "app", None), "state", None), "settings", None)
    headers = getattr(request, "headers", {})
    if settings is not None and getattr(settings, "trust_proxy_headers", False):
        forwarded = headers.get("x-real-ip", "")
        if forwarded:
            return forwarded[:64]
    client = getattr(request, "client", None)
    return getattr(client, "host", "unknown") or "unknown"
