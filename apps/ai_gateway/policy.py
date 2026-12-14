"""Fail-closed per-tenant AI policy primitives."""
from __future__ import annotations

import time
from dataclasses import dataclass
from enum import Enum


class AIMode(str, Enum):  # noqa: UP042 - keeps str() == value on Python 3.12
    OFF = "off"
    PRIVATE = "private"
    MANAGED = "managed"


@dataclass(frozen=True)
class TenantAIPolicy:
    tenant_id: str
    mode: AIMode = AIMode.OFF
    consent_recorded: bool = False
    consent_terms_version: str | None = None
    consent_actor_id: str | None = None
    token_budget: int = 0
    allow_text_redaction: bool = True

    def permits_call(self) -> bool:
        return (
            self.mode != AIMode.OFF
            and self.consent_recorded
            and bool(self.consent_terms_version)
            and bool(self.consent_actor_id)
            and self.token_budget > 0
        )


class BudgetExceeded(RuntimeError):
    pass


class TokenBudget:
    """Process-local budget primitive; production must use an atomic tenant-scoped DB counter."""

    def __init__(self) -> None:
        self._used: dict[str, int] = {}

    def reserve(self, tenant_id: str, amount: int, limit: int) -> None:
        if amount < 0 or limit < 0:
            raise ValueError("budget values must be non-negative")
        current = self._used.get(tenant_id, 0)
        if current + amount > limit:
            raise BudgetExceeded("tenant AI budget exceeded")
        self._used[tenant_id] = current + amount

    def used(self, tenant_id: str) -> int:
        return self._used.get(tenant_id, 0)


class CircuitBreaker:
    """Simple process-local breaker. Shared/distributed state is required in production."""

    def __init__(self, threshold: int = 3, reset_after_seconds: int = 30) -> None:
        if threshold < 1 or reset_after_seconds < 1:
            raise ValueError("breaker settings must be positive")
        self.threshold = threshold
        self.reset_after_seconds = reset_after_seconds
        self.failures = 0
        self.opened_at: float | None = None

    def allow(self, now: float | None = None) -> bool:
        if self.opened_at is None:
            return True
        now = time.monotonic() if now is None else now
        if now - self.opened_at >= self.reset_after_seconds:
            self.opened_at = None
            self.failures = 0
            return True
        return False

    def success(self) -> None:
        self.failures = 0
        self.opened_at = None

    def failure(self, now: float | None = None) -> None:
        self.failures += 1
        if self.failures >= self.threshold:
            self.opened_at = time.monotonic() if now is None else now
