"""In-process sliding-window rate limiter for sign-in, bootstrap and activation (QA-010).

Purpose: slow down password guessing and token guessing from one client address and against
one account, on top of the per-user lockout already in the login route.
Interface: ``limiter.hit(key, limit, window_seconds)`` raises ``AppError(429)`` when exceeded.
Limits are deliberately small for a 5-10 user school deployment.
Backends: in-process by default, Redis when EXAM_REDIS_URL is configured (finding B6).
With the in-process backend only ONE API replica may run, because a second process starts
its own empty window and an attacker simply alternates between them. The Redis backend
counts in one place, so the limit holds however many replicas are running.
Keys are hashed, so client addresses and e-mail addresses are never stored in clear text.
Tests: tests/unit/test_ratelimit.py.
"""
from __future__ import annotations

import hashlib
import os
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


class RedisSlidingWindowLimiter:
    """The same window, counted in Redis so every API process shares it (finding B6).

    One sorted set per key, scored by time. The whole check-and-record runs as one Lua
    script, so two processes cannot both see "one under the limit" and both let a request
    through -- doing it with separate commands would reintroduce the hole in a new place.
    """

    #: KEYS[1] window key; ARGV: now, window seconds, limit, unique member.
    _SCRIPT = """
    local key, now, window = KEYS[1], tonumber(ARGV[1]), tonumber(ARGV[2])
    local limit, member = tonumber(ARGV[3]), ARGV[4]
    redis.call('ZREMRANGEBYSCORE', key, '-inf', now - window)
    if redis.call('ZCARD', key) >= limit then
      local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
      return {1, oldest[2]}
    end
    redis.call('ZADD', key, now, member)
    redis.call('EXPIRE', key, window)
    return {0, '0'}
    """

    def __init__(self, client: object, prefix: str = "rl:") -> None:
        self._client = client
        self._prefix = prefix
        self._script = client.register_script(self._SCRIPT)  # type: ignore[attr-defined]

    def hit(self, raw_key: str, limit: int, window_seconds: int, *,
            now: float | None = None) -> None:
        current = time.time() if now is None else now
        key = self._prefix + hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
        member = f"{current:.6f}:{os.getpid()}:{threading.get_ident()}"
        blocked, oldest = self._script(keys=[key],
                                       args=[current, window_seconds, limit, member])
        if int(blocked):
            try:
                age = current - float(oldest)
            except (TypeError, ValueError):
                age = 0.0
            retry = max(1, int(window_seconds - age))
            raise AppError(429, "RATE_LIMITED",
                           f"Too many attempts. Try again in about {retry} seconds")

    def reset(self) -> None:
        """Only for tests: drop every window this prefix owns."""
        for key in self._client.scan_iter(match=self._prefix + "*"):  # type: ignore[attr-defined]
            self._client.delete(key)  # type: ignore[attr-defined]


class Limiter:
    """What the routes import. The backend is chosen at start-up by ``configure``."""

    def __init__(self) -> None:
        self._backend: object = SlidingWindowLimiter()

    def configure(self, backend: object) -> None:
        self._backend = backend

    @property
    def backend(self) -> object:
        return self._backend

    def hit(self, raw_key: str, limit: int, window_seconds: int, *,
            now: float | None = None) -> None:
        self._backend.hit(raw_key, limit, window_seconds, now=now)  # type: ignore[attr-defined]

    def reset(self) -> None:
        self._backend.reset()  # type: ignore[attr-defined]


limiter = Limiter()


def configure_limiter(settings: object, client_factory: object = None) -> str:
    """Point the limiter at Redis when one is configured. Returns the backend's name.

    Falling back to the in-process window is deliberate: a developer running the API alone
    should not need Redis, and an unreachable Redis must not stop people signing in. The
    fallback is reported so a deployment can check which one it actually got.
    """
    url = getattr(settings, "redis_url", None)
    if not url:
        limiter.configure(SlidingWindowLimiter())
        return "in-process"
    try:
        if client_factory is None:
            import redis  # imported here: the engine and the tests do not need it
            client = redis.Redis.from_url(url)
        else:
            client = client_factory(url)  # type: ignore[operator]
        backend = RedisSlidingWindowLimiter(client)
        limiter.configure(backend)
        return "redis"
    except Exception:
        limiter.configure(SlidingWindowLimiter())
        return "in-process"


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
