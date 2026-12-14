"""API shell: headers, request IDs, safe errors, production config guard, log redaction."""
import io
import json
import logging

import pytest
from app.core.config import Settings
from app.core.logging import JsonFormatter, register_redaction_pattern, scrub
from app.main import create_app
from docx_engine.version import ENGINE_VERSION
from fastapi.testclient import TestClient


@pytest.fixture()
def client():
    return TestClient(create_app(Settings(env="test")), raise_server_exceptions=False)


def test_health_and_meta(client):
    assert client.get("/health/live").json() == {"status": "ok"}
    meta = client.get("/api/v1/meta").json()
    assert meta["product"] and meta["engine_version"] == ENGINE_VERSION


def test_security_headers_present(client):
    h = client.get("/health/live").headers
    assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY"
    assert h["cache-control"] == "no-store" and "default-src 'none'" in h["content-security-policy"]


def test_request_id_generated_and_sanitised(client):
    assert len(client.get("/health/live").headers["x-request-id"]) == 32
    assert client.get("/health/live", headers={"X-Request-ID": "abc12345-ok"}).headers[
        "x-request-id"] == "abc12345-ok"
    evil = client.get("/health/live", headers={"X-Request-ID": "x\r\nSet-Cookie: a=b"})
    assert "set-cookie" not in evil.headers and "\n" not in evil.headers["x-request-id"]


def test_not_found_uses_safe_envelope(client):
    r = client.get("/nope")
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"
    assert r.json()["error"]["request_id"]


def test_oversized_body_rejected_early(client):
    r = client.post("/health/live", content=b"x", headers={"Content-Length": str(50 * 1024 * 1024)})
    assert r.status_code == 413


def test_production_refuses_unsafe_defaults():
    with pytest.raises(RuntimeError) as exc:
        create_app(Settings(env="production"))
    assert "SECRET_KEY" in str(exc.value) and "COOKIE_SECURE" in str(exc.value)


def test_production_accepts_safe_config():
    s = Settings(env="production", secret_key="x" * 40, cookie_secure=True,
                 allowed_origins=["https://app.example.com"], bootstrap_token="b" * 32,
                 allowed_email_domains=["example.com"], allowed_networks=["10.0.0.0/8"],
                 trust_proxy_headers=True)
    assert s.validate_for_production() == []
    app = create_app(s)
    assert app.docs_url is None and app.openapi_url is None


def test_production_requires_bootstrap_token():
    s = Settings(env="production", secret_key="x" * 40, cookie_secure=True,
                 allowed_origins=["https://app.example.com"])
    assert any("BOOTSTRAP_TOKEN" in p for p in s.validate_for_production())


def test_logging_redacts_sensitive_keys_and_canaries():
    register_redaction_pattern(r"CANARY-[0-9a-f]{6}")
    assert scrub({"text": "paper words", "password": "p", "ok": 1}) == {
        "text": "[REDACTED]", "password": "[REDACTED]", "ok": 1}
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    lg = logging.getLogger("canary-test")
    lg.handlers, lg.propagate = [handler], False
    lg.warning("saw CANARY-abc123 in input", extra={"ctx": {"detail": "x CANARY-abc123", "n": 3}})
    line = json.loads(stream.getvalue())
    assert "CANARY-abc123" not in stream.getvalue()
    assert line["ctx"]["n"] == 3


def test_job_download_requires_authentication(client):
    import uuid

    response = client.get(f"/api/v1/jobs/{uuid.uuid4()}/download")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTH_REQUIRED"


def test_upload_requires_authentication_before_scanning(client):
    response = client.post("/api/v1/jobs/upload", files={"file": ("paper.docx", b"fake", 
                                                                       "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTH_REQUIRED"
