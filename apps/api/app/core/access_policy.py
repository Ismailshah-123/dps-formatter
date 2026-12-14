"""School-only access policy.

Purpose: two optional, settings-driven gates that keep the service inside the school.
  - Staff e-mail domains (EXAM_ALLOWED_EMAIL_DOMAINS, e.g. ["dps.edu.pk"]): only addresses in
    these domains (or their sub-domains) can be set up as the owner, invited, activated or
    signed in. Personal addresses (gmail.com, outlook.com, ...) are refused.
  - School networks (EXAM_ALLOWED_NETWORKS, CIDR list, e.g. ["10.10.0.0/16"]): every API request
    from an address outside these networks is refused with 403 NETWORK_NOT_ALLOWED. Loopback is
    always allowed so container health checks work. The client address comes from
    ratelimit.client_address, so behind the bundled proxy EXAM_TRUST_PROXY_HEADERS must be true
    (production validation enforces this).
Empty lists switch a gate off (development and tests). Production requires both to be set.
"""
from __future__ import annotations

import ipaddress
from collections.abc import Iterable

_LOOPBACK = (ipaddress.ip_network("127.0.0.0/8"), ipaddress.ip_network("::1/128"))


def normalise_domains(domains: Iterable[str]) -> list[str]:
    return [d.strip().lower().lstrip("@").rstrip(".") for d in domains if d and d.strip()]


def email_domain_allowed(email: str, domains: Iterable[str]) -> bool:
    """True when no domain list is configured, or the address's domain is listed or is a
    sub-domain of a listed one. Matching is on the whole label, so "evil-dps.edu.pk" never
    matches "dps.edu.pk"."""
    allowed = normalise_domains(domains)
    if not allowed:
        return True
    _, sep, domain = email.strip().lower().rpartition("@")
    if not sep or not domain:
        return False
    return any(domain == d or domain.endswith("." + d) for d in allowed)


def parse_networks(cidrs: Iterable[str]) -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
    """Parse CIDR strings; raises ValueError on a malformed entry (fail closed at start-up)."""
    return [ipaddress.ip_network(c.strip(), strict=False) for c in cidrs if c and c.strip()]


def address_allowed(address: str, networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network]) -> bool:
    if not networks:
        return True
    try:
        ip = ipaddress.ip_address(address.strip().split("%", 1)[0])
    except ValueError:
        return False  # unknown or garbled address: refuse
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    if any(ip in n for n in _LOOPBACK):
        return True
    return any(ip.version == n.version and ip in n for n in networks)


def school_email_ok(request: object, email: str) -> bool:
    settings = request.app.state.settings  # type: ignore[attr-defined]
    return email_domain_allowed(email, settings.allowed_email_domains)


def require_school_email(request: object, email: str) -> None:
    from .errors import AppError  # local import keeps this module free of app wiring

    if not school_email_ok(request, email):
        raise AppError(422, "EMAIL_DOMAIN_NOT_ALLOWED",
                       "Use a school e-mail address. Personal addresses cannot be used")
