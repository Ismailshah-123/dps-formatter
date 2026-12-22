"""SQLAlchemy models. Every business table carries ``tenant_id`` and is protected by RLS.

Purpose: the multi-tenant data model (see docs/TENANCY_AND_DATA_MODEL.md).
Security: no column ever stores document text. ``jobs.report_json`` and audit metadata are
content-free by contract. Passwords are Argon2id hashes only.
Used by: migrations, db.session, routes (Day 2+), tests/tenancy.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    FetchedValue,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

ROLES = ("org_owner", "org_admin", "centre_manager", "formatter", "approver", "teacher", "auditor")
JOB_STATUSES = (
    "uploaded", "scanning", "inspecting", "analyzing", "awaiting_review", "formatting",
    "validating", "awaiting_approval", "complete", "needs_manual_review", "failed",
    "expired", "deleted",
)
# "discarded" closes finding B9: a draft that is not wanted had no way out, so the software
# could say "approve or discard the existing draft first" while nothing could discard one.
PROFILE_STATUSES = ("draft", "in_review", "approved", "active", "retired", "discarded")


class Base(DeclarativeBase):
    pass


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def _tenant_fk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"),
                         nullable=False, index=True)


def _created() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Tenant(Base):
    """An organisation. RLS: a session sees only the row whose id equals app.tenant_id."""

    __tablename__ = "tenants"
    id: Mapped[uuid.UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(63), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    ai_mode: Mapped[str] = mapped_column(String(10), nullable=False, default="off")
    retention_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=24)
    # Migration 0010: verified papers wait for a release decision before staff download.
    require_release_approval: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = _created()
    __table_args__ = (
        CheckConstraint("ai_mode in ('off','private','managed')", name="ck_tenants_ai_mode"),
        CheckConstraint("status in ('active','suspended','offboarding')", name="ck_tenants_status"),
        CheckConstraint("retention_hours between 1 and 720", name="ck_tenants_retention"),
        CheckConstraint("slug ~ '^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$'", name="ck_tenants_slug"),
    )


class Centre(Base):
    __tablename__ = "centres"
    id: Mapped[uuid.UUID] = _uuid_pk()
    tenant_id: Mapped[uuid.UUID] = _tenant_fk()
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = _created()
    __table_args__ = (UniqueConstraint("tenant_id", "name", name="uq_centres_tenant_name"),)


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = _uuid_pk()
    tenant_id: Mapped[uuid.UUID] = _tenant_fk()
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    password_hash: Mapped[str | None] = mapped_column(Text)  # Argon2id; NULL for SSO-only
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="invited")
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    mfa_secret_ciphertext: Mapped[str | None] = mapped_column(Text)  # encrypted with app key; never log
    failed_logins: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Highest authenticator counter already accepted, so one code cannot be used twice
    # (finding B3). Migration 0012.
    last_totp_counter: Mapped[int | None] = mapped_column(BigInteger)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # One-time invitation / password-reset token (SHA-256 digest only). Migration 0009.
    activation_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    activation_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    email_notifications: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = _created()
    __table_args__ = (
        UniqueConstraint("tenant_id", "email", name="uq_users_tenant_email"),
        CheckConstraint("email = lower(email)", name="ck_users_email_lower"),
        CheckConstraint("status in ('invited','active','disabled')", name="ck_users_status"),
    )


class Membership(Base):
    """User role within the tenant, optionally scoped to one centre."""

    __tablename__ = "memberships"
    id: Mapped[uuid.UUID] = _uuid_pk()
    tenant_id: Mapped[uuid.UUID] = _tenant_fk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"),
                                               nullable=False, index=True)
    centre_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("centres.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = _created()
    __table_args__ = (
        CheckConstraint("role in (" + ",".join(f"'{r}'" for r in ROLES) + ")", name="ck_memberships_role"),
    )


class Profile(Base):
    """A named formatting profile (one per paper format)."""

    __tablename__ = "profiles"
    id: Mapped[uuid.UUID] = _uuid_pk()
    tenant_id: Mapped[uuid.UUID] = _tenant_fk()
    centre_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("centres.id", ondelete="SET NULL"))
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = _created()
    __table_args__ = (UniqueConstraint("tenant_id", "name", name="uq_profiles_tenant_name"),)


class ProfileVersion(Base):
    """Immutable-once-approved snapshot of a profile's rules."""

    __tablename__ = "profile_versions"
    id: Mapped[uuid.UUID] = _uuid_pk()
    tenant_id: Mapped[uuid.UUID] = _tenant_fk()
    profile_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"),
                                                  nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="draft")
    rules_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    approved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created()
    __table_args__ = (
        UniqueConstraint("profile_id", "version", name="uq_profile_versions_profile_version"),
        CheckConstraint("status in (" + ",".join(f"'{s}'" for s in PROFILE_STATUSES) + ")",
                        name="ck_profile_versions_status"),
        CheckConstraint("status in ('draft','in_review','discarded') or approved_by is not null",
                        name="ck_profile_versions_approver"),
    )


class Batch(Base):
    __tablename__ = "batches"
    id: Mapped[uuid.UUID] = _uuid_pk()
    tenant_id: Mapped[uuid.UUID] = _tenant_fk()
    centre_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("centres.id", ondelete="SET NULL"))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    label: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    created_at: Mapped[datetime] = _created()


