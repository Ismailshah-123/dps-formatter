"""Background e-mail dispatcher for the API process.

Purpose: every ``INTERVAL`` seconds, send queued notification e-mails for all active tenants
(``notifications.dispatch_pending_emails``). Runs in one daemon thread per API process and only
when SMTP is configured. Rows are claimed with SKIP LOCKED, so multiple API replicas are safe.
Failures are logged by error type only and retried up to MAX_EMAIL_ATTEMPTS.
"""
from __future__ import annotations

import logging
import threading

from sqlalchemy import text
from sqlalchemy.engine import Engine

from .core.config import Settings
from .notifications import dispatch_pending_emails

log = logging.getLogger("exam.mail_dispatch")
INTERVAL = 20.0


def run_once(engine: Engine, settings: Settings) -> int:
    with engine.connect() as conn:
        tenant_ids = [r[0] for r in conn.execute(text("SELECT active_tenant_ids()"))]
    return dispatch_pending_emails(engine, settings, tenant_ids)


def start_dispatcher(engine: Engine, settings: Settings) -> threading.Event:
    stop = threading.Event()

    def loop() -> None:
        while not stop.wait(INTERVAL):
            try:
                run_once(engine, settings)
            except Exception as exc:
                log.warning("mail dispatch cycle failed", extra={"ctx": {"error_type": type(exc).__name__}})

    threading.Thread(target=loop, name="mail-dispatcher", daemon=True).start()
    return stop
