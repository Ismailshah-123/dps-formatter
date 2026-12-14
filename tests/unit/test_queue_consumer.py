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
