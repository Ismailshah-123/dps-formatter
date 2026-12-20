"""Liveness/readiness and public meta. No tenant data, no secrets.

/health/live   process is up
/health/ready  503 unless PostgreSQL answers; also reports the Redis queue, the ClamAV scanner
               and the formatting worker ("degraded" when any is down). Without the scanner
               uploads are refused; without the queue or worker they wait and are formatted
               later. The worker counts as up while its heartbeat key in Redis has not expired.
               Both side probes together take at most PROBE_SECONDS: this route is also the
               API's container healthcheck, and the web container waits for it.
/api/v1/meta   product, API and engine versions
"""
from __future__ import annotations

from docx_engine import ENGINE_VERSION
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from ...core.bounded import Bounded

router = APIRouter()
API_VERSION = "0.1.0"
PROBE_SECONDS = 1.5
_probes = Bounded("probe", workers=4)
WORKER_HEARTBEAT_KEY = "examformatter:worker:heartbeat"  # written by apps/worker_docx/heartbeat.py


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
    side = _probes.start(PROBE_SECONDS, lambda: _probe_queue(settings.redis_url), ("down", "down"))
    scan = _probes.start(PROBE_SECONDS, lambda: _probe_clamav(settings.clamav_host, settings.clamav_port),
                         "down")
    (queue, worker), scanner = side(), scan()
    status = "ok" if queue == worker == scanner == "up" else "degraded"
    return JSONResponse({"status": status, "database": "up", "queue": queue, "scanner": scanner,
                         "worker": worker})


def _probe_queue(url: str) -> tuple[str, str]:
    """(queue, worker): does Redis answer, and is there a current worker heartbeat?"""
    try:
        import redis

        with redis.Redis.from_url(url, socket_connect_timeout=1, socket_timeout=1) as client:
            return "up", "up" if client.exists(WORKER_HEARTBEAT_KEY) else "down"
    except Exception:
        return "down", "down"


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
