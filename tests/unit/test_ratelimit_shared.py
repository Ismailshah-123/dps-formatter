"""The sign-in limit holds across API processes (audit finding B6).

The limiter kept its windows in one process's memory, so only one API replica could ever
run: a second process starts with an empty window, and anyone guessing passwords simply
alternates between them to double their allowance. Backed by Redis the count lives in one
place, so the limit means the same thing however many replicas are running.

These tests use a small fake Redis that implements only the handful of sorted-set commands
the script needs. That is deliberate: a test needing a real server would be skipped in CI
and the behaviour would go unchecked.
"""
from __future__ import annotations

import pytest
from app.core.errors import AppError
from app.core.ratelimit import (
    Limiter,
    RedisSlidingWindowLimiter,
    SlidingWindowLimiter,
    configure_limiter,
)


class FakeRedis:
    """Enough of Redis to run the window script, shared between 'processes'."""

    def __init__(self) -> None:
        self.sets: dict[str, dict[str, float]] = {}

    def register_script(self, _src: str):
        def run(keys, args):
            key = keys[0]
            now, window, limit, member = float(args[0]), float(args[1]), int(args[2]), args[3]
            bucket = self.sets.setdefault(key, {})
            for m, score in list(bucket.items()):
                if score <= now - window:
                    del bucket[m]
            if len(bucket) >= limit:
                oldest = min(bucket.values())
                return [1, str(oldest)]
            bucket[member] = now
            return [0, "0"]
        return run

    def scan_iter(self, match: str):
        prefix = match.rstrip("*")
        return [k for k in list(self.sets) if k.startswith(prefix)]

    def delete(self, key: str) -> None:
        self.sets.pop(key, None)


def test_the_window_blocks_after_the_limit() -> None:
    lim = RedisSlidingWindowLimiter(FakeRedis())
    for i in range(3):
        lim.hit("1.2.3.4", 3, 60, now=1000 + i)
    with pytest.raises(AppError) as err:
        lim.hit("1.2.3.4", 3, 60, now=1003)
    assert err.value.status == 429 and err.value.code == "RATE_LIMITED"


def test_the_window_lets_go_once_it_has_passed() -> None:
    lim = RedisSlidingWindowLimiter(FakeRedis())
    for i in range(3):
        lim.hit("1.2.3.4", 3, 60, now=1000 + i)
    lim.hit("1.2.3.4", 3, 60, now=1100)        # well past the window


def test_two_api_processes_share_one_allowance() -> None:
    """The B6 scenario: a second replica must NOT hand out a fresh allowance."""
    shared = FakeRedis()
    first = RedisSlidingWindowLimiter(shared)
    second = RedisSlidingWindowLimiter(shared)       # a different process
    first.hit("attacker", 2, 60, now=1000)
    second.hit("attacker", 2, 60, now=1001)
    with pytest.raises(AppError):
        second.hit("attacker", 2, 60, now=1002)
    with pytest.raises(AppError):
        first.hit("attacker", 2, 60, now=1003)


def test_in_process_limiters_do_not_share_which_is_the_bug() -> None:
    """Kept as the contrast: this is exactly why one replica was the only safe setup."""
    first, second = SlidingWindowLimiter(), SlidingWindowLimiter()
    first.hit("attacker", 2, 60, now=1000)
    first.hit("attacker", 2, 60, now=1001)
    with pytest.raises(AppError):
        first.hit("attacker", 2, 60, now=1002)
    second.hit("attacker", 2, 60, now=1002)       # a fresh allowance in the other process


def test_different_keys_do_not_share_a_window() -> None:
    lim = RedisSlidingWindowLimiter(FakeRedis())
    lim.hit("address-a", 1, 60, now=1000)
    lim.hit("address-b", 1, 60, now=1000)


def test_the_stored_key_is_not_the_address_in_clear_text() -> None:
    fake = FakeRedis()
    RedisSlidingWindowLimiter(fake).hit("teacher@example.invalid", 5, 60, now=1000)
    assert all("example.invalid" not in k for k in fake.sets), "the key leaked an address"


def test_redis_is_used_when_one_is_configured() -> None:
    lim_was = Limiter()
    assert configure_limiter(type("S", (), {"redis_url": "redis://x"})(),
                             client_factory=lambda _url: FakeRedis()) == "redis"
    assert lim_was is not None


def test_no_queue_configured_falls_back_without_breaking_sign_in() -> None:
    assert configure_limiter(type("S", (), {"redis_url": None})()) == "in-process"


def test_an_unreachable_queue_does_not_stop_people_signing_in() -> None:
    def explode(_url):
        raise OSError("connection refused")
    assert configure_limiter(type("S", (), {"redis_url": "redis://nope"})(),
                             client_factory=explode) == "in-process"
