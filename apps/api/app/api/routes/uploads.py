"""Authenticated, tenant-scoped DOCX intake with fail-closed ClamAV and encrypted storage.

Endpoint: POST /api/v1/jobs/upload (multipart: ``file``, optional ``centre_id``).
Flow: role check -> size-capped read -> [thread] filename + package validation -> ClamAV
INSTREAM (fail closed) -> encrypted put -> job + outbox row in one transaction -> audit ->
best-effort Redis publish. Each job gets a centre and a retention deadline, and is pinned to
an ACTIVE profile version when one is chosen; otherwise the worker applies the built-in
baseline (Calibri 12 pt body/tables, the only confirmed rule).

The encrypted local backend is for development only. Production deployment must use the approved
private object-store adapter/KMS before handling real confidential papers. Raw bytes and extracted
text are never logged or included in API responses.
"""
from __future__ import annotations

import re
import socket
import struct
import uuid
from datetime import UTC, datetime, timedelta

from docx_engine.errors import PackageError
from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from starlette.concurrency import run_in_threadpool

from ...auth.access import UPLOADERS, can_use_centre, has_any
from ...auth.dependencies import Principal, require_csrf
from ...core.bounded import Bounded
from ...core.errors import AppError
from ...db.models import Centre, Job, ProfileVersion, QueueOutbox, Tenant
from ...db.session import append_audit, tenant_session
from ...intake import ScannerUnavailable, validate_docx_upload
from ...storage.backend import configured_storage

router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"])


class ClamAVScanner:
    """ClamAV TCP INSTREAM client; only a clean verdict returns True."""

    def __init__(self, host: str, port: int, timeout: int = 15) -> None:
        self.host, self.port, self.timeout = host, port, timeout

    def scan(self, data: bytes) -> bool:
        try:
            with socket.create_connection((self.host, self.port), timeout=self.timeout) as sock:
                sock.settimeout(self.timeout)
                sock.sendall(b"zINSTREAM\0")
                for offset in range(0, len(data), 64 * 1024):
                    chunk = data[offset:offset + 64 * 1024]
                    sock.sendall(struct.pack("!I", len(chunk)) + chunk)
                sock.sendall(struct.pack("!I", 0))
                response = bytearray()
                while len(response) < 4096:
                    part = sock.recv(1024)
                    if not part:
                        break
                    response.extend(part)
                    if b"\0" in part or b"\n" in part:
                        break
            verdict = bytes(response).strip(b"\x00\r\n ")
            if verdict.endswith(b": OK"):
                return True
            if verdict.endswith(b"FOUND"):
                return False
            raise ScannerUnavailable("Scanner returned an unknown verdict")
        except ScannerUnavailable:
            raise
        except Exception:
            raise ScannerUnavailable("Required malware scanner did not complete") from None


def _resolve_upload_centre(db: object, principal: Principal, requested: uuid.UUID | None) -> uuid.UUID | None:
    """Pick the job's centre (QA-005): the requested one if allowed, else the user's only centre,
    else the organisation's only centre. Ambiguity is an error, never a guess."""
    from sqlalchemy import select

    if requested is not None:
        if not can_use_centre(principal, requested) or not db.scalar(  # type: ignore[attr-defined]
                select(Centre.id).where(Centre.id == requested)):
            raise AppError(404, "NOT_FOUND", "Centre not found")
        return requested
    own = sorted(set(principal.centre_ids), key=str)
    if len(own) == 1:
        return own[0]
    if len(own) > 1:
        raise AppError(422, "CENTRE_REQUIRED", "Choose the centre this paper belongs to")
    centres = list(db.scalars(select(Centre.id).limit(2)))  # type: ignore[attr-defined]
    if len(centres) == 1:
        return centres[0]
    raise AppError(422, "CENTRE_REQUIRED", "Choose the centre this paper belongs to")


_CTRL = re.compile(r"[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069]")


def clean_header_title(raw: str | None) -> str | None:
    """Validate the staff-typed header title: trimmed, single spaces, <= 120 characters,
    no control/bidi characters and no braces (it is placed into a header template)."""
    if raw is None:
        return None
    value = " ".join(raw.split())
    if not value:
        return None
    if len(value) > 120:
        raise AppError(422, "HEADER_TITLE_TOO_LONG", "The header title can be at most 120 characters")
    if _CTRL.search(value) or "{" in value or "}" in value:
        raise AppError(422, "HEADER_TITLE_INVALID", "The header title contains characters that are not allowed")
    return value


