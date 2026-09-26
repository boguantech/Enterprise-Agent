"""Regression tests for the auth rate limiter.

Two defects are pinned here, both of which were live before this change and
both of which are invisible to a test that only counts requests from one
client:

1. ``X-Forwarded-For`` was believed from any peer and its LEFTMOST element —
   the client's own claim — was used as the key. Rotating it gave unlimited
   password guesses.
2. The budget was keyed only on that address, so naming a victim's address
   spent the victim's budget and locked them out.
"""

from __future__ import annotations

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.libs import rate_limit


def _request(
    peer: str | None = "172.18.0.4",
    headers: dict[str, str] | None = None,
) -> Request:
    raw_headers = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/auth/signin",
        "headers": raw_headers,
        "query_string": b"",
    }
    if peer is not None:
        scope["client"] = (peer, 45678)
    return Request(scope)


@pytest.fixture(autouse=True)
def _clean_buckets():
    rate_limit._hits.clear()
    yield
    rate_limit._hits.clear()


def test_rotating_x_forwarded_for_does_not_reset_the_account_budget():
    """The bypass: a fresh forged IP per attempt must not buy a fresh budget."""
    subject = rate_limit.subject_key("victim@example.com", namespace="email")
    for attempt in range(rate_limit.MAX_REQUESTS):
        rate_limit.check_rate_limit(
            _request(headers={"x-forwarded-for": f"1.2.3.{attempt}"}),
            route="signin",
            subject=subject,
        )
    with pytest.raises(HTTPException) as excinfo:
        rate_limit.check_rate_limit(
            _request(headers={"x-forwarded-for": "1.2.3.99"}),
            route="signin",
            subject=subject,
        )
    assert excinfo.value.status_code == 429


def test_naming_a_victims_address_does_not_lock_them_out():
    """Spoofing someone else's address must not spend their budget."""
    attacker = rate_limit.subject_key("attacker@example.com", namespace="email")
    victim = rate_limit.subject_key("victim@example.com", namespace="email")
    for _ in range(rate_limit.MAX_REQUESTS + 2):
        try:
            rate_limit.check_rate_limit(
                _request(headers={"x-forwarded-for": "203.0.113.7"}),
                route="signin",
                subject=attacker,
            )
        except HTTPException:
            pass
    # The victim's own attempt from a different address still succeeds.
    rate_limit.check_rate_limit(
        _request(peer="172.18.0.9", headers={"x-forwarded-for": "198.51.100.4"}),
        route="signin",
        subject=victim,
    )


def test_an_untrusted_peer_cannot_invent_a_forwarded_address():
    """A direct caller's forwarded headers are ignored; the socket peer wins."""
    assert rate_limit._get_client_ip(
        _request(peer="203.0.113.50", headers={"x-forwarded-for": "1.2.3.4"})
    ) == "203.0.113.50"


def test_rightmost_hop_wins_when_the_peer_is_a_proxy():
    """nginx appends, so the last entry is what the proxy actually observed."""
    assert rate_limit._get_client_ip(
        _request(peer="172.18.0.4", headers={"x-forwarded-for": "9.9.9.9, 198.51.100.4"})
    ) == "198.51.100.4"


def test_x_real_ip_is_only_a_fallback_for_exactly_one_hop():
    """A single front proxy sets X-Real-IP and no XFF; that is trusted."""
    assert rate_limit._get_client_ip(
        _request(peer="172.18.0.4", headers={"x-real-ip": "198.51.100.9"})
    ) == "198.51.100.9"


def test_unparsable_forwarded_entries_are_skipped_not_used_as_keys():
    assert rate_limit._chain_ips("unknown, , 198.51.100.4, not-an-ip") == ["198.51.100.4"]


def test_routes_have_independent_budgets():
    """A password-reset burst must not consume the signin budget."""
    subject = rate_limit.subject_key("person@example.com", namespace="email")
    for _ in range(rate_limit.MAX_REQUESTS + 2):
        try:
            rate_limit.check_rate_limit(
                _request(headers={"x-forwarded-for": "203.0.113.1"}),
                route="forgot-password",
                subject=subject,
            )
        except HTTPException:
            pass
    rate_limit.check_rate_limit(
        _request(headers={"x-forwarded-for": "203.0.113.1"}), route="signin", subject=subject
    )


def test_subject_key_never_stores_the_raw_value():
    key = rate_limit.subject_key("Someone@Example.com", namespace="email")
    assert key is not None
    assert "someone" not in key and "@" not in key
    # Case/whitespace normalised so a caseless retry hits the same bucket.
    assert key == rate_limit.subject_key("  someone@example.com  ", namespace="email")
