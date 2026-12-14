"""Liveness/readiness and public meta. No tenant data, no secrets.

/health/live   process is up
/health/ready  503 unless PostgreSQL answers; also reports Redis queue and ClamAV scanner
               reachability ("degraded" when either is down: uploads then fail closed)
/api/v1/meta   product, API and engine versions
"""
from __future__ import annotations

from docx_engine import ENGINE_VERSION
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

router = APIRouter()
API_VERSION = "0.1.0"


@router.get("/health/live")
def live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready")
def ready(request: Request) -> JSONResponse:
    engine = getattr(request.app.state, "engine", None)
    if engine is None:
        return JSONResponse({"status": "ok", "database": "not_configured"})
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse({"status": "unavailable", "database": "down"}, status_code=503)
    settings = request.app.state.settings
    queue = _probe_redis(settings.redis_url)
    scanner = _probe_clamav(settings.clamav_host, settings.clamav_port)
    status = "ok" if queue == "up" and scanner == "up" else "degraded"
    return JSONResponse({"status": status, "database": "up", "queue": queue, "scanner": scanner})


def _probe_redis(url: str) -> str:
    try:
        import redis

        redis.Redis.from_url(url, socket_connect_timeout=1, socket_timeout=1).ping()
        return "up"
    except Exception:
        return "down"


def _probe_clamav(host: str, port: int) -> str:
    import socket

    try:
        with socket.create_connection((host, port), timeout=1) as sock:
            sock.sendall(b"zPING\0")
            return "up" if sock.recv(16).startswith(b"PONG") else "down"
    except Exception:
        return "down"


@router.get("/api/v1/meta")
def meta(request: Request) -> dict[str, str]:
    return {
        "product": request.app.state.settings.product_name,
        "api_version": API_VERSION,
        "engine_version": ENGINE_VERSION,
    }
