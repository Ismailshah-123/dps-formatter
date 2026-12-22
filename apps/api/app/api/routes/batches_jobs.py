"""Tenant-scoped batches, job history, dashboard summary, job reports, retry, delete, download.

Endpoints (prefix /api/v1):
  POST   /batches                   create a batch (label + optional centre)
  GET    /jobs                      paginated, filtered, sorted job history (allow-listed sort)
  GET    /jobs/summary              dashboard counts for the caller's visible jobs, time-bounded
  GET    /jobs/{id}                 status + content-free verification report
  POST   /jobs/{id}/retry           audited operator retry (org owners/admins)
  DELETE /jobs/{id}                 delete stored original/output and mark the job deleted
  GET    /jobs/{id}/download        verified output only, hash re-checked on every download
  POST   /jobs/{id}/release         approve or reject release of a verified paper (approvers,
                                    admins; never the uploader) when release approval is on
Purpose: expose safe job metadata without object keys or document text. All queries run under
PostgreSQL RLS; role/centre visibility comes from ``auth.access`` (single source of truth).
Security: browser-supplied tenant IDs are ignored; anything the caller may not see returns 404.
Report projection is strict and fails closed: check titles and finding explanations come from
fixed server-side catalogues, never from stored strings.
Tests: tests/integration/test_job_access_asgi.py, tests/integration/test_api_pg.py.
"""
from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, select

from ...auth.access import (
    JOB_VIEWERS,
    can_delete_job,
    can_download_job,
    can_release_job,
    can_use_centre,
    can_view_job,
    downloadable_output,
    has_any,
    is_org_admin,
    job_visibility_clause,
    release_blocks_download,
)
from ...auth.dependencies import Principal, require_csrf, require_mfa
from ...core.errors import AppError
from ...db.models import Batch, Centre, Job, User
from ...db.session import append_audit, tenant_session

# Fixed, engine-version-independent explanations. Unknown ids/codes are still shown by id.
CHECK_TITLES = {
    "I1": "Block count and order identical",
    "I2": "Text of every paragraph identical",
    "I3": "Tables, images, equations and fields identical",
    "I4": "Document structure identical apart from formatting",
    "I5": "Untouched package parts byte-identical",
    "I6": "Original upload unchanged by processing",
    "I7": "Deterministic (re-run gives identical bytes)",
    "I8": "Every word and number of the paper still present, in order",
    "I9": "No part of the paper left out of the comparison",
    "I10": "Header and footer content preserved",
    "S1": "Text outside the approved rule scope left untouched",
    "C1": "Targeted text conforms to the approved profile",
    "L1": "Page size and margins match the profile",
    "L2": "One header on every page, no footer, numbering start",
    "L3": "Header text matches the title typed at upload",
    "L4": "Last-page marker present for 'Page N of M'",
    "L5": "Every line spacing states its rule",
    "L6": "No highlights, shading or coloured text left",
    "L7": "File relationships changed only for the header",
    "L8": "Every equation is the profile size (math font unchanged)",
    "L9": "Marks sit at the right margin",
    "L10": "Question lines kept with what follows them",
    "L11": "Answer lines redrawn so there is room to write (only where lines were typed)",
    "L12": "Multiple-choice options one per line, wording unchanged",
    "L13": "Wide tables and pictures scaled to fit, proportions kept",
}
LAYOUT_CHANGE_KEY = r"^[a-z]+\.[a-z_]+$"
FINDING_TEXT = {
    "TRACKED_CHANGES": "Tracked changes are present; they were preserved, not accepted or rejected.",
    "TEXT_BOXES": "Text boxes are present.",
    "EMBEDDED_OBJECTS": "Embedded objects are present; they were preserved and never executed.",
    "CONTENT_CONTROLS": "Content controls are present and were preserved.",
    "COMMENTS": "Comments are present and were preserved.",
    "EXTERNAL_REFERENCES": "External references are present; they were never fetched.",
    "EXTERNAL_HYPERLINKS": "External hyperlinks were preserved; they were never fetched.",
    "COMPLEX_SCRIPT_RUNS": "Urdu/Arabic or other right-to-left text kept its own font and size (Calibri has no Urdu letters); check it in Word.",
    "EQUATIONS_UNTOUCHED": "Equations were left untouched (formatting scope not confirmed).",
    "SYMBOL_RUNS_UNTOUCHED": "Symbol-font characters (bullets, ticks) were left untouched.",
    "EMPTY_DOCUMENT": "The document contains no text.",
    "SOURCE_HEADERS_REPLACED": "The paper's own header/footer text was replaced by the standard header.",
    "SOURCE_HEADER_HAS_CONTENT": "This paper has its own header or footer. It was kept exactly as it was and the standard header was not added. Please check what this paper needs.",
    "HEADER_TITLE_MISSING": "No header title was typed at upload, so the header was left as it was.",
    "HEADER_TOO_LONG": "The header title is too long to fit on one line, so the header was left as it was.",
    "LASTPAGE_BOOKMARK_EXISTS": "The paper already has a LastPage bookmark; the header was left as it was.",
    "LANDSCAPE_SECTION_KEPT": "A landscape section was kept as it is; check its page size.",
    "TABLE_WIDER_THAN_TEXT": "A table is wider than the text width and was not resized. Check it in Word.",
    "EQUATIONS_SIZED": "Equations were set to the profile size; their content, structure and math font are unchanged.",
    "OLD_EQUATION_OBJECTS": "Old Equation Editor / MathType objects were kept as pictures; check their size in Word.",
    "IMAGE_WIDER_THAN_TEXT": "A picture or shape is wider than the text width and was not resized. Check it in Word.",
    "ANSWER_LINES_DRAWN": "Answer lines typed under questions were redrawn as dotted lines counted from the marks (1 mark: 2 lines, 2 marks: 3, 3 marks: 4).",
    "MCQ_OPTIONS_ONE_PER_LINE": "Multiple-choice options typed on one line now start on their own lines; wording and labels are unchanged.",
    "WIDE_CONTENT_FITTED": "Tables or pictures wider than the page were narrowed to fit; proportions are kept.",
    "BLANK_PAGE_BEFORE_FIRST_QUESTION": "About half a page or more of empty lines comes before the first question and may print as an empty page. It was kept; delete it in Word if it is not needed.",
    "LONG_BLANK_GAP": "Most of a page (or more) of empty lines was found inside the paper. It was kept; check that the space is intended.",
}
_SCOPE_FINDING = "SCOPE_NOT_COVERED."

