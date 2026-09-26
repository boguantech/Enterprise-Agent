"""In-memory sliding-window rate limiter (no external dependencies).

Buckets are keyed on TWO independent keys, and a request must pass BOTH:

* the transport identity of the caller (``_get_client_ip``), and
* the authenticated subject of the request where one is available
  (``signin`` uses the submitted email, ``reset-password`` the reset token).

Single-key limiting was bypassable in production: ``X-Forwarded-For`` is the
only forwarded header this service sees, and the leftmost element of that
header is whatever the client sent (``deploy/edge/nginx.conf.template`` uses
``$proxy_add_x_forwarded_for``, which APPENDS). Rotating it gave unlimited
password guesses at 5 requests/second, and naming a victim's IP spent their
budget so every later signin for them answered 429 — an unauthenticated
denial-of-sign-in. The subject key closes both: the attacker's budget for
``victim@example.com`` is exhausted after 5 attempts no matter how many
transport identities they invent.

This is still a single-process store. Under multiple content-api replicas each
process keeps its own window, so the effective limit is ``MAX_REQUESTS`` per
replica; DAM's AGENTS.md rule is that business correctness must not introduce
Redis, and this limiter is a defence-in-depth throttle rather than a
correctness guard.
"""

from __future__ import annotations

import hashlib
import ipaddress
import random
import time
import threading
from collections import defaultdict

from fastapi import HTTPException, Request

MAX_REQUESTS = 5
WINDOW_SECONDS = 60
_CLEANUP_PROBABILITY = 0.01  # 1% chance per request to clean up stale entries


def _budget() -> tuple[int, int]:
    """(max_requests, window_seconds) from settings, falling back to the module
    defaults when settings is unavailable (e.g. a unit test importing only this
    module). Read per call so an operator can change it without a code edit."""
    try:
        from app.config import settings
    except Exception:  # pragma: no cover - import-time configuration problem
        return MAX_REQUESTS, WINDOW_SECONDS
    return (
        getattr(settings, "AUTH_RATE_LIMIT_MAX_REQUESTS", MAX_REQUESTS) or MAX_REQUESTS,
        getattr(settings, "AUTH_RATE_LIMIT_WINDOW_SECONDS", WINDOW_SECONDS) or WINDOW_SECONDS,
    )

# Private/link-local ranges a reverse proxy is expected to sit in. A forwarded
# header is only believed when the request actually arrived from one of them;
# otherwise the header is attacker-supplied text and is ignored entirely.
_TRUSTED_PEER_NETS = tuple(
    ipaddress.ip_network(cidr)
    for cidr in (
        "127.0.0.0/8",
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "::1/128",
    )
)

_lock = threading.Lock()
_hits: dict[str, list[float]] = defaultdict(list)


def _is_trusted_peer(host: str | None) -> bool:
    if not host:
        return False
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        # A hostname rather than a literal address. Docker's embedded DNS can
        # surface one; treat a bare name as trusted only when it is loopback.
        return host in {"localhost"}
    return any(addr in net for net in _TRUSTED_PEER_NETS)


def _chain_ips(forwarded: str) -> list[str]:
    """Addresses in ``X-Forwarded-For``, leftmost (client) first."""
    out: list[str] = []
    for part in forwarded.split(","):
        candidate = part.strip()
        if not candidate:
            continue
        # Strip an optional ``:port``; bare IPv6 addresses are bracketed.
        if candidate.startswith("["):
            candidate = candidate[1 : candidate.find("]")] if "]" in candidate else candidate
        elif candidate.count(":") == 1:
            candidate = candidate.split(":", 1)[0]
        try:
            ipaddress.ip_address(candidate)
        except ValueError:
            # Not an address (``unknown``, a hostname, junk). Skip it rather
            # than keying the bucket on unparsable text.
            continue
        out.append(candidate)
    return out


def _get_client_ip(request: Request) -> str:
    """Best available transport identity, or ``"unknown"``.

    When the request arrived from a proxy, the address that proxy observed is
    the RIGHTMOST ``X-Forwarded-For`` entry (each hop appends), falling back to
    ``X-Real-IP`` and then to the socket peer. The leftmost entry is never used
    — it is the client's own claim about itself.

    When the request did NOT come from a trusted peer the forwarded headers are
    discarded and the socket peer is used, so a directly reachable content-api
    cannot be fooled by an invented header.
    """
    peer = request.client.host if request.client else None
    if not _is_trusted_peer(peer):
        return peer or "unknown"

    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        chain = _chain_ips(forwarded)
        if chain:
            return chain[-1]
    real_ip = (request.headers.get("x-real-ip") or "").strip()
    if real_ip:
        try:
            ipaddress.ip_address(real_ip)
        except ValueError:
            pass
        else:
            return real_ip
    return peer or "unknown"


def subject_key(value: str | None, *, namespace: str) -> str | None:
    """Bucket key for the authenticated subject of a request.

    The value is hashed rather than stored so the limiter's memory never holds
    a raw email address or reset token. ``None`` means "no subject", and the
    caller must then refuse to run unmetered (see ``check_rate_limit``).
    """
    if not value:
        return None
    digest = hashlib.sha256(value.strip().lower().encode()).hexdigest()[:32]
    return f"{namespace}:{digest}"


def check_rate_limit(
    request: Request,
    *,
    subject: str | None = None,
    route: str | None = None,
) -> None:
    """Raise 429 when any bucket for this request exceeds its budget.

    ``route`` separates the budgets of the three auth endpoints; without it a
    burst of password resets would consume the signin budget, which is its own
    trivial denial of service. ``subject`` (already namespaced by
    ``subject_key``) adds the second, transport-independent key.
    """
    keys = [f"{route or 'default'}|ip:{_get_client_ip(request)}"]
    if subject:
        keys.append(f"{route or 'default'}|{subject}")

    max_requests, window_seconds = _budget()
    now = time.monotonic()
    cutoff = now - window_seconds

    with _lock:
        for key in keys:
            timestamps = [t for t in _hits[key] if t > cutoff]
            if len(timestamps) >= max_requests:
                # Record the attempt before refusing so a blocked client keeps
                # its window warm instead of probing for a free slot.
                _hits[key] = timestamps + [now]
                raise HTTPException(
                    429,
                    "Too many requests, please try again later",
                    headers={"Retry-After": str(window_seconds)},
                )
            _hits[key] = timestamps + [now]

        # Probabilistic cleanup of stale keys to prevent unbounded memory growth
        if random.random() < _CLEANUP_PROBABILITY:
            stale = [k for k, v in _hits.items() if k not in keys and all(t <= cutoff for t in v)]
            for k in stale:
                del _hits[k]
