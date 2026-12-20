"""Side services get a real time limit, also while their name cannot be looked up."""
from __future__ import annotations

import threading
import time

from app.api.routes import health
from app.core.bounded import Bounded
from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient


def test_slow_call_returns_the_default_in_time():
    release = threading.Event()
    t = time.monotonic()
    assert Bounded("t", 1).run(0.1, lambda: release.wait(5) and "late", "default") == "default"
    assert time.monotonic() - t < 1
    release.set()


def test_fast_call_returns_its_own_result():
    assert Bounded("t", 1).run(1, lambda: "done", "default") == "done"


def test_waiting_call_is_cancelled_when_its_time_is_up():
    release, ran = threading.Event(), []
    b = Bounded("t", 1)
    b.start(0.05, lambda: release.wait(5), None)
    assert b.run(0.05, lambda: ran.append(1), "default") == "default"
    release.set()
    b._pool.shutdown(wait=True)
    assert ran == []


def test_readiness_is_quick_while_both_side_services_hang(monkeypatch):
    release = threading.Event()
    monkeypatch.setattr(health, "PROBE_SECONDS", 0.2)
    monkeypatch.setattr(health, "_probe_queue", lambda _url: release.wait(5) and ("up", "up"))
    monkeypatch.setattr(health, "_probe_clamav", lambda _host, _port: release.wait(5) and "up")

    class Engine:  # a database that answers
        def connect(self):
            return self

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

        def execute(self, _sql):
            return None

    app = create_app(Settings(env="test"), engine=Engine())
    t = time.monotonic()
    r = TestClient(app).get("/health/ready")
    took = time.monotonic() - t
    release.set()
    assert r.status_code == 200 and took < 1.5
    assert r.json() == {"status": "degraded", "database": "up", "queue": "down", "scanner": "down",
                        "worker": "down"}