class Job(Base):
    """One uploaded paper. Stores object keys and a CONTENT-FREE report, never text."""

    __tablename__ = "jobs"
    id: Mapped[uuid.UUID] = _uuid_pk()
    tenant_id: Mapped[uuid.UUID] = _tenant_fk()
    batch_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("batches.id", ondelete="CASCADE"), index=True)
    # Owning centre (migration 0009); drives centre-manager scope. NULL only for legacy rows.
    centre_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("centres.id", ondelete="SET NULL"),
                                                        index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    profile_version_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("profile_versions.id"))
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="uploaded")
    label: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    source_key: Mapped[str | None] = mapped_column(Text)
    source_sha256: Mapped[str | None] = mapped_column(String(64))
    output_key: Mapped[str | None] = mapped_column(Text)
    processing_output_key: Mapped[str | None] = mapped_column(Text)
    output_sha256: Mapped[str | None] = mapped_column(String(64))
    report_json: Mapped[dict | None] = mapped_column(JSONB)
    engine_version: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[datetime] = _created()
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    processing_lease_owner: Mapped[str | None] = mapped_column(String(80))
    processing_lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    processing_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Release decision (migration 0010). NULL = no approval required when the job completed.
    release_status: Mapped[str | None] = mapped_column(String(12))
    released_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    release_note: Mapped[str | None] = mapped_column(String(300))
    # Header title typed at upload (migration 0011); printed before "Page N of M".
    header_title: Mapped[str | None] = mapped_column(String(120))
    __table_args__ = (
        CheckConstraint("status in (" + ",".join(f"'{s}'" for s in JOB_STATUSES) + ")",
                        name="ck_jobs_status"),
        CheckConstraint("processing_attempts >= 0", name="ck_jobs_processing_attempts_nonnegative"),
    )


class QueueOutbox(Base):
    """Transactional outbox: publish job identifiers only after the upload transaction commits."""
    __tablename__ = "queue_outbox"
    id: Mapped[uuid.UUID] = _uuid_pk()
    tenant_id: Mapped[uuid.UUID] = _tenant_fk()
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False, default="job.process")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error_code: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = _created()
    __table_args__ = (
        CheckConstraint("event_type = 'job.process'", name="ck_queue_outbox_event_type"),
        CheckConstraint("attempts >= 0", name="ck_queue_outbox_attempts_nonnegative"),
    )


class AuthSession(Base):
    """Opaque server-side login session; only a SHA-256 token digest is stored."""

    __tablename__ = "auth_sessions"
    id: Mapped[uuid.UUID] = _uuid_pk()
    tenant_id: Mapped[uuid.UUID] = _tenant_fk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    csrf_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    mfa_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    user_agent: Mapped[str | None] = mapped_column(String(160))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created()


class Notification(Base):
    """In-app notice for one user. Holds the job label and a fixed message, never exam text."""

    __tablename__ = "notifications"
    id: Mapped[uuid.UUID] = _uuid_pk()
    tenant_id: Mapped[uuid.UUID] = _tenant_fk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    job_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = _created()
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # E-mail outbox (sent by the API's dispatcher, never by the network-isolated worker).
    email_pending: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    email_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    emailed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TenantAIConsent(Base):
    """Append-only consent decisions; a later row can revoke an earlier grant."""

    __tablename__ = "tenant_ai_consents"
    id: Mapped[uuid.UUID] = _uuid_pk()
    tenant_id: Mapped[uuid.UUID] = _tenant_fk()
    mode: Mapped[str] = mapped_column(String(10), nullable=False)
    granted: Mapped[bool] = mapped_column(Boolean, nullable=False)
    terms_version: Mapped[str] = mapped_column(String(40), nullable=False)
    actor_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    # Value comes from the DB sequence default added in migration 0004 (QA-002).
    event_no: Mapped[int] = mapped_column(BigInteger, server_default=FetchedValue(),
                                          unique=True, nullable=False)
    created_at: Mapped[datetime] = _created()
    __table_args__ = (CheckConstraint("mode in ('private','managed')", name="ck_ai_consent_mode"),)


class AIUsageBudget(Base):
    """Atomic monthly AI usage counter, scoped by tenant and UTC month."""

    __tablename__ = "ai_usage_budgets"
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), primary_key=True
    )
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    token_limit: Mapped[int] = mapped_column(BigInteger, nullable=False)
    tokens_reserved: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),
                                                   onupdate=func.now(), nullable=False)
    __table_args__ = (
        CheckConstraint("token_limit >= 0", name="ck_ai_budget_limit_nonnegative"),
        CheckConstraint("tokens_reserved >= 0", name="ck_ai_budget_reserved_nonnegative"),
        CheckConstraint("tokens_reserved <= token_limit", name="ck_ai_budget_within_limit"),
    )


class AuditEvent(Base):
    """Append-only, hash-chained, content-free. UPDATE/DELETE are blocked by trigger."""

    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[uuid.UUID] = _tenant_fk()
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    target_type: Mapped[str | None] = mapped_column(String(40))
    target_id: Mapped[str | None] = mapped_column(String(64))
    metadata_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = _created()


# Tables protected by tenant_id RLS (tenants is special-cased: id = current tenant).
TENANT_TABLES = [
    "centres", "users", "memberships", "profiles", "profile_versions", "batches", "jobs",
    "queue_outbox", "audit_events", "notifications",
]
APPEND_ONLY_TABLES = ["audit_events"]
