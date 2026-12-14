from __future__ import annotations

import pytest

from apps.worker_docx.queueing import MAX_OUTBOX_ATTEMPTS, retry_delay_seconds


def test_outbox_backoff_is_exponential_and_bounded():
    assert retry_delay_seconds(1) == 2
    assert retry_delay_seconds(2) == 4
    assert retry_delay_seconds(5) == 32
    assert retry_delay_seconds(99) == 900


def test_outbox_attempt_limit_is_bounded():
    assert MAX_OUTBOX_ATTEMPTS == 12


@pytest.mark.parametrize("value", [0, -1, 1001])
def test_relay_rejects_invalid_batch_limit(value):
    from apps.worker_docx.queueing import publish_tenant_outbox

    with pytest.raises(ValueError):
        publish_tenant_outbox(object(), object(), __import__("uuid").uuid4(), limit=value)
