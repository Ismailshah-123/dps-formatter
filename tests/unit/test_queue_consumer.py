from __future__ import annotations

import uuid
from types import SimpleNamespace

from apps.worker_docx import consumer


class FakeRedis:
    def __init__(self, deliveries=1):
        self.deliveries = deliveries
        self.acks = []
        self.dead = []

    def xpending_range(self, *_args, **_kwargs):
        return [{"times_delivered": self.deliveries}]

    def xadd(self, stream, fields):
        self.dead.append((stream, fields))
        return "1-0"

    def xack(self, stream, group, message_id):
        self.acks.append((stream, group, message_id))
        return 1


def _payload():
    return {"tenant_id": str(uuid.uuid4()), "job_id": str(uuid.uuid4())}


def test_handle_message_acks_terminal_job(monkeypatch):
    client = FakeRedis()
    monkeypatch.setattr(consumer, "process_job", lambda *_args: {"status": "complete"})
    result = consumer.handle_message(client, object(), SimpleNamespace(), "3-0", _payload())
    assert result == "acked"
    assert client.acks == [(consumer.STREAM, consumer.GROUP, "3-0")]
    assert not client.dead


def test_handle_message_keeps_transient_failure_pending(monkeypatch):
    client = FakeRedis(deliveries=2)
    monkeypatch.setattr(consumer, "process_job", lambda *_args: (_ for _ in ()).throw(ConnectionError()))
    monkeypatch.setattr(consumer.time, "sleep", lambda *_args: None)
    result = consumer.handle_message(client, object(), SimpleNamespace(), "4-0", _payload())
    assert result == "retry"
    assert not client.acks and not client.dead


def test_handle_message_dead_letters_after_retry_limit(monkeypatch):
    client = FakeRedis(deliveries=consumer.MAX_DELIVERIES)
    monkeypatch.setattr(consumer, "process_job", lambda *_args: (_ for _ in ()).throw(ConnectionError()))
    result = consumer.handle_message(client, object(), SimpleNamespace(), "5-0", _payload())
    assert result == "dead_letter"
    assert client.acks == [(consumer.STREAM, consumer.GROUP, "5-0")]
    assert client.dead[0][0] == consumer.DEAD_LETTER_STREAM
    assert "reason_code" in client.dead[0][1]


def test_invalid_message_is_dead_lettered_without_payload_copy():
    client = FakeRedis()
    result = consumer.handle_message(client, object(), SimpleNamespace(), "6-0", {"secret": "never-copy"})
    assert result == "dead_letter"
    fields = client.dead[0][1]
    assert fields["reason_code"] == "INVALID_QUEUE_MESSAGE"
    assert "secret" not in fields


# ------------------------------------------------------------------ outages and stopping
class QueueDown(Exception):
    """Stands for redis.exceptions.RedisError."""


class LoopRedis(FakeRedis):
    """Queue double that records calls and serves the given messages."""

    def __init__(self, messages=()):
        super().__init__()
        self.messages = list(messages)
        self.calls = []
        self.down = False

    def _call(self, name):
        if self.down:
            raise QueueDown(name)
        self.calls.append(name)

    def ping(self):
        self._call("ping")

    def set(self, _key, value, ex=None):
        self._call(f"beat:{value}")

    def xgroup_create(self, *_a, **_k):
        self._call("group")

    def xautoclaim(self, *_a, **_k):
        self._call("claim")
        return ("0-0", [], [])

    def xreadgroup(self, *_a, **_k):
        self._call("read")
        return [("s", [self.messages.pop(0)])] if self.messages else []


def _loop(monkeypatch, tmp_path, client):
    from apps.worker_docx import heartbeat

    monkeypatch.setattr(heartbeat, "HEARTBEAT_FILE", tmp_path / "beat")
    relays = []
    monkeypatch.setattr(consumer, "maintenance_cycle", lambda *_a: relays.append(1))
    state = consumer.LoopState()
    return state, relays, lambda: consumer.run_once(client, object(), SimpleNamespace(), "c1", state)


def test_round_marks_busy_while_a_paper_is_processed(monkeypatch, tmp_path):
    client = LoopRedis([("7-0", _payload())])
    seen = []
    monkeypatch.setattr(consumer, "process_job",
                        lambda *_a: seen.append(client.calls[-1]) or {"status": "complete"})
    _state, _relays, once = _loop(monkeypatch, tmp_path, client)
    once()
    assert seen == ["beat:busy"] and client.calls[-1] == "beat:idle"
    assert [a[2] for a in client.acks] == ["7-0"]


def test_outage_reconnects_and_relays_at_once_without_spending_attempts(monkeypatch, tmp_path):
    import pytest

    client = LoopRedis()
    state, relays, once = _loop(monkeypatch, tmp_path, client)
    once()
    once()
    assert len(relays) == 1  # second round: not due yet
    client.down = True
    state.last_relay = float("-inf")  # maintenance is due during the outage
    with pytest.raises(QueueDown):
        once()
    assert len(relays) == 1  # the relay did not run, so no outbox attempt was used up
    client.down, state.connected = False, False
    client.calls.clear()
    once()
    assert client.calls[:2] == ["ping", "group"] and len(relays) == 2


def test_stop_request_leaves_remaining_deliveries_pending(monkeypatch, tmp_path):
    client = LoopRedis()
    state, _relays, _once = _loop(monkeypatch, tmp_path, client)
    done = []

    def process(_engine, _settings, _tenant, job_id):
        done.append(job_id)
        state.stop = True  # SIGTERM arrives while the first paper is processed
        return {"status": "complete"}

    monkeypatch.setattr(consumer, "process_job", process)
    consumer._deliver(client, object(), SimpleNamespace(), state, [("1-0", _payload()), ("2-0", _payload())])
    assert len(done) == 1 and [a[2] for a in client.acks] == ["1-0"]


def test_unknown_delivery_count_never_dead_letters(monkeypatch):
    client = FakeRedis()
    client.xpending_range = lambda *_a, **_k: (_ for _ in ()).throw(ConnectionError())
    monkeypatch.setattr(consumer, "process_job", lambda *_a: (_ for _ in ()).throw(ConnectionError()))
    assert consumer.handle_message(client, object(), SimpleNamespace(), "8-0", _payload()) == "retry"
    assert not client.acks and not client.dead


def test_failed_ack_is_raised_for_reconnect_not_counted_as_a_failed_paper(monkeypatch):
    import pytest

    client = FakeRedis()
    client.xack = lambda *_a: (_ for _ in ()).throw(QueueDown())
    monkeypatch.setattr(consumer, "process_job", lambda *_a: {"status": "complete"})
    with pytest.raises(QueueDown):
        consumer.handle_message(client, object(), SimpleNamespace(), "9-0", _payload())
    assert not client.dead


def test_reconnect_delay_is_bounded():
    assert [consumer.reconnect_delay(n) for n in (1, 2, 3, 4, 5, 50)] == [1, 2, 4, 8, 15, 15]
