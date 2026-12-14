"""Mailer: off without SMTP settings; delivers a plain-text message to a local SMTP sink.
Synthetic addresses only; no network beyond 127.0.0.1."""
from __future__ import annotations

import socket
import threading

from app.core.config import Settings
from app.core.mailer import mail_enabled, send_mail


def _sink() -> tuple[int, list[bytes], threading.Thread]:
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]
    received: list[bytes] = []

    def serve() -> None:
        conn, _ = srv.accept()
        f = conn.makefile("rb")
        conn.sendall(b"220 sink\r\n")
        data_mode = False
        while True:
            line = f.readline()
            if not line:
                break
            if data_mode:
                if line == b".\r\n":
                    data_mode = False
                    conn.sendall(b"250 ok\r\n")
                else:
                    received.append(line)
                continue
            cmd = line[:4].upper()
            if cmd in (b"EHLO", b"HELO"):
                conn.sendall(b"250 sink\r\n")
            elif cmd == b"DATA":
                data_mode = True
                conn.sendall(b"354 go\r\n")
            elif cmd == b"QUIT":
                conn.sendall(b"221 bye\r\n")
                break
            else:
                conn.sendall(b"250 ok\r\n")
        conn.close()
        srv.close()

    t = threading.Thread(target=serve, daemon=True)
    t.start()
    return port, received, t


def test_mail_off_without_host():
    s = Settings(env="test")
    assert mail_enabled(s) is False
    assert send_mail(s, "a@example.test", "subject", "body") is False


def test_mail_delivered_to_local_sink():
    port, received, t = _sink()
    s = Settings(env="test", smtp_host="127.0.0.1", smtp_port=port, smtp_from="noreply@example.test",
                 smtp_security="none")
    assert send_mail(s, "teacher@example.test", "Paper ready", "Open it here: http://web.test/jobs/1") is True
    t.join(5)
    text = b"".join(received).decode()
    assert "To: teacher@example.test" in text and "Subject: Paper ready" in text
    assert "http://web.test/jobs/1" in text


def test_mail_failure_is_contained():
    s = Settings(env="test", smtp_host="127.0.0.1", smtp_port=1, smtp_from="noreply@example.test",
                 smtp_security="none")
    assert send_mail(s, "x@example.test", "s", "b") is False


def test_production_rejects_plaintext_smtp():
    s = Settings(env="production", smtp_host="mail.example.test", smtp_security="none")
    assert any("SMTP" in p for p in s.validate_for_production())
