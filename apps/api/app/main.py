"""FastAPI application factory.

Purpose: assemble the app with security middleware (request IDs, security headers, body-size
limit, CORS allow-list), safe error envelopes and health routes. Auth, tenancy routes, jobs
and billing are added from Day 2 onward.
Security: refuses to start in production with unsafe settings; never echoes request bodies
or validation inputs in errors; no stack traces or content in responses or logs.
Run: ``uvicorn app.main:app`` (from apps/api).
"""
from __future__ import annotations

import logging
import re
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.engine import Engine
from starlette.exceptions import HTTPException as StarletteHTTPException

from .api.routes import (
    audit,
    auth,
    batches_jobs,
    health,
    notifications,
    profiles,
    tenancy,
    uploads,
    users,
)
from .core.access_policy import address_allowed, parse_networks
from .core.config import Settings, get_settings
from .core.errors import AppError, envelope
from .core.logging import setup_logging
from .core.ratelimit import client_address
from .db.session import make_engine

log = logging.getLogger("app")
_RID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")


def create_app(settings: Settings | None = None, engine: Engine | None = None) -> FastAPI:
    settings = settings or get_settings()
    problems = settings.validate_for_production()
    if problems:
        raise RuntimeError("Unsafe production configuration: " + "; ".join(problems))
    setup_logging(settings.log_level)
    is_prod = settings.env == "production"

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Queued notification e-mails are sent from here (app/mail_dispatch.py), only when SMTP
        # is configured; the network-isolated worker never sends mail itself.
        from .core.mailer import mail_enabled
        from .core.ratelimit import configure_limiter

        # B6: share the sign-in limit across API processes when a queue is configured.
        # With the in-process window only one replica may run, because a second process
        # starts its own empty window and an attacker alternates between them.
        backend = configure_limiter(settings)
        if backend != "redis" and is_prod:
            log.warning("rate limiter is in-process; run a single API replica",
                        extra={"ctx": {"backend": backend}})

        stop = None
        if app.state.engine is not None and mail_enabled(settings):
            from .mail_dispatch import start_dispatcher

            stop = start_dispatcher(app.state.engine, settings)
        yield
        if stop is not None:
            stop.set()

    app = FastAPI(
        lifespan=lifespan,
        title=settings.product_name,
        version=health.API_VERSION,
        docs_url=None if is_prod else "/docs",
        redoc_url=None,
        openapi_url=None if is_prod else "/api/v1/openapi.json",
    )
    app.state.settings = settings
    app.state.engine = engine

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-Request-ID", "X-CSRF-Token", "Idempotency-Key"],
    )

    school_networks = parse_networks(settings.allowed_networks)  # malformed entry: fail at start

    @app.middleware("http")
    async def request_context(request: Request, call_next):  # type: ignore[no-untyped-def]
        inbound = request.headers.get("x-request-id", "")
        request.state.request_id = inbound if _RID.match(inbound) else uuid.uuid4().hex
        if not address_allowed(client_address(request), school_networks):
            return _harden(request, envelope(request, 403, "NETWORK_NOT_ALLOWED",
                                             "This service can only be used from the school network"))
        limit = settings.max_upload_mb * 1024 * 1024 + 64 * 1024  # multipart overhead
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > limit:
            return _harden(request, envelope(request, 413, "PAYLOAD_TOO_LARGE", "Request body is too large"))
        return _harden(request, await call_next(request))

    def _harden(request: Request, response):  # type: ignore[no-untyped-def]
        """Security headers on every response, early refusals included."""
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        if not request.url.path.startswith("/docs"):
            response.headers["Cache-Control"] = "no-store"
        if settings.cookie_secure:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response

    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError):  # type: ignore[no-untyped-def]
        return envelope(request, exc.status, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):  # type: ignore[no-untyped-def]
        # Do NOT echo exc.errors(): it contains the submitted input values.
        return envelope(request, 422, "VALIDATION_ERROR", "Request validation failed")

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException):  # type: ignore[no-untyped-def]
        code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(exc.status_code, "HTTP_ERROR")
        return envelope(request, exc.status_code, code, "Request could not be completed")

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):  # type: ignore[no-untyped-def]
        log.error("unhandled error", extra={"ctx": {"type": type(exc).__name__,
                                                    "request_id": request.state.request_id}})
        return envelope(request, 500, "INTERNAL_ERROR", "Something went wrong")

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(tenancy.router)
    app.include_router(uploads.router)
    app.include_router(profiles.router)
    app.include_router(batches_jobs.router)
    app.include_router(users.router)
    app.include_router(audit.router)
    app.include_router(notifications.router)

    return app


def build_default_app() -> FastAPI:
    settings = get_settings()
    return create_app(settings, make_engine(settings.database_url))


def create() -> FastAPI:  # ``uvicorn app.main:create --factory``
    return build_default_app()