def _accept_upload(settings: object, engine: object, principal: Principal, filename: str | None,
                   data: bytes, centre_id: uuid.UUID | None,
                   profile_version_id: uuid.UUID | None = None,
                   header_title: str | None = None) -> dict[str, object]:
    """Blocking part of the upload (scan, validate, encrypt, persist). Runs in a worker thread
    so one large upload never stalls the event loop for other staff (QA-009)."""
    limit = settings.max_upload_mb * 1024 * 1024  # type: ignore[attr-defined]
    scanner = ClamAVScanner(settings.clamav_host, settings.clamav_port,  # type: ignore[attr-defined]
                            settings.clamav_timeout_seconds)  # type: ignore[attr-defined]
    try:
        result = validate_docx_upload(filename, data, max_upload_bytes=limit, scanner=scanner,
                                      malware_scan_required=True)
    except ScannerUnavailable:
        raise AppError(503, "SCANNER_UNAVAILABLE", "Malware scanning is unavailable; upload was not accepted") from None
    except PackageError as exc:
        status = 413 if exc.code == "TOO_LARGE" else 400
        raise AppError(status, exc.code, exc.message) from None
    storage = configured_storage(settings)
    object_key: str | None = None
    try:
        with tenant_session(engine, principal.tenant_id) as db:  # type: ignore[arg-type]
            centre = _resolve_upload_centre(db, principal, centre_id)
            if profile_version_id is not None:
                from sqlalchemy import select

                # Only an ACTIVE (approved + activated) version can be pinned to new work.
                if not db.scalar(select(ProfileVersion.id).where(
                        ProfileVersion.id == profile_version_id, ProfileVersion.status == "active")):
                    raise AppError(404, "PROFILE_NOT_ACTIVE", "That formatting profile is not active")
            tenant = db.get(Tenant, principal.tenant_id)
            retention = tenant.retention_hours if tenant else settings.default_retention_hours  # type: ignore[attr-defined]
            object_key = storage.put(principal.tenant_id, data)
            job = Job(tenant_id=principal.tenant_id, created_by=principal.user_id, centre_id=centre,
                      profile_version_id=profile_version_id, header_title=header_title,
                      status="uploaded", label=result.safe_filename[:120], source_key=object_key,
                      source_sha256=result.sha256,
                      expires_at=datetime.now(UTC) + timedelta(hours=retention),
                      report_json={"intake": "accepted", "scanner_status": result.scanner_status,
                                   "size_bytes": result.size_bytes, "package_parts": result.package_parts})
            db.add(job)
            db.flush()
            # Transactional outbox: job and queue intent commit atomically.
            db.add(QueueOutbox(tenant_id=principal.tenant_id, job_id=job.id))
            append_audit(db, principal.tenant_id, "job.uploaded", principal.user_id,
                         "job", str(job.id), {"size_bytes": result.size_bytes, "sha256": result.sha256,
                                              "scanner_status": result.scanner_status})
            job_id = str(job.id)
    except AppError:
        if object_key:
            storage.delete(principal.tenant_id, object_key)
        raise
    except Exception:
        if object_key:
            storage.delete(principal.tenant_id, object_key)
        raise AppError(503, "UPLOAD_PERSIST_FAILED", "Upload could not be safely saved; no job was created") from None
    queue_status = fast_publish(settings, engine, principal.tenant_id, uuid.UUID(job_id))
    return {"job_id": job_id, "status": "uploaded", "queue_status": queue_status,
            "filename": result.safe_filename, "sha256": result.sha256,
            "scanner_status": result.scanner_status, "centre_id": str(centre) if centre else None,
            "message": "Upload accepted. Formatting and verification will run automatically"}


PUBLISH_SECONDS = 2.0
_publisher = Bounded("publish", workers=8)


def fast_publish(settings: object, engine: object, tenant_id: uuid.UUID, job_id: uuid.UUID) -> str:
    """Publish after the durable commit (upload, operator retry), waiting two seconds at most.
    If Redis is down, the outbox row stays pending and the worker's relay publishes it later;
    publishing twice is harmless (the worker claims a paper once). Payload: ids only."""
    return _publisher.run(PUBLISH_SECONDS, lambda: _publish_now(settings, engine, tenant_id, job_id),
                          "pending_dispatch")


def _publish_now(settings: object, engine: object, tenant_id: uuid.UUID, job_id: uuid.UUID) -> str:
    try:
        import redis
        from sqlalchemy import func, select

        client = redis.Redis.from_url(settings.redis_url,  # type: ignore[attr-defined]
                                      decode_responses=True, socket_connect_timeout=2, socket_timeout=2)
        client.xadd("examformatter:jobs:v1", {"tenant_id": str(tenant_id), "job_id": str(job_id)})
        with tenant_session(engine, tenant_id) as db:  # type: ignore[arg-type]
            outbox = db.scalar(select(QueueOutbox).where(
                QueueOutbox.tenant_id == tenant_id, QueueOutbox.job_id == job_id,
                QueueOutbox.published_at.is_(None))
                .order_by(QueueOutbox.created_at.desc()).limit(1).with_for_update())
            if outbox:
                outbox.published_at = func.now()
                outbox.attempts += 1
        return "queued"
    except Exception:
        return "pending_dispatch"


@router.post("/upload", status_code=201)
async def upload_docx(request: Request, file: UploadFile = File(...),
                      centre_id: uuid.UUID | None = Form(default=None),
                      profile_version_id: uuid.UUID | None = Form(default=None),
                      header_title: str | None = Form(default=None, max_length=400),
                      principal: Principal = Depends(require_csrf)) -> dict[str, object]:
    settings = request.app.state.settings
    header_title = clean_header_title(header_title)
    if not has_any(principal, UPLOADERS):
        raise AppError(403, "FORBIDDEN", "Your role cannot upload exam papers")
    if not settings.malware_scan_required:
        # This route deliberately does not permit a policy bypass via request or tenant settings.
        raise AppError(503, "SCANNING_POLICY_INVALID", "Required malware scanning is not enabled")
    filename = file.filename
    limit = settings.max_upload_mb * 1024 * 1024
    try:
        data = await file.read(limit + 1)
    finally:
        await file.close()
    return await run_in_threadpool(_accept_upload, settings, request.app.state.engine, principal,
                                   filename, data, centre_id, profile_version_id, header_title)
