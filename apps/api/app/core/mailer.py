"""Outgoing e-mail over SMTP (optional).

Purpose: deliver staff invitations, access links and paper notifications when the operator
configures EXAM_SMTP_HOST. With no host configured every call is a no-op returning False and
the UI tells administrators to share the link themselves.
Security/privacy: messages carry a display name, a paper label (the file name the uploader
chose) and an app link only; never exam text, never passwords. TLS (STARTTLS or implicit SSL)
is required in production. Delivery is best effort: failures are logged by error type only and
never break the request that triggered them.
Tests: tests/unit/test_mailer.py (local SMTP sink).
"""
from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage

from .config import Settings

log = logging.getLogger("exam.mailer")


def mail_enabled(settings: Settings) -> bool:
    return bool(settings.smtp_host and settings.smtp_from)


def send_mail(settings: Settings, to: str, subject: str, body: str) -> bool:
    """Send one plain-text message. Returns True only when the SMTP server accepted it."""
    if not mail_enabled(settings):
        return False
    msg = EmailMessage()
    msg["From"] = settings.smtp_from
    msg["To"] = to
    msg["Subject"] = subject[:150]
    msg.set_content(body)
    try:
        context = ssl.create_default_context()
        if settings.smtp_security == "ssl":
            client: smtplib.SMTP = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port,
                                                    timeout=15, context=context)
        else:
            client = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15)
        with client:
            if settings.smtp_security == "starttls":
                client.starttls(context=context)
            if settings.smtp_username:
                client.login(settings.smtp_username, settings.smtp_password)
            client.send_message(msg)
        return True
    except (OSError, smtplib.SMTPException) as exc:
        log.warning("mail delivery failed", extra={"ctx": {"error_type": type(exc).__name__}})
        return False


def app_link(settings: Settings, path: str) -> str:
    return settings.public_app_url.rstrip("/") + path
