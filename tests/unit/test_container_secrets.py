"""Containers hold only the secrets they need (audit findings A5 and B7).

A5: the api and worker services used ``env_file: .env``, which handed each container the
whole file -- the PostgreSQL superuser and owner passwords, the migration URL and the
set-up token. Row-level security does not constrain a superuser, so a break-in through one
bad file could have reached every school's data. The worker is the container most exposed,
because opening untrusted uploads is its job.

B7: Redis accepted any connection that could reach the internal network.

These are static checks on the compose file: there is no Docker here, and a test that
needed one would never run.
"""
from __future__ import annotations

from pathlib import Path

COMPOSE = Path(__file__).resolve().parents[2] / "docker-compose.yml"

#: Never acceptable in the api or worker container.
FORBIDDEN = ("POSTGRES_SUPERUSER_PASSWORD", "POSTGRES_OWNER_PASSWORD",
             "EXAM_MIGRATION_DATABASE_URL")


def service_block(name: str) -> str:
    """The lines of one service, from its key to the next service at the same indent."""
    lines = COMPOSE.read_text(encoding="utf-8").splitlines()
    out: list[str] = []
    inside = False
    for ln in lines:
        if ln.startswith(f"  {name}:"):
            inside = True
            continue
        if inside and ln[:3].strip() and not ln.startswith("    ") and ln.strip():
            break
        if inside and not ln.strip().startswith("#"):
            out.append(ln)          # prose about the rule is not configuration
    assert out, f"service {name} not found in docker-compose.yml"
    return "\n".join(out)


def test_the_api_does_not_receive_the_whole_env_file() -> None:
    assert "env_file" not in service_block("api")


def test_the_worker_does_not_receive_the_whole_env_file() -> None:
    assert "env_file" not in service_block("worker-docx")


def test_neither_container_is_given_a_superuser_or_owner_password() -> None:
    for name in ("api", "worker-docx"):
        block = service_block(name)
        for secret in FORBIDDEN:
            assert secret not in block, f"{name} still receives {secret}"


def test_the_worker_gets_neither_the_setup_token_nor_mail_credentials() -> None:
    block = service_block("worker-docx")
    assert "EXAM_BOOTSTRAP_TOKEN" not in block
    assert "EXAM_SMTP_PASSWORD" not in block


def test_the_migration_job_may_still_hold_owner_credentials() -> None:
    """It is the one thing that legitimately needs them, and it is a one-shot job."""
    assert "env_file" in service_block("migrate")


def test_redis_requires_a_password() -> None:
    block = service_block("redis")
    assert "--requirepass" in block, "the queue accepts unauthenticated connections"
    assert "REDIS_PASSWORD" in block


def test_the_example_env_tells_an_administrator_to_set_it() -> None:
    example = (COMPOSE.parent / ".env.example").read_text(encoding="utf-8")
    assert "REDIS_PASSWORD" in example
