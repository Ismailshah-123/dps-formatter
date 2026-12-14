"""Structured JSON logging with content redaction.

Purpose: logs must never contain exam content, credentials or tokens. A filter scrubs
known-sensitive keys and any value matching registered canary/secret patterns.
Security: defence in depth -- code must not log content; this layer catches mistakes.
Used by: main (setup), request middleware, workers.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any

SENSITIVE_KEYS = re.compile(
    r"(password|passwd|secret|token|authorization|cookie|api[_-]?key|text|content|body|"
    r"paragraph|filename|email)", re.IGNORECASE)
_REDACTED = "[REDACTED]"
_extra_patterns: list[re.Pattern[str]] = []


def register_redaction_pattern(pattern: str) -> None:
    """Register an extra regex to scrub from every log line (used by canary tests)."""
    _extra_patterns.append(re.compile(pattern))


def scrub(value: Any, key: str = "") -> Any:
    """Recursively redact sensitive keys and registered patterns."""
    if key and SENSITIVE_KEYS.search(key):
        return _REDACTED
    if isinstance(value, dict):
        return {k: scrub(v, str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [scrub(v) for v in value]
    if isinstance(value, str):
        out = value
        for pat in _extra_patterns:
            out = pat.sub(_REDACTED, out)
        return out
    return value


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "msg": scrub(record.getMessage()),
        }
        extra = getattr(record, "ctx", None)
        if isinstance(extra, dict):
            payload["ctx"] = scrub(extra)
        if record.exc_info:
            payload["exc_type"] = record.exc_info[0].__name__ if record.exc_info[0] else None
        return json.dumps(payload, default=str)


def setup_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())
