"""The DAM media lifecycle outbox envelope is a contract, not a convention.

Content receives these payloads through ``DamLifecycleEventRequest``
(``apps/api/content/app/schemas/dam_integration.py``), which is declared with
``extra="forbid"``. A payload that is missing any envelope field — or that
carries an extra one — is rejected on first delivery and dead-lettered, so the
event never reaches Content and the two domains silently diverge.

The regression this guards: ``media.tags_changed`` used to be written without
``contract_version`` / ``correlation_id`` / ``occurred_at`` / ``actor``, and
with ``data.source_tags_snapshot`` as a bare list of strings. ``media.deleted``
in the same module carried the full envelope, so the drift was invisible to any
test that only exercised the delete path.

2026-09-17: ``source_tags_snapshot`` was removed from the contract on both
sides. Content stores only source identity/version/availability and produces
its own tags (``implement-media-tagging-surface-and-decouple-content-tags``),
so DAM tags stay DAM-owned and ``media.tags_changed`` no longer carries a tag
payload. The envelope itself is unchanged.
"""
from __future__ import annotations

import uuid

import pytest

from routers.media import _lifecycle_event

# Mirrors DamLifecycleEventRequest in the Content schema module. Kept as an
# explicit literal (rather than an import) so the DAM suite stays runnable
# without the Content package on sys.path; the container-level round trip in
# the acceptance matrix is what proves the two definitions still agree.
ENVELOPE_FIELDS = {
    "contract_version",
    "event_id",
    "correlation_id",
    "event_type",
    "workspace_id",
    "aggregate_type",
    "aggregate_id",
    "resource_version",
    "occurred_at",
    "data",
    "actor",
}
ACTOR_FIELDS = {
    "actor_id",
    "actor_type",
    "origin_domain",
    "workspace_id",
    "role_snapshot",
    "origin_actor_id",
}


def _event(**overrides):
    base = {
        "event_id": uuid.uuid4(),
        "event_type": "media.tags_changed",
        "workspace_id": uuid.uuid4(),
        "aggregate_id": uuid.uuid4(),
        "resource_version": 2,
        "actor_id": uuid.uuid4(),
        "role_snapshot": "dam_editor",
        "data": {},
    }
    base.update(overrides)
    return _lifecycle_event(**base)


def test_envelope_carries_exactly_the_contract_fields() -> None:
    payload = _event()

    assert set(payload) == ENVELOPE_FIELDS
    assert payload["contract_version"] == "dam-content.v1"
    assert payload["aggregate_type"] == "media_file"
    assert payload["event_type"] == "media.tags_changed"


def test_actor_block_carries_exactly_the_inbound_actor_fields() -> None:
    payload = _event()

    assert set(payload["actor"]) == ACTOR_FIELDS
    assert payload["actor"]["actor_type"] == "user"
    assert payload["actor"]["origin_domain"] == "dam"
    # The contract rejects an actor whose workspace differs from the event's.
    assert payload["actor"]["workspace_id"] == payload["workspace_id"]


def test_tags_changed_carries_no_dam_tag_snapshot() -> None:
    """Content no longer consumes DAM tags, so the payload carries none.

    ``DamLifecycleData`` on the Content side is ``extra="forbid"``: emitting a
    tag snapshot here would be rejected on first delivery and dead-lettered.
    """
    payload = _event()

    assert payload["data"] == {}
    assert "source_tags_snapshot" not in payload["data"]


def test_envelope_is_json_serialisable_with_string_identifiers() -> None:
    """Every identifier is emitted as ``str``: the payload round-trips through
    the outbox ``payload_json`` column and the signed HTTP body."""
    import json

    payload = _event()

    for field in ("event_id", "correlation_id", "workspace_id", "aggregate_id"):
        assert isinstance(payload[field], str), field
        uuid.UUID(payload[field])
    assert isinstance(payload["resource_version"], int)
    # ``occurred_at`` must be an ISO-8601 instant the contract can parse.
    from datetime import datetime

    datetime.fromisoformat(payload["occurred_at"])
    json.dumps(payload)


@pytest.mark.parametrize(
    "event_type",
    ["media.tags_changed", "media.deleted"],
)
def test_media_lifecycle_events_share_one_envelope(event_type: str) -> None:
    payload = _event(event_type=event_type)

    assert set(payload) == ENVELOPE_FIELDS
    assert payload["event_type"] == event_type
