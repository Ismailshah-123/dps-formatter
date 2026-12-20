"""Worker heartbeat file/key, healthcheck limits and the hard time limit of one paper."""
from __future__ import annotations

import os
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from apps.worker_docx import heartbeat, process_job

ROOT = Path(__file__).resolve().parents[2]


class FakeRedis:
    def __init__(self):
        self.calls = []

    def set(self, key, value, ex=None):
        self.calls.append((key, value, ex))


def test_beat_writes_file_and_expiring_key(tmp_path):
    client, path = FakeRedis(), tmp_path / "beat"
    heartbeat.beat(client, "idle", path)
    assert client.calls == [(heartbeat.HEARTBEAT_KEY, "idle", heartbeat.IDLE_LIMIT_SECONDS)]
    assert heartbeat.check(path)[0] is True
    assert [p.name for p in tmp_path.iterdir()] == ["beat"]


@pytest.mark.parametrize("state", ["idle", "busy"])
def test_old_heartbeat_is_unhealthy_only_past_its_own_limit(tmp_path, state):
    path = tmp_path / "beat"
    path.write_text(f"{state} 1000", encoding="ascii")
    limit = heartbeat.LIMITS[state]
    assert heartbeat.check(path, now=1000 + limit)[0] is True
    healthy, why = heartbeat.check(path, now=1001 + limit)
    assert healthy is False and state in why


def test_missing_or_broken_heartbeat_is_unhealthy(tmp_path):
    path = tmp_path / "beat"
    assert heartbeat.check(path) == (False, "no heartbeat yet")
    for bad in ("", "idle", "sleeping 1000", "idle soon"):
        path.write_text(bad, encoding="ascii")
        assert heartbeat.check(path) == (False, "unreadable heartbeat")


def test_healthcheck_command_exit_codes(tmp_path):
    path = tmp_path / "beat"
    env = {**os.environ, "EXAM_WORKER_HEARTBEAT_FILE": str(path), "PYTHONPATH": str(ROOT)}
    cmd = [sys.executable, "-m", "apps.worker_docx.heartbeat"]
    assert subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True).returncode == 1
    heartbeat.beat(FakeRedis(), "idle", path)
    assert subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True).returncode == 0


def test_lease_outlives_the_longest_possible_paper():
    assert process_job.LEASE_SECONDS >= 2 * heartbeat.JOB_TIMEOUT_SECONDS
    assert heartbeat.LIMITS["busy"] > heartbeat.JOB_TIMEOUT_SECONDS


def test_api_reads_the_same_heartbeat_key():
    from app.api.routes import health

    assert health.WORKER_HEARTBEAT_KEY == heartbeat.HEARTBEAT_KEY


@pytest.mark.skipif(not hasattr(signal, "alarm"), reason="POSIX timers (run in the Linux containers/CI)")
def test_time_limit_ends_a_process_stuck_in_c_code():
    # A regular expression with exponential backtracking holds the interpreter lock, so no
    # Python-level timeout could stop it.
    code = ("import re\nfrom apps.worker_docx.heartbeat import job_time_limit\n"
            "with job_time_limit(1):\n    re.match(r'(a+)+$', 'a' * 60 + 'b')\n")
    p = subprocess.run([sys.executable, "-c", code], cwd=ROOT, timeout=20,
                       env={**os.environ, "PYTHONPATH": str(ROOT)})
    assert p.returncode == -signal.SIGALRM
