"""Sliding-window limiter: blocks after the limit, recovers after the window, hashes keys."""
import pytest
from app.core.errors import AppError
from app.core.ratelimit import SlidingWindowLimiter


def test_blocks_after_limit_and_recovers():
    lim = SlidingWindowLimiter()
    for i in range(3):
        lim.hit("k", 3, 60, now=100.0 + i)
    with pytest.raises(AppError) as exc:
        lim.hit("k", 3, 60, now=103.0)
    assert exc.value.status == 429 and exc.value.code == "RATE_LIMITED"
    lim.hit("k", 3, 60, now=161.0)  # oldest hit left the window


def test_keys_are_independent_and_not_stored_in_clear():
    lim = SlidingWindowLimiter()
    lim.hit("login:teacher@school.example", 1, 60, now=0)
    lim.hit("login:other@school.example", 1, 60, now=0)
    assert all("@" not in k for k in lim._hits)


def test_eviction_bounds_memory():
    lim = SlidingWindowLimiter(max_keys=10)
    for i in range(50):
        lim.hit(f"k{i}", 5, 1, now=float(i))
    assert len(lim._hits) <= 10
