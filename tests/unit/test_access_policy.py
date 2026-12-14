"""School-only access gates: e-mail domains and school networks (core.access_policy)."""
import pytest
from app.core.access_policy import address_allowed, email_domain_allowed, parse_networks
from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient


def test_email_domain_matching_is_whole_label():
    d = ["dps.edu.pk", "@Staff.DPS.edu.pk"]
    assert email_domain_allowed("t@dps.edu.pk", d)
    assert email_domain_allowed("T@Junior.DPS.edu.pk", d)
    assert email_domain_allowed("t@staff.dps.edu.pk", d)
    for bad in ("t@gmail.com", "t@evil-dps.edu.pk", "t@dps.edu.pk.evil.com", "dps.edu.pk", "t@"):
        assert not email_domain_allowed(bad, d), bad
    assert email_domain_allowed("anyone@gmail.com", [])  # gate off when unset


def test_network_matching():
    nets = parse_networks(["10.10.0.0/16", "192.168.5.0/24"])
    assert address_allowed("10.10.3.4", nets) and address_allowed("192.168.5.9", nets)
    assert address_allowed("::ffff:10.10.3.4", nets)
    assert address_allowed("127.0.0.1", nets) and address_allowed("::1", nets)  # health checks
    for bad in ("8.8.8.8", "10.11.0.1", "unknown", "", "2001:db8::1"):
        assert not address_allowed(bad, nets), bad
    assert address_allowed("8.8.8.8", [])
    with pytest.raises(ValueError):
        parse_networks(["10.10.0.0/33"])


def _client(**kw):
    return TestClient(create_app(Settings(env="test", **kw)), raise_server_exceptions=False)


def test_requests_from_outside_school_network_are_refused():
    c = _client(allowed_networks=["10.10.0.0/16"], trust_proxy_headers=True)
    r = c.get("/health/live", headers={"X-Real-IP": "8.8.8.8"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "NETWORK_NOT_ALLOWED"
    assert r.headers.get("X-Request-ID")
    assert c.get("/health/live", headers={"X-Real-IP": "10.10.20.30"}).status_code == 200
    # Without a trusted proxy header the socket address decides (TestClient: "testclient").
    assert _client(allowed_networks=["10.10.0.0/16"]).get("/health/live").status_code == 403
    assert _client().get("/health/live").status_code == 200


def test_malformed_network_fails_at_startup():
    with pytest.raises(ValueError):
        create_app(Settings(env="test", allowed_networks=["not-a-network"]))


def test_production_requires_school_gates():
    base = dict(env="production", secret_key="x" * 40, cookie_secure=True,
                allowed_origins=["https://exam.dps.edu.pk"], bootstrap_token="b" * 32)
    problems = " ".join(Settings(**base).validate_for_production())
    assert "ALLOWED_EMAIL_DOMAINS" in problems and "ALLOWED_NETWORKS" in problems
    problems = " ".join(Settings(**base, allowed_email_domains=["dps.edu.pk"],
                                 allowed_networks=["10.10.0.0/16"]).validate_for_production())
    assert "TRUST_PROXY_HEADERS" in problems
    ok = Settings(**base, allowed_email_domains=["dps.edu.pk"], allowed_networks=["10.10.0.0/16"],
                  trust_proxy_headers=True)
    assert ok.validate_for_production() == []
