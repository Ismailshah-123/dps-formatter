"""Run a call to a side service with a real time limit.

Purpose: socket timeouts do not cover the name lookup. Asking for the name of a stopped
container takes about four seconds, which made ``/health/ready`` slower than the container
healthcheck allows and an upload wait while Redis was down. ``Bounded.run`` gives up after
``seconds`` whatever the call is doing and returns the given default.
The abandoned call may still finish in its thread, so only pass calls that are safe to complete
late or twice (probes, publishing an outbox row). A call that has not started yet is cancelled.
Used by: routes.health (probes), routes.uploads (fast publish). Tests: tests/unit/test_bounded.py.
"""
from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from typing import TypeVar

T = TypeVar("T")


class Bounded:
    def __init__(self, name: str, workers: int) -> None:
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix=name)

    def start(self, seconds: float, call: Callable[[], T], default: T) -> Callable[[], T]:
        """Begin now; the returned function waits for the result (at most ``seconds``)."""
        future = self._pool.submit(call)

        def result() -> T:
            try:
                return future.result(timeout=seconds)
            except FutureTimeout:
                future.cancel()
                return default
        return result

    def run(self, seconds: float, call: Callable[[], T], default: T) -> T:
        return self.start(seconds, call, default)()
