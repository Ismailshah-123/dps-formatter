"""Worker heartbeat and limits: shows from outside that the formatting worker really works.

Purpose: the worker writes a heartbeat after every queue round trip, in two places:
  * a small file in the container's /tmp, read by ``python -m apps.worker_docx.heartbeat``
    (the Compose healthcheck; exit 0 healthy, 1 not);
  * a Redis key with an expiry, read by the API's ``/health/ready`` ("worker": up/down).
States: ``idle`` (waiting for papers, must be renewed within IDLE_LIMIT_SECONDS) and ``busy``
(formatting one paper, allowed for as long as a paper may take plus a margin).
``job_time_limit`` ends the whole process when one paper runs longer than
EXAM_JOB_TIMEOUT_SECONDS. The operating system does it (SIGALRM, default action), so it works
even while Python is stuck inside C code. Docker then restarts the worker, the other papers
continue, and the paper that hung is failed by the lease recovery. It needs ``init: true`` in
Compose: Linux ignores this signal for process number 1 of a container.
Security: holds a state word and a time only; no paper, user or tenant data.
Used by: consumer, process_job (limits), docker-compose.yml. Standard library only, so the
healthcheck starts fast. Tests: tests/unit/test_worker_heartbeat.py, scripts/release_gate.py.
"""
from __future__ import annotations

import os
import signal
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

JOB_TIMEOUT_SECONDS = max(10, int(os.environ.get("EXAM_JOB_TIMEOUT_SECONDS", "300")))
IDLE_LIMIT_SECONDS = 60
LIMITS = {"idle": IDLE_LIMIT_SECONDS, "busy": JOB_TIMEOUT_SECONDS + IDLE_LIMIT_SECONDS}
HEARTBEAT_FILE = Path(os.environ.get("EXAM_WORKER_HEARTBEAT_FILE", "/tmp/worker-heartbeat"))  # noqa: S108 - private tmpfs of the container
# The API reads the same key (apps/api/app/api/routes/health.py).
HEARTBEAT_KEY = "examformatter:worker:heartbeat"


def beat(client: Any, state: str, path: Path | None = None) -> None:
    """Record ``state`` now. A Redis error is passed on: the caller reconnects."""
    limit = LIMITS[state]
    client.set(HEARTBEAT_KEY, state, ex=limit)
    target = path or HEARTBEAT_FILE
    tmp = target.with_suffix(".new")
    tmp.write_text(f"{state} {time.time():.0f}", encoding="ascii")
    tmp.replace(target)  # the healthcheck never reads a half-written file


def check(path: Path | None = None, now: float | None = None) -> tuple[bool, str]:
    """(healthy, reason) from the heartbeat file."""
    try:
        state, stamp = (path or HEARTBEAT_FILE).read_text(encoding="ascii").split()
        age = (time.time() if now is None else now) - float(stamp)
        limit = LIMITS[state]
    except FileNotFoundError:
        return False, "no heartbeat yet"
    except (OSError, ValueError, KeyError):
        return False, "unreadable heartbeat"
    if age > limit:
        return False, f"{state} heartbeat is {age:.0f} s old (limit {limit} s)"
    return True, f"{state}, {max(0.0, age):.0f} s ago"


@contextmanager
def job_time_limit(seconds: int = JOB_TIMEOUT_SECONDS) -> Iterator[None]:
    """End this process if the block runs longer than ``seconds`` (POSIX; no limit on Windows
    development machines, where the worker is not deployed)."""
    if not hasattr(signal, "alarm"):
        yield
        return
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)


if __name__ == "__main__":
    healthy, why = check()
    print(why)
    sys.exit(0 if healthy else 1)
