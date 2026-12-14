"""Application settings (12-factor, validated at start-up).

Purpose: one typed place for configuration; refuses to start in production with unsafe
defaults. Inputs: environment variables / .env. Security: no secret has a usable default
in production; ``validate_for_production`` is called at start-up and in tests.
Used by: main, db.session, every route needing limits.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from .access_policy import parse_networks

_DEV_SECRET = "dev-only-secret-change-me-please-0000000000000000"  # noqa: S105 - dev default, rejected in production


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="EXAM_", extra="ignore")

    env: Literal["development", "test", "production"] = "development"
    product_name: str = "Exam Centre Formatter AI"  # single constant: rename here only
    secret_key: str = _DEV_SECRET
    database_url: str = "postgresql+psycopg://exam_app:app_pw@localhost:5433/exam_test"
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict"] = "lax"
    session_hours: int = Field(default=8, ge=1, le=72)
    max_upload_mb: int = Field(default=20, ge=1, le=100)
    allowed_origins: list[str] = ["http://localhost:3000", "http://localhost:5173"]
    malware_scan_required: bool = True
    clamav_host: str = "clamav"
    clamav_port: int = Field(default=3310, ge=1, le=65535)
    clamav_timeout_seconds: int = Field(default=15, ge=1, le=120)
    local_storage_path: str = "./private-storage"
    ai_default_mode: Literal["off", "private", "managed"] = "off"
    default_retention_hours: int = Field(default=24, ge=1, le=24 * 30)
    log_level: str = "INFO"
    redis_url: str = "redis://redis:6379/0"
    # Organisation bootstrap (QA-004). Without a token, bootstrap only works while the
    # database has no organisation at all. With a token, the caller must present it.
    bootstrap_token: str = ""
    # One-time staff invitation / password-reset links stay valid this long.
    activation_hours: int = Field(default=72, ge=1, le=24 * 14)
    # Public URL of the web app, used to build activation links shown to administrators.
    public_app_url: str = "http://localhost:3000"
    # Trust X-Real-IP from the bundled reverse proxy for rate limiting only.
    trust_proxy_headers: bool = False
    # School-only access (core.access_policy). Staff e-mail domains allowed to sign in,
    # e.g. ["dps.edu.pk"]; and networks (CIDR) the app answers, e.g. ["10.10.0.0/16"].
    # Empty = gate off (development). Production requires both.
    allowed_email_domains: list[str] = []
    allowed_networks: list[str] = []
    # Outgoing e-mail (invites, access links, paper notifications). Empty host = e-mail OFF;
    # administrators then share links by hand. Messages never contain exam text.
    smtp_host: str = ""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_security: str = Field(default="starttls", pattern="^(starttls|ssl|none)$")

    def validate_for_production(self) -> list[str]:
        """Return a list of problems; empty list means safe to run in production."""
        problems: list[str] = []
        if self.env == "production":
            if self.secret_key == _DEV_SECRET or len(self.secret_key) < 32:
                problems.append("EXAM_SECRET_KEY must be set to a unique value (>=32 chars)")
            if not self.cookie_secure:
                problems.append("EXAM_COOKIE_SECURE must be true in production")
            if self.smtp_host and self.smtp_security == "none":
                problems.append("EXAM_SMTP_SECURITY=none is not allowed in production")
            if not self.malware_scan_required:
                problems.append("EXAM_MALWARE_SCAN_REQUIRED must be true in production")
            if self.ai_default_mode != "off":
                problems.append("EXAM_AI_DEFAULT_MODE must be 'off' (AI needs per-tenant consent)")
            if len(self.bootstrap_token) < 24:
                problems.append("EXAM_BOOTSTRAP_TOKEN must be set (>=24 chars) in production")
            if not self.allowed_email_domains:
                problems.append("EXAM_ALLOWED_EMAIL_DOMAINS must list the school's e-mail domain(s)")
            if not self.allowed_networks:
                problems.append("EXAM_ALLOWED_NETWORKS must list the school network range(s) (CIDR)")
            elif not self.trust_proxy_headers:
                problems.append("EXAM_TRUST_PROXY_HEADERS must be true when EXAM_ALLOWED_NETWORKS is set")
            try:
                parse_networks(self.allowed_networks)
            except ValueError:
                problems.append("EXAM_ALLOWED_NETWORKS has an invalid CIDR entry")
            if any(o.startswith("http://") for o in self.allowed_origins):
                problems.append("EXAM_ALLOWED_ORIGINS must use https in production")
        return problems


@lru_cache
def get_settings() -> Settings:
    return Settings()