router = APIRouter(prefix="/api/v1", tags=["batches-and-jobs"])


class _SafeFinding(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    code: str = Field(min_length=1, max_length=64, pattern=r"^[A-Z0-9_]+(\.[a-z]+)?$")
    severity: Literal["info", "warning", "review"]
    count: int = Field(ge=0, le=10_000_000)


def _finding_text(code: str) -> str:
    if code.startswith(_SCOPE_FINDING):
        return (f"Text in {code[len(_SCOPE_FINDING):]} is present but no approved rule covers it; "
                "it was left unformatted.")
    return FINDING_TEXT.get(code, "See the engine documentation for this finding code.")


class _SafeReportCheck(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(min_length=1, max_length=40, pattern=r"^[a-zA-Z0-9_.-]+$")
    passed: bool


class _SafeReportEnvelope(BaseModel):
    """Strict internal validation shape; never serialize raw report content."""
    model_config = ConfigDict(extra="forbid", strict=True)
    status: str = Field(min_length=1, max_length=32)
    reason_code: str | None = Field(default=None, max_length=64, pattern=r"^[A-Z0-9_]+$")
    checks: list[_SafeReportCheck] | None = Field(default=None, max_length=64)
    block_count: int | None = Field(default=None, ge=0, le=100000)
    engine_version: str | None = Field(default=None, max_length=32)


def _safe_report(raw: object) -> dict[str, object] | None:
    """Validate known report variants and return a content-free API projection.

    Full verifier details (messages, findings, profile names, notes and rule metadata)
    are intentionally not returned. Unknown keys or malformed nested checks fail closed.
    """
    if not isinstance(raw, dict):
        return None
    status = raw.get("status")
    full = {"status", "label", "checks", "findings", "rules_applied",
            "skipped_runs", "profile", "engine_version", "source_sha256",
            "output_sha256", "block_count", "notes"}
    if "layout_changes" in raw:  # engine >= layout stage
        full = full | {"layout_changes"}
    detailed = False
    if status in {"ready", "needs_manual_review"}:
        allowed, detailed = full, True
    elif status == "failed":
        # A4: two shapes carry this status. The worker writes {status, reason_code} when
        # processing itself breaks down; the ENGINE writes a complete report when a paper
        # fails verification. Refusing the second made the paper's own page answer 503, so
        # staff were shown a server error instead of the reason the paper failed.
        if set(raw) == {"status", "reason_code"}:
            allowed = {"status", "reason_code"}
        else:
            allowed, detailed = full, True
    elif status == "queued_for_retry":
        allowed = {"status", "reason_code"}
    elif status is None and raw.get("intake") == "accepted":
        allowed = {"intake", "scanner_status", "size_bytes", "package_parts"}
    else:
        return None
    if set(raw) != allowed:
        return None
    if detailed:
        checks_raw = raw.get("checks")
        if not isinstance(checks_raw, list):
            return None
        checks: list[dict[str, object]] = []
        try:
            for item in checks_raw:
                if not isinstance(item, dict) or set(item) != {"id", "title", "passed", "detail"}:
                    return None
                if not isinstance(item["title"], str) or not isinstance(item["detail"], str):
                    return None
                parsed = _SafeReportCheck.model_validate({"id": item["id"], "passed": item["passed"]})
                checks.append(parsed.model_dump())
            block_count = raw.get("block_count")
            if not isinstance(block_count, int) or isinstance(block_count, bool) or block_count < 0:
                return None
            engine_version = raw.get("engine_version")
            if not isinstance(engine_version, str) or len(engine_version) > 32:
                return None
            if not isinstance(raw.get("findings"), list) or not isinstance(raw.get("rules_applied"), dict):
                return None
            if not isinstance(raw.get("skipped_runs"), dict) or not isinstance(raw.get("profile"), dict):
                return None
            if not isinstance(raw.get("notes"), list) or not all(isinstance(x, str) for x in raw["notes"]):
                return None
            findings: list[dict[str, object]] = []
            for item in raw["findings"][:64]:
                if not isinstance(item, dict) or set(item) != {"code", "severity", "message", "count"}:
                    return None
                f = _SafeFinding.model_validate({k: item[k] for k in ("code", "severity", "count")})
                findings.append({**f.model_dump(), "explanation": _finding_text(f.code)})
            for c in checks:
                c["title"] = CHECK_TITLES.get(str(c["id"]), str(c["id"]))
            layout_changes: dict[str, int] = {}
            raw_lc = raw.get("layout_changes", {})
            if not isinstance(raw_lc, dict) or len(raw_lc) > 32:
                return None
            for k, v in raw_lc.items():
                if (not isinstance(k, str) or not re.match(LAYOUT_CHANGE_KEY, k)
                        or not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= 10_000_000):
                    return None
                layout_changes[k] = v
            return {"status": status, "checks": checks, "check_count": len(checks),
                    "passed_check_count": sum(1 for c in checks if c["passed"]),
                    "findings": findings, "layout_changes": layout_changes,
                    "block_count": block_count, "engine_version": engine_version}
        except (ValidationError, TypeError, ValueError):
            return None
    if status in {"failed", "queued_for_retry"}:
        try:
            parsed = _SafeReportEnvelope.model_validate(raw)
            return {"status": parsed.status, "reason_code": parsed.reason_code}
        except ValidationError:
            return None
    if raw.get("intake") != "accepted":
        return None
    scanner = raw.get("scanner_status")
    size = raw.get("size_bytes")
    parts = raw.get("package_parts")
    if scanner not in {"clean", "skipped"} or not all(isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in (size, parts)):
        return None
    return {"status": "uploaded", "intake": "accepted", "scanner_status": scanner,
            "size_bytes": size, "package_parts": parts}


class BatchCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str = Field(default="", max_length=120)
    centre_id: uuid.UUID | None = None


def _centre_allowed(principal: Principal, centre_id: uuid.UUID | None) -> bool:
    return centre_id is None or can_use_centre(principal, centre_id)


def _job_payload(job: Job, centre_name: str | None = None, uploader: str | None = None,
                 report: dict[str, object] | None = None,
                 principal: Principal | None = None) -> dict[str, object]:
    verified = (job.status == "complete" and bool(job.output_key)
                and isinstance(job.report_json, dict) and job.report_json.get("status") == "ready")
    # A3: a held paper that kept its draft is reviewable too. Until a reviewer approves it
    # the draft stays limited to people who may release it.
    reviewable = job.status == "needs_manual_review" and bool(job.output_key)
    release_status = getattr(job, "release_status", None)
    return {"release_status": release_status,
            "released_at": job.released_at.isoformat() if getattr(job, "released_at", None) else None,
            "release_note": getattr(job, "release_note", None),
            "can_release": bool(principal and (verified or reviewable)
                                and release_status in {"pending", "rejected"}
                                and can_release_job(principal, job)),
            "can_delete": bool(principal and can_delete_job(principal, job)),
            "job_id": str(job.id), "batch_id": str(job.batch_id) if job.batch_id else None,
            "centre_id": str(job.centre_id) if getattr(job, "centre_id", None) else None,
            "centre_name": centre_name, "uploaded_by": uploader,
            "status": job.status, "label": job.label,
            "header_title": getattr(job, "header_title", None),
            "source_sha256": job.source_sha256, "output_sha256": job.output_sha256,
            "verified": verified,
            "downloadable": verified and (principal is None or can_download_job(principal, job)),
            "report": report, "created_at": job.created_at.isoformat(),
            "expires_at": job.expires_at.isoformat() if job.expires_at else None}


def _load_visible_job(db: object, principal: Principal, job_id: uuid.UUID,
                      check: object = can_view_job) -> Job:
    """Load a job and apply role/centre visibility; anything else is indistinguishable 404."""
    job = db.scalar(select(Job).where(Job.id == job_id))  # type: ignore[attr-defined]
    if not job or job.status == "deleted":
        raise AppError(404, "NOT_FOUND", "Job not found")
    batch = db.get(Batch, job.batch_id) if job.batch_id else None  # type: ignore[attr-defined]
    if not check(principal, job, batch):  # type: ignore[operator]
        raise AppError(404, "NOT_FOUND", "Job not found")
    return job


_SORTS = {"created_at": Job.created_at, "status": Job.status, "label": Job.label}
_STATUS_GROUPS = {
    "processing": ("uploaded", "scanning", "inspecting", "analyzing", "awaiting_review",
                   "formatting", "validating", "awaiting_approval"),
    "ready": ("complete",),
    "attention": ("needs_manual_review", "failed"),
}
#: Statuses from which a paper can still be released. A held paper belongs here because it
#: keeps its draft and waits for a reviewer (finding A3); expired and deleted ones do not.
_RELEASABLE_STATUSES = ("complete", "needs_manual_review")


@router.get("/jobs")
def list_jobs(request: Request, principal: Principal = Depends(require_mfa),
              page: int = Query(default=1, ge=1, le=10_000),
              page_size: int = Query(default=20, ge=1, le=100),
              status: str | None = Query(default=None, max_length=24),
              group: Literal["processing", "ready", "attention"] | None = None,
              centre_id: uuid.UUID | None = None,
              release: Literal["pending", "approved", "rejected", "mine"] | None = None,
              q: str | None = Query(default=None, max_length=120),
              sort: Literal["created_at", "status", "label"] = "created_at",
              order: Literal["asc", "desc"] = "desc") -> dict[str, object]:
    """Paginated job history visible to the caller. Deleted jobs are never listed."""
    from ...db.models import JOB_STATUSES

    if not has_any(principal, JOB_VIEWERS):
        raise AppError(403, "FORBIDDEN", "Your role cannot view jobs")
    if status is not None and status not in JOB_STATUSES:
        raise AppError(422, "INVALID_FILTER", "Unknown status filter")
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        where = [job_visibility_clause(principal), Job.status != "deleted"]
        if status:
            where.append(Job.status == status)
        if group:
            where.append(Job.status.in_(_STATUS_GROUPS[group]))
        if centre_id:
            where.append(Job.centre_id == centre_id)
        if release == "mine":
            # Release queue: pending papers this caller may decide (never their own uploads).
            # B10: the queue used to ignore the paper's own status, so an expired or
            # deleted paper stayed on the list for ever. Only a finished paper (or one
            # held for review, since A3) can actually be released.
            where += [Job.release_status == "pending",
                      Job.status.in_(_RELEASABLE_STATUSES),
                      Job.created_by != principal.user_id]
        elif release:
            where.append(Job.release_status == release)
        if q:
            escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            where.append(Job.label.ilike(f"%{escaped}%", escape="\\"))
        total = int(db.scalar(select(func.count()).select_from(Job).where(*where)) or 0)
        col = _SORTS[sort]
        ordering = [col.asc() if order == "asc" else col.desc(), Job.id.desc()]
        rows = list(db.execute(
            select(Job, Centre.name, User.display_name)
            .outerjoin(Centre, Centre.id == Job.centre_id)
            .outerjoin(User, User.id == Job.created_by)
            .where(*where).order_by(*ordering)
            .offset((page - 1) * page_size).limit(page_size)))
        items = [_job_payload(job, cname, uname, principal=principal) for job, cname, uname in rows]
    return {"items": items, "page": page, "page_size": page_size, "total": total,
            "pages": max(1, -(-total // page_size))}


@router.get("/jobs/summary")
def jobs_summary(request: Request, principal: Principal = Depends(require_mfa),
                 days: int = Query(default=30, ge=1, le=365)) -> dict[str, object]:
    """Real counts for the dashboard, scoped to what the caller may see, last ``days`` days."""
    if not has_any(principal, JOB_VIEWERS):
        raise AppError(403, "FORBIDDEN", "Your role cannot view jobs")
    since = datetime.now(UTC) - timedelta(days=days)
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        rows = db.execute(select(Job.status, func.count()).where(
            job_visibility_clause(principal), Job.status != "deleted", Job.created_at >= since)
            .group_by(Job.status)).all()
        # Papers waiting for a decision *this caller* may take (never their own uploads).
        pending_release = int(db.scalar(select(func.count()).select_from(Job).where(
            job_visibility_clause(principal), Job.release_status == "pending",
            Job.status.in_(_RELEASABLE_STATUSES), Job.created_by != principal.user_id)) or 0)
        day = func.date_trunc("day", Job.created_at)
        trend_since = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=13)
        trend_rows = db.execute(select(day, func.count()).where(
            job_visibility_clause(principal), Job.status != "deleted", Job.created_at >= trend_since)
            .group_by(day)).all()
    counts = {d.date().isoformat(): int(n) for d, n in trend_rows}
    trend = [{"date": (trend_since + timedelta(days=i)).date().isoformat(),
              "count": counts.get((trend_since + timedelta(days=i)).date().isoformat(), 0)}
             for i in range(14)]
    by_status = {s: int(n) for s, n in rows}
    groups = {g: sum(by_status.get(s, 0) for s in sts) for g, sts in _STATUS_GROUPS.items()}
    return {"window_days": days, "since": since.isoformat(), "total": sum(by_status.values()),
            "by_status": by_status, "processing": groups["processing"], "ready": groups["ready"],
            "needs_attention": groups["attention"], "pending_release": pending_release,
            "trend": trend,
            "scope": "organisation" if has_any(principal, {"org_owner", "org_admin", "auditor"})
            else ("centre" if "centre_manager" in principal.roles else "own")}


@router.post("/batches", status_code=201)
def create_batch(body: BatchCreate, request: Request,
                 principal: Principal = Depends(require_csrf)) -> dict[str, str]:
    if not set(principal.roles).intersection({"org_owner", "org_admin", "centre_manager", "formatter"}):
        raise AppError(403, "FORBIDDEN", "Your role cannot create batches")
    if not _centre_allowed(principal, body.centre_id):
        raise AppError(404, "NOT_FOUND", "Centre not found")
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        if body.centre_id and not db.scalar(select(Centre.id).where(Centre.id == body.centre_id)):
            raise AppError(404, "NOT_FOUND", "Centre not found")
        batch = Batch(tenant_id=principal.tenant_id, centre_id=body.centre_id,
                      created_by=principal.user_id, label=body.label.strip())
        db.add(batch)
        db.flush()
        append_audit(db, principal.tenant_id, "batch.created", principal.user_id,
                     "batch", str(batch.id), {})
        return {"batch_id": str(batch.id), "label": batch.label}


@router.get("/jobs/{job_id}")
def get_job(job_id: uuid.UUID, request: Request,
            principal: Principal = Depends(require_mfa)) -> dict[str, object]:
    if not has_any(principal, JOB_VIEWERS):
        raise AppError(403, "FORBIDDEN", "Your role cannot view job status")
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        job = _load_visible_job(db, principal, job_id)
        safe_report = _safe_report(job.report_json)
        if safe_report is None:
            raise AppError(503, "REPORT_UNAVAILABLE", "A safe job report is not available")
        centre_id = getattr(job, "centre_id", None)
        centre = db.get(Centre, centre_id) if centre_id else None
        uploader = db.get(User, job.created_by) if job.created_by else None
        return _job_payload(job, getattr(centre, "name", None), getattr(uploader, "display_name", None),
                            report=safe_report, principal=principal)


@router.post("/jobs/{job_id}/retry", status_code=202)
def retry_failed_job(job_id: uuid.UUID, request: Request,
                     principal: Principal = Depends(require_mfa),
                     _csrf: Principal = Depends(require_csrf)) -> dict[str, object]:
    """Explicit audited retry; only organisation administrators/owners may trigger it."""
    if not is_org_admin(principal):
        raise AppError(403, "FORBIDDEN", "Only organisation administrators can retry failed jobs")
    from ...jobs.recovery import operator_retry_failed_job
    from .uploads import fast_publish

    try:
        result = operator_retry_failed_job(request.app.state.engine, request.app.state.settings,
                                           principal.tenant_id, job_id, principal.user_id)
        # Committed above. Publish now instead of waiting for the worker's next relay round.
        fast_publish(request.app.state.settings, request.app.state.engine, principal.tenant_id, job_id)
        return result
    except LookupError:
        raise AppError(404, "NOT_FOUND", "Job not found") from None
    except ValueError as exc:
        raw_code = str(exc)
        # Keep profile internals out of the public API contract. Missing, malformed, and
        # hash-mismatched approved profiles all produce the same actionable public error.
        code = "PROFILE_INVALID" if raw_code in {
            "PROFILE_HASH_MISMATCH", "APPROVED_PROFILE_UNAVAILABLE", "PROFILE_INVALID"
        } else raw_code
        status = 409 if code in {"JOB_NOT_RETRYABLE", "MAX_ATTEMPTS_EXCEEDED"} else 422
        messages = {"JOB_NOT_RETRYABLE": "Only failed jobs can be retried",
                    "MAX_ATTEMPTS_EXCEEDED": "The job has reached its maximum processing attempts",
                    "SOURCE_MISSING": "The original source is unavailable",
                    "SOURCE_INTEGRITY_FAILED": "The original source failed integrity verification",
                    "PROFILE_INVALID": "The approved formatting profile is unavailable"}
        raise AppError(status, code, messages.get(code, "The job could not be safely retried")) from None
    except Exception:
        raise AppError(503, "RETRY_UNAVAILABLE", "The job could not be safely prepared for retry") from None


@router.get("/jobs/{job_id}/download")
def download_job_output(job_id: uuid.UUID, request: Request,
                        principal: Principal = Depends(require_mfa)):
    """Download only independently verified, ready output owned by this tenant/user."""
    import hashlib
    import hmac

    from fastapi.responses import Response

    from ...auth.access import DOWNLOADERS
    from ...storage.backend import configured_storage

    if not has_any(principal, DOWNLOADERS):
        raise AppError(403, "FORBIDDEN", "Your role cannot download papers")
    settings = request.app.state.settings
    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        job = _load_visible_job(db, principal, job_id)
        if release_blocks_download(principal, job):
            if job.release_status == "rejected":
                raise AppError(409, "RELEASE_REJECTED", "This paper was not released for download")
            raise AppError(409, "RELEASE_PENDING", "This paper is waiting for release approval")
        if not can_download_job(principal, job):
            raise AppError(404, "NOT_FOUND", "Job not found")
        if not downloadable_output(principal, job):
            raise AppError(409, "OUTPUT_NOT_READY", "A verified ready output is not available")
        try:
            data = configured_storage(settings).get(principal.tenant_id, job.output_key)
        except FileNotFoundError:
            raise AppError(404, "OUTPUT_NOT_FOUND", "Output is no longer available") from None
        except Exception:
            raise AppError(503, "OUTPUT_UNAVAILABLE", "Output could not be safely retrieved") from None
        actual_hash = hashlib.sha256(data).hexdigest()
        if not job.output_sha256 or not hmac.compare_digest(actual_hash, job.output_sha256):
            raise AppError(503, "OUTPUT_INTEGRITY_FAILED", "Output integrity could not be verified")
        append_audit(db, principal.tenant_id, "job.output_downloaded", principal.user_id,
                     "job", str(job.id), {"sha256": job.output_sha256 or ""})
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": _download_disposition(job.label),
                 "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"},
    )


def _download_disposition(label: str) -> str:
    """RFC 6266 attachment header: ASCII fallback plus UTF-8 name derived from the upload label."""
    from urllib.parse import quote

    stem = (label or "paper").rsplit(".", 1)[0][:100] or "paper"
    ascii_stem = "".join(c if c.isascii() and (c.isalnum() or c in " ._-()") else "_" for c in stem).strip() or "paper"
    return (f'attachment; filename="{ascii_stem} (formatted).docx"; '
            f"filename*=UTF-8''{quote(stem + ' (formatted).docx')}")


@router.delete("/jobs/{job_id}")
def delete_job(job_id: uuid.UUID, request: Request,
               principal: Principal = Depends(require_csrf)) -> dict[str, str]:
    """Delete the stored original and output, keep a content-free tombstone (QA-014)."""
    from ...jobs.retention import delete_job_objects

    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        job = _load_visible_job(db, principal, job_id)
        if not can_delete_job(principal, job):
            raise AppError(404, "NOT_FOUND", "Job not found")
        if job.status in {"scanning", "inspecting", "analyzing", "formatting", "validating"}:
            raise AppError(409, "JOB_BUSY", "This job is being processed; try again when it finishes")
        delete_job_objects(db, request.app.state.settings, job, target="deleted",
                           actor=principal.user_id, reason="USER_DELETED")
    return {"job_id": str(job_id), "status": "deleted"}


class ReleaseDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approve", "reject"]
    # Short administrative note (e.g. "send to printing"); never paste exam text here.
    note: str | None = Field(default=None, max_length=300)
    # Brief section 8: a paper that was HELD may only be released once the reviewer
    # confirms they compared the original and the output in Microsoft Word.
    compared_in_word: bool = False


@router.post("/jobs/{job_id}/release")
def release_job(job_id: uuid.UUID, body: ReleaseDecision, request: Request,
                principal: Principal = Depends(require_csrf)) -> dict[str, object]:
    """Approve or reject release of a verified paper. Separation of duties: the uploader can
    never release their own paper. A rejected paper can later be approved (decision changed)."""
    from ...notifications import notify

    with tenant_session(request.app.state.engine, principal.tenant_id) as db:
        job = _load_visible_job(db, principal, job_id)
        job = db.scalar(select(Job).where(Job.id == job.id).with_for_update())
        held = job.status == "needs_manual_review"
        if job.release_status not in {"pending", "rejected"} \
                or job.status not in {"complete", "needs_manual_review"}:
            raise AppError(409, "NOT_AWAITING_RELEASE", "This paper is not waiting for a release decision")
        if not can_release_job(principal, job):
            if job.created_by == principal.user_id:
                raise AppError(403, "SELF_RELEASE_FORBIDDEN", "Another person must release your own paper")
            raise AppError(403, "FORBIDDEN", "Your role cannot release this paper")
        if held and body.decision == "approve" and not body.compared_in_word:
            raise AppError(422, "WORD_COMPARISON_REQUIRED",
                           "Confirm that you compared the original and the formatted output "
                           "in Microsoft Word before releasing a paper that was held")
        if body.decision == "reject" and job.release_status == "rejected":
            raise AppError(409, "ALREADY_REJECTED", "This paper was already rejected")
        job.release_status = "approved" if body.decision == "approve" else "rejected"
        job.released_by = principal.user_id
        job.released_at = datetime.now(UTC)
        job.release_note = (body.note or "").strip() or None
        append_audit(db, principal.tenant_id, f"job.release_{job.release_status}", principal.user_id,
                     "job", str(job.id), {"has_note": bool(job.release_note)})
        notify(db, job, f"release.{job.release_status}")
        return _job_payload(job, principal=principal)
