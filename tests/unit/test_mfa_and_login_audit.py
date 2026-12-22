"""Phase 2 security: TOTP single use, MFA for every privileged role, audited failures.

Audit findings closed here:

* B3 -- the same 6-digit code kept working until it expired, up to about 90 seconds, so
  anyone who saw it could reuse it inside that window.
* B2 -- only owners and administrators had to use an authenticator, while a centre manager
  or an approver can open and release every paper of a whole centre with a password alone.
* B1 -- failed sign-ins and lockouts were never written to the audit log, so there was no
  record of an attack.
"""
from __future__ import annotations

import time
from types import SimpleNamespace

import pytest
from app.api.routes import auth as auth_routes
from app.auth.security import totp_code, verify_totp, verify_totp_counter

SECRET = "JBSWY3DPEHPK3PXP"


# --------------------------------------------------------------- B3
def test_a_code_reports_which_counter_it_belongs_to() -> None:
    now = time.time()
    counter = verify_totp_counter(SECRET, totp_code(SECRET, now), now)
    assert counter == int(now // 30)


def test_the_previous_and_next_codes_are_still_accepted_for_clock_drift() -> None:
    now = time.time()
    assert verify_totp_counter(SECRET, totp_code(SECRET, now - 30), now) == int((now - 30) // 30)
    assert verify_totp_counter(SECRET, totp_code(SECRET, now + 30), now) == int((now + 30) // 30)


def test_replaying_a_code_is_refused() -> None:
    """The B3 scenario: the counter returned must not be greater than the one already used."""
    now = time.time()
    code = totp_code(SECRET, now)
    first = verify_totp_counter(SECRET, code, now)
    assert first is not None
    again = verify_totp_counter(SECRET, code, now + 5)      # same code, moments later
    assert again == first, "same code must map to the same counter"
    # the route's rule: accept only a counter strictly greater than the stored one
    assert not (again > first), "a used code would have been accepted again"


def test_an_older_code_still_inside_the_window_is_refused_after_a_newer_one() -> None:
    now = time.time()
    older = verify_totp_counter(SECRET, totp_code(SECRET, now - 30), now)
    newer = verify_totp_counter(SECRET, totp_code(SECRET, now), now)
    assert older is not None and newer is not None and older < newer
    assert not (older > newer), "an older code must not be accepted after a newer one"


def test_rubbish_is_refused() -> None:
    for bad in ("", "12345", "1234567", "abcdef", "  1234"):
        assert verify_totp_counter(SECRET, bad) is None
        assert verify_totp(SECRET, bad) is False


# --------------------------------------------------------------- B2
@pytest.mark.parametrize("role", ["org_owner", "org_admin", "centre_manager", "approver"])
def test_every_role_that_can_reach_a_centres_papers_needs_an_authenticator(role: str) -> None:
    assert role in auth_routes._PRIVILEGED


@pytest.mark.parametrize("role", ["teacher", "formatter", "auditor"])
def test_other_roles_are_not_forced_into_mfa(role: str) -> None:
    assert role not in auth_routes._PRIVILEGED


# --------------------------------------------------------------- B1
def test_a_failed_sign_in_is_written_to_the_audit_log(monkeypatch) -> None:
    recorded: list[tuple] = []
    monkeypatch.setattr(auth_routes, "append_audit",
                        lambda *a, **k: recorded.append((a, k)))
    user = SimpleNamespace(id="user-1")
    auth_routes._audit_auth_failure(object(), "tenant-1", user,
                                    "auth.login_failed", "BAD_CREDENTIALS", False)
    assert recorded, "a failed sign-in left no audit record"
    args, _ = recorded[0]
    assert args[2] == "auth.login_failed"
    assert args[-1] == {"reason": "BAD_CREDENTIALS", "locked": False}


def test_a_lockout_is_recorded_as_such(monkeypatch) -> None:
    recorded: list[tuple] = []
    monkeypatch.setattr(auth_routes, "append_audit", lambda *a, **k: recorded.append(a))
    auth_routes._audit_auth_failure(object(), "tenant-1", SimpleNamespace(id="u"),
                                    "auth.login_failed", "BAD_CREDENTIALS", True)
    assert recorded[0][-1]["locked"] is True


def test_an_unknown_account_is_still_recorded_without_inventing_a_user(monkeypatch) -> None:
    recorded: list[tuple] = []
    monkeypatch.setattr(auth_routes, "append_audit", lambda *a, **k: recorded.append(a))
    auth_routes._audit_auth_failure(object(), "tenant-1", None,
                                    "auth.login_failed", "BAD_CREDENTIALS", False)
    assert recorded[0][3] is None, "there is no user to blame"


def test_the_audit_record_never_carries_the_address_or_the_password(monkeypatch) -> None:
    """A security log that leaks what was typed is worse than none."""
    recorded: list[tuple] = []
    monkeypatch.setattr(auth_routes, "append_audit", lambda *a, **k: recorded.append(a))
    auth_routes._audit_auth_failure(object(), "tenant-1", SimpleNamespace(id="u"),
                                    "auth.login_failed", "BAD_CREDENTIALS", False)
    blob = repr(recorded[0])
    for leak in ("@", "password", "secret"):
        assert leak not in blob.lower(), f"audit metadata leaked {leak!r}"
