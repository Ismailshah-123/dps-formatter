"""In-app notifications and the e-mail outbox for paper and release events.

Purpose: tell the right people when a paper is ready, needs review, failed, waits for release,
or was released/rejected. ``notify`` runs inside the caller's tenant transaction (RLS applies)
and only writes rows; when the recipient wants e-mail the row is marked ``email_pending``.
``dispatch_pending_emails`` (run by the API process, which may reach SMTP) sends them later, so
the network-isolated worker never needs outbound access.
Recipients:
  * job.ready / job.ready_pending_release / job.needs_review / job.failed /
    release.approved / release.rejected -> uploader
  * release.pending -> organisation owners/admins and approvers of the paper's centre,
    excluding the uploader (separation of duties)
Privacy: a notification stores the paper label and a fixed sentence only; e-mails contain the
same plus a link, never exam text.
Tests: tests/integration/test_api_pg.py (release workflow, e-mail outbox).
"""
from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from .core.config import Settings
from .core.mailer import mail_enabled, send_mail
from .db.models import Job, Membership, Notification, User
from .db.session import tenant_session

log = logging.getLogger("exam.notifications")
MAX_EMAIL_ATTEMPTS = 5

MESSAGES = {
    "job.ready": "is formatted and verified",
    "job.ready_pending_release": "is verified and waiting for release approval",
    "job.needs_review": "needs manual review",
    "job.failed": "could not be processed",
    "release.pending": "is waiting for your release decision",
    "release.approved": "was released and can be downloaded",
    "release.rejected": "was not released",
}


def _title(kind: str, label: str) -> str:
    return f"“{label[:120]}” {MESSAGES[kind]}"


def release_reviewers(db: Session, job: Job) -> list[uuid.UUID]:
    q = (select(Membership.user_id).join(User, User.id == Membership.user_id)
         .where(User.status == "active",
                or_(Membership.role.in_(("org_owner", "org_admin")),
                    (Membership.role == "approver") & (Membership.centre_id == job.centre_id))))
    return sorted({u for u in db.scalars(q) if u != job.created_by})


def notify(db: Session, job: Job, kind: str, user_ids: list[uuid.UUID] | None = None) -> int:
    """Insert notifications for ``kind``; returns how many were created."""
    if kind not in MESSAGES:
        raise ValueError("unknown notification kind")
    if user_ids is None:
        user_ids = [job.created_by] if job.created_by else []
    title = _title(kind, job.label or "Paper")
    count = 0
    for uid in dict.fromkeys(user_ids):
        user = db.get(User, uid)
        wants_mail = bool(user and user.status == "active" and user.email_notifications)
        db.add(Notification(tenant_id=job.tenant_id, user_id=uid, job_id=job.id, kind=kind,
                            title=title, email_pending=wants_mail))
        count += 1
    return count


def dispatch_pending_emails(engine: Engine, settings: Settings, tenant_ids: list[uuid.UUID],
                            batch: int = 50) -> int:
    """Send queued notification e-mails for the given tenants. Returns the number sent.
    Rows are claimed with SKIP LOCKED so several API processes never send the same e-mail."""
    if not mail_enabled(settings):
        return 0
    sent = 0
    base = settings.public_app_url.rstrip("/")
    for tenant_id in tenant_ids:
        with tenant_session(engine, tenant_id) as db:
            rows = list(db.execute(
                select(Notification, User).join(User, User.id == Notification.user_id)
                .where(Notification.email_pending.is_(True))
                .order_by(Notification.created_at).limit(batch)
                .with_for_update(of=Notification, skip_locked=True)))
            for note, user in rows:
                if user.status != "active" or not user.email_notifications:
                    note.email_pending = False
                    continue
                link = f"{base}/jobs/{note.job_id}" if note.job_id else base
                ok = send_mail(settings, user.email, f"Exam Centre Formatter: {note.title}"[:150],
                               f"Hello {user.display_name},\n\nThe paper {note.title}.\n\n"
                               f"Open it here: {link}\n\nThis message contains no examination content.\n"
                               "You can turn these e-mails off under My account.\n")
                note.email_attempts += 1
                if ok:
                    note.email_pending = False
                    note.emailed_at = datetime.now(UTC)
                    sent += 1
                elif note.email_attempts >= MAX_EMAIL_ATTEMPTS:
                    note.email_pending = False
                    log.warning("notification e-mail abandoned", extra={"ctx": {"attempts": note.email_attempts}})
    return sent
