"""Memory service — CRUD + scope-aware retrieval + prompt rendering.

The service is intentionally flat (free functions, not a class) to
match the rest of `app/application/` — most services here either expose
a class OR free functions; memory has no per-call state to encapsulate
so functions read cleaner.

Three load-bearing pieces:

1. **Scope merge** (``list_memories_for_offer``). Every assembler that
   wants the user's prefs for image or script generation on a given
   offer asks one question: "what does the user want for this offer in
   this workspace?" The answer is always offer-scoped + workspace-scoped
   memories combined, ordered most-specific-first. Surface is filtered
   to the current generator's surface plus 'all'.

2. **Cap enforcement** (``add_memory``). v1 hard cap = 50 active
   entries per scope. The cap exists to bound prompt size — a runaway
   list (100s of nearly-identical preferences) would bloat every
   generation prompt and slowly degrade quality. Reaching the cap is
   a clear signal the user should curate; we surface a 4xx with a
   clear message rather than auto-evicting old entries (would silently
   forget important rules).

3. **Prompt rendering** (``render_memories_block``). The shape of the
   suffix block is deliberately strict ("must strictly follow",
   numbered list, language-matched header). It's appended verbatim by
   each assembler — see `app/application/image_service.py` and
   `app/application/script_composer.py` callers.
"""
from __future__ import annotations

import logging
import json
import re
import uuid
from datetime import datetime, timezone
from typing import Iterable

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import AppError, NotFoundError
from app.models.memory_entry import MemoryEntry
from app.models.workspace import Workspace
from app.models.offer import Offer

logger = logging.getLogger(__name__)


# Hard cap on active entries per (scope_type, scope_id). Crossing this
# is a sign of preference sprawl; we'd rather refuse the write and
# surface a curate prompt than silently keep growing the suffix block
# the model has to read on every generation.
_MAX_ACTIVE_PER_SCOPE = 50
_ALLOWED_SURFACES = {"all", "assistant", "topic", "article", "image", "script"}
_ALLOWED_MEMORY_TYPES = {"rule", "preference", "prohibition"}
_ALLOWED_STATUSES = {"candidate", "accepted", "rejected"}


# ── CRUD ────────────────────────────────────────────────────────────


async def add_memory(
    db: AsyncSession,
    *,
    scope_type: str,
    scope_id: uuid.UUID,
    content: str,
    surface: str = "all",
    source: str = "manual",
    source_ref: str | None = None,
    status: str = "accepted",
    memory_type: str = "preference",
    source_thread_id: uuid.UUID | None = None,
    source_message_id: uuid.UUID | None = None,
    created_by_user_id: uuid.UUID | None = None,
    confidence: float | None = None,
    metadata_json: dict | None = None,
) -> MemoryEntry:
    """Persist a new memory.

    Resolves workspace_id from the scope (offer.workspace_id when
    scope_type='offer'; scope_id itself when scope_type='workspace')
    so callers don't have to pre-fetch. Raises NotFoundError if the
    scope target doesn't exist — clearer than a generic FK violation.
    """
    _validate_surface(surface)
    _validate_memory_type(memory_type)
    _validate_status(status)
    workspace_id = await _resolve_workspace_id(db, scope_type, scope_id)

    normalized = normalize_memory_content(content)
    existing = await _find_exact_duplicate(
        db,
        workspace_id=workspace_id,
        scope_type=scope_type,
        scope_id=scope_id,
        surface=surface,
        normalized_content=normalized,
    )
    if existing is not None:
        return existing

    # Cap check — count active rows for this exact scope.
    active_count = await _count_active(db, scope_type, scope_id)
    if active_count >= _MAX_ACTIVE_PER_SCOPE:
        raise AppError(
            "MEMORY_CAP_REACHED",
            f"Reached {_MAX_ACTIVE_PER_SCOPE} active memories for this "
            f"{scope_type}. Remove or deactivate older entries first.",
            400,
        )

    entry = MemoryEntry(
        workspace_id=workspace_id,
        scope_type=scope_type,
        scope_id=scope_id,
        content=content.strip(),
        surface=surface,
        source=source,
        source_ref=source_ref,
        status=status,
        memory_type=memory_type,
        confidence=confidence,
        source_thread_id=source_thread_id,
        source_message_id=source_message_id,
        created_by_user_id=created_by_user_id,
        accepted_by_user_id=created_by_user_id if status == "accepted" else None,
        accepted_at=datetime.now(timezone.utc) if status == "accepted" else None,
        metadata_json={**(metadata_json or {}), "normalized_content": normalized},
        is_active=status == "accepted",
    )
    db.add(entry)
    await db.flush()
    await db.commit()
    await db.refresh(entry)
    return entry


async def update_memory(
    db: AsyncSession,
    memory_id: uuid.UUID,
    *,
    content: str | None = None,
    surface: str | None = None,
    is_active: bool | None = None,
    memory_type: str | None = None,
    override_memory_id: uuid.UUID | None = None,
) -> MemoryEntry:
    entry = await db.get(MemoryEntry, memory_id)
    if entry is None:
        raise NotFoundError("MemoryEntry", str(memory_id))

    if content is not None:
        entry.content = content.strip()
    if surface is not None:
        _validate_surface(surface)
        entry.surface = surface
    if memory_type is not None:
        _validate_memory_type(memory_type)
        entry.memory_type = memory_type
    if override_memory_id is not None:
        target = await db.get(MemoryEntry, override_memory_id)
        if target is None or target.workspace_id != entry.workspace_id:
            raise AppError("MEMORY_OVERRIDE_INVALID", "Override target is not accessible", 400)
        entry.override_memory_id = override_memory_id
    if is_active is not None:
        entry.is_active = is_active

    await db.commit()
    await db.refresh(entry)
    return entry


async def propose_memory_candidate(
    db: AsyncSession,
    *,
    scope_type: str,
    scope_id: uuid.UUID,
    content: str,
    memory_type: str,
    surface: str = "assistant",
    source_thread_id: uuid.UUID | None = None,
    source_message_id: uuid.UUID | None = None,
    created_by_user_id: uuid.UUID | None = None,
    confidence: float | None = None,
) -> tuple[MemoryEntry, str]:
    """Create an inactive candidate, or return the existing exact duplicate."""
    workspace_id = await _resolve_workspace_id(db, scope_type, scope_id)
    normalized = normalize_memory_content(content)
    existing = await _find_exact_duplicate(
        db,
        workspace_id=workspace_id,
        scope_type=scope_type,
        scope_id=scope_id,
        surface=surface,
        normalized_content=normalized,
    )
    if existing is not None:
        return existing, "duplicate"

    applicable = await _semantic_candidates(
        db,
        workspace_id=workspace_id,
        scope_type=scope_type,
        scope_id=scope_id,
        surface=surface,
    )
    semantic_classification = "distinct"
    semantic_target_id: uuid.UUID | None = None
    if applicable:
        semantic_classification, semantic_target_id = await _classify_semantic_memory(
            db,
            content=content,
            memory_type=memory_type,
            surface=surface,
            candidates=applicable,
        )
        if semantic_classification == "duplicate" and semantic_target_id is not None:
            target = next((item for item in applicable if item.id == semantic_target_id), None)
            if target is None:
                raise AppError("MEMORY_CLASSIFIER_INVALID", "Memory classifier returned an invalid duplicate target", 502)
            return target, "duplicate"
    entry = await add_memory(
        db,
        scope_type=scope_type,
        scope_id=scope_id,
        content=content,
        surface=surface,
        source="assistant",
        status="candidate",
        memory_type=memory_type,
        source_thread_id=source_thread_id,
        source_message_id=source_message_id,
        created_by_user_id=created_by_user_id,
        confidence=confidence,
    )
    conflicts = await _find_conflicts(
        db,
        workspace_id=workspace_id,
        scope_type=scope_type,
        scope_id=scope_id,
        surface=surface,
        content=content,
    )
    if semantic_classification == "conflict" and semantic_target_id is not None:
        target = next((item for item in applicable if item.id == semantic_target_id), None)
        if target is None:
            raise AppError("MEMORY_CLASSIFIER_INVALID", "Memory classifier returned an invalid conflict target", 502)
        if all(item.id != target.id for item in conflicts):
            conflicts.append(target)
    if conflicts:
        entry.conflict_json = {"classification": "conflict", "conflicts": [str(item.id) for item in conflicts]}
        await db.commit()
        await db.refresh(entry)
    return entry, "conflict" if conflicts else "distinct"


async def accept_memory(
    db: AsyncSession,
    *,
    memory_id: uuid.UUID,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    content: str | None = None,
    override_memory_id: uuid.UUID | None = None,
) -> MemoryEntry:
    entry = await _get_workspace_memory(db, memory_id, workspace_id)
    conflicts = (entry.conflict_json or {}).get("conflicts") or []
    if conflicts and override_memory_id is None and entry.override_memory_id is None:
        raise AppError("MEMORY_OVERRIDE_REQUIRED", "Conflicting memory requires an explicit override target", 409)
    if override_memory_id is not None:
        target = await _get_workspace_memory(db, override_memory_id, workspace_id)
        if conflicts and str(target.id) not in {str(item) for item in conflicts}:
            raise AppError("MEMORY_OVERRIDE_INVALID", "Override target is not one of the conflicting memories", 409)
        entry.override_memory_id = target.id
    if content is not None:
        entry.content = content.strip()
        entry.metadata_json = {
            **(entry.metadata_json or {}),
            "normalized_content": normalize_memory_content(content),
        }
    entry.status = "accepted"
    entry.is_active = True
    entry.accepted_by_user_id = user_id
    entry.accepted_at = datetime.now(timezone.utc)
    entry.rejected_by_user_id = None
    entry.rejected_at = None
    await db.commit()
    await db.refresh(entry)
    return entry


async def reject_memory(
    db: AsyncSession,
    *,
    memory_id: uuid.UUID,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
) -> MemoryEntry:
    entry = await _get_workspace_memory(db, memory_id, workspace_id)
    entry.status = "rejected"
    entry.is_active = False
    entry.rejected_by_user_id = user_id
    entry.rejected_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(entry)
    return entry


async def delete_memory(db: AsyncSession, memory_id: uuid.UUID) -> None:
    """Hard delete. The UI's "stop using" toggle calls
    update_memory(is_active=False); DELETE is for "I never want to see
    this row again" (typos, wrong scope, etc.)."""
    entry = await db.get(MemoryEntry, memory_id)
    if entry is None:
        raise NotFoundError("MemoryEntry", str(memory_id))
    await db.delete(entry)
    await db.commit()


# ── Retrieval ────────────────────────────────────────────────────────


async def list_memories_for_offer(
    db: AsyncSession,
    *,
    offer_id: uuid.UUID,
    surface: str | None = None,
    active_only: bool = True,
) -> list[MemoryEntry]:
    """The hot-path retrieval used by every prompt assembler.

    Returns offer-scoped + workspace-scoped memories combined. Sort:
    offer-scoped before workspace-scoped (more specific first); within
    each tier, newest first (most recent feedback wins highest weight).

    `surface` filter, when set, returns entries whose surface matches
    the requested value OR equals 'all'. So a script assembler asking
    surface='script' gets all script-targeted memories AND every
    cross-cutting memory.
    """
    offer = await db.get(Offer, offer_id)
    if offer is None:
        return []

    stmt = select(MemoryEntry).where(
        MemoryEntry.workspace_id == offer.workspace_id,
        (
            (
                (MemoryEntry.scope_type == "offer")
                & (MemoryEntry.scope_id == offer_id)
            )
            | (
                (MemoryEntry.scope_type == "workspace")
                & (MemoryEntry.scope_id == offer.workspace_id)
            )
        ),
    )
    if active_only:
        stmt = stmt.where(MemoryEntry.is_active.is_(True), MemoryEntry.status == "accepted")
    if surface:
        _validate_surface(surface)
        stmt = stmt.where(MemoryEntry.surface.in_([surface, "all"]))

    rows = (await db.execute(stmt)).scalars().all()
    overridden = {m.override_memory_id for m in rows if m.scope_type == "offer" and m.override_memory_id}
    rows = [m for m in rows if m.id not in overridden]
    # Sort in Python — small lists (≤100), and the two-tier ordering
    # is easier to read than a SQL CASE expression.
    return sorted(
        rows,
        key=lambda m: (
            0 if m.scope_type == "offer" else 1,
            -m.created_at.timestamp(),
        ),
    )


async def list_memories_by_scope(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    scope_type: str | None = None,
    scope_id: uuid.UUID | None = None,
    surface: str | None = None,
    active_only: bool = True,
    status: str | None = None,
) -> list[MemoryEntry]:
    """List API entry — flexible filters for the management UI.

    Different from ``list_memories_for_offer``: this returns ONLY rows
    matching the literal (scope_type, scope_id) pair, no merge. Used
    by GET /memories with explicit query params.
    """
    stmt = select(MemoryEntry).where(MemoryEntry.workspace_id == workspace_id)
    if scope_type is not None:
        stmt = stmt.where(MemoryEntry.scope_type == scope_type)
    if scope_id is not None:
        stmt = stmt.where(MemoryEntry.scope_id == scope_id)
    if surface is not None:
        _validate_surface(surface)
        stmt = stmt.where(MemoryEntry.surface.in_([surface, "all"]))
    if active_only:
        stmt = stmt.where(MemoryEntry.is_active.is_(True), MemoryEntry.status == "accepted")
    if status and status != "all":
        _validate_status(status)
        stmt = stmt.where(MemoryEntry.status == status)

    rows = (await db.execute(stmt)).scalars().all()
    return sorted(rows, key=lambda m: -m.created_at.timestamp())


# ── Prompt rendering ────────────────────────────────────────────────


def render_memories_block(
    memories: Iterable[MemoryEntry], lang: str = "zh"
) -> str:
    """Format memories as a prompt suffix. Empty list → empty string
    (caller can `prompt += render_memories_block(...)` unconditionally).

    Why suffix vs. prefix:
      * Prefix would mix with the brief and risk being treated as part
        of the scene description.
      * Suffix is positioned as the LAST instruction the model reads,
        which models weight more heavily for constraint compliance —
        and the wording explicitly says "with conflicts above, this
        section wins".

    Why language-matched header (not UI-locale): the rest of the
    prompt is in the article / brief language; flipping just the
    header to UI locale would visually break the prompt for the model.
    """
    items = [m for m in memories if (m.content or "").strip()]
    if not items:
        return ""

    if lang.startswith("en"):
        header = (
            "User preferences (must strictly follow; "
            "where this conflicts with rules above, this section wins):"
        )
    else:
        header = (
            "用户偏好（必须严格遵守；"
            "与上文规则冲突时以本节为准）："
        )

    lines = [header]
    for i, m in enumerate(items, start=1):
        lines.append(f"{i}. {m.content.strip()}")

    return "\n\n---\n" + "\n".join(lines) + "\n---"


# ── Internal helpers ────────────────────────────────────────────────


async def _resolve_workspace_id(
    db: AsyncSession, scope_type: str, scope_id: uuid.UUID
) -> uuid.UUID:
    if scope_type == "workspace":
        workspace = await db.get(Workspace, scope_id)
        if workspace is None:
            raise NotFoundError("Workspace", str(scope_id))
        return workspace.id
    if scope_type == "offer":
        offer = await db.get(Offer, scope_id)
        if offer is None:
            raise NotFoundError("Offer", str(scope_id))
        return offer.workspace_id
    raise AppError(
        "INVALID_SCOPE_TYPE",
        f"scope_type must be 'workspace' or 'offer', got {scope_type!r}",
        400,
    )


def _validate_surface(surface: str) -> None:
    if surface not in _ALLOWED_SURFACES:
        raise AppError(
            "INVALID_MEMORY_SURFACE",
            "surface must be one of: all, assistant, topic, article, image, script",
            400,
        )


def _validate_memory_type(memory_type: str) -> None:
    if memory_type not in _ALLOWED_MEMORY_TYPES:
        raise AppError("INVALID_MEMORY_TYPE", "memory_type must be rule, preference, or prohibition", 400)


def _validate_status(status: str) -> None:
    if status not in _ALLOWED_STATUSES:
        raise AppError("INVALID_MEMORY_STATUS", "status must be candidate, accepted, or rejected", 400)


def normalize_memory_content(content: str) -> str:
    return re.sub(r"\s+", " ", content.strip()).casefold()


async def _find_exact_duplicate(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    scope_type: str,
    scope_id: uuid.UUID,
    surface: str,
    normalized_content: str,
) -> MemoryEntry | None:
    rows = (
        await db.execute(
            select(MemoryEntry).where(
                MemoryEntry.workspace_id == workspace_id,
                MemoryEntry.scope_type == scope_type,
                MemoryEntry.scope_id == scope_id,
                MemoryEntry.surface == surface,
                MemoryEntry.status.in_(["candidate", "accepted"]),
            )
        )
    ).scalars().all()
    return next((row for row in rows if normalize_memory_content(row.content) == normalized_content), None)


async def _get_workspace_memory(
    db: AsyncSession, memory_id: uuid.UUID, workspace_id: uuid.UUID
) -> MemoryEntry:
    entry = await db.get(MemoryEntry, memory_id)
    if entry is None:
        raise NotFoundError("MemoryEntry", str(memory_id))
    if entry.workspace_id != workspace_id:
        raise AppError("MEMORY_FORBIDDEN", "Memory is not accessible for this workspace", 403)
    return entry


async def _count_active(
    db: AsyncSession, scope_type: str, scope_id: uuid.UUID
) -> int:
    stmt = select(func.count(MemoryEntry.id)).where(
        MemoryEntry.scope_type == scope_type,
        MemoryEntry.scope_id == scope_id,
        MemoryEntry.is_active.is_(True),
        MemoryEntry.status == "accepted",
    )
    return int((await db.execute(stmt)).scalar_one() or 0)


async def _find_conflicts(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    scope_type: str,
    scope_id: uuid.UUID,
    surface: str,
    content: str,
) -> list[MemoryEntry]:
    """Small deterministic conflict screen before optional model review.

    Offer rules may override accepted Workspace rules. We intentionally keep
    this lexical and bounded; the model gateway is not called from a write
    transaction, and a false positive remains a candidate requiring explicit
    override rather than silently changing an accepted rule.
    """
    if scope_type != "offer":
        return []
    rows = (
        await db.execute(
            select(MemoryEntry).where(
                MemoryEntry.workspace_id == workspace_id,
                MemoryEntry.scope_type == "workspace",
                MemoryEntry.status == "accepted",
                MemoryEntry.is_active.is_(True),
                MemoryEntry.surface.in_([surface, "all"]),
            )
        )
    ).scalars().all()
    candidate_tokens = set(re.findall(r"[\w\u4e00-\u9fff]+", normalize_memory_content(content)))
    polarity = any(token in normalize_memory_content(content) for token in ("不要", "禁止", "never", "avoid", "不"))
    conflicts: list[MemoryEntry] = []
    for row in rows:
        existing_tokens = set(re.findall(r"[\w\u4e00-\u9fff]+", normalize_memory_content(row.content)))
        overlap = len(candidate_tokens & existing_tokens)
        existing_polarity = any(token in normalize_memory_content(row.content) for token in ("不要", "禁止", "never", "avoid", "不"))
        if (overlap >= 2 and polarity != existing_polarity) or (overlap >= 1 and polarity and existing_polarity and candidate_tokens != existing_tokens):
            conflicts.append(row)
    return conflicts


async def _semantic_candidates(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    scope_type: str,
    scope_id: uuid.UUID,
    surface: str,
) -> list[MemoryEntry]:
    """Load a bounded, applicable set for semantic duplicate/conflict review."""
    conditions = [
        (MemoryEntry.scope_type == scope_type) & (MemoryEntry.scope_id == scope_id),
    ]
    if scope_type == "offer":
        conditions.append(
            (MemoryEntry.scope_type == "workspace") & (MemoryEntry.scope_id == workspace_id)
        )
    from sqlalchemy import or_

    return list(
        (
            await db.execute(
                select(MemoryEntry)
                .where(
                    MemoryEntry.workspace_id == workspace_id,
                    MemoryEntry.status.in_(["candidate", "accepted"]),
                    MemoryEntry.surface.in_([surface, "all"]),
                    or_(*conditions),
                )
                .order_by(MemoryEntry.updated_at.desc())
                .limit(20)
            )
        )
        .scalars()
        .all()
    )


async def _classify_semantic_memory(
    db: AsyncSession,
    *,
    content: str,
    memory_type: str,
    surface: str,
    candidates: list[MemoryEntry],
) -> tuple[str, uuid.UUID | None]:
    """Classify one candidate through the existing Assistant model gateway.

    There is no Stub or lexical success fallback here. If semantic comparison
    is required but the configured Provider cannot perform it, candidate
    creation fails visibly and the transaction creates no Memory row.
    """
    from app.adapters.ai import StubAIAdapter, get_ai_adapter

    adapter = await get_ai_adapter(db, scene_key="assistant", model_type="text_llm")
    if isinstance(adapter, StubAIAdapter) or not hasattr(adapter, "_chat"):
        raise AppError(
            "ASSISTANT_PROVIDER_REQUIRED",
            "Assistant Provider with native model support is required for Memory classification",
            409,
        )
    candidate_payload = [
        {
            "id": str(item.id),
            "scope_type": item.scope_type,
            "surface": item.surface,
            "memory_type": item.memory_type,
            "content": item.content,
        }
        for item in candidates
    ]
    system = (
        "Classify the proposed durable content rule against the bounded existing list. "
        "Return strict JSON only: {\"classification\":\"duplicate|conflict|distinct\","
        "\"target_id\":\"uuid or null\"}. Duplicate means same durable instruction; "
        "conflict means incompatible instructions; otherwise distinct."
    )
    user = json.dumps(
        {
            "proposal": {"content": content, "memory_type": memory_type, "surface": surface},
            "existing": candidate_payload,
        },
        ensure_ascii=False,
    )
    try:
        raw = await adapter._chat(system, user, temperature=0.0, max_tokens=256)
        data = json.loads(raw)
        classification = str(data.get("classification") or "")
        if classification not in {"duplicate", "conflict", "distinct"}:
            raise ValueError("invalid classification")
        target_id = uuid.UUID(str(data["target_id"])) if data.get("target_id") else None
        if classification != "distinct" and target_id is None:
            raise ValueError("missing target_id")
        return classification, target_id
    except Exception as exc:
        raise AppError(
            "MEMORY_CLASSIFIER_FAILED",
            "Memory duplicate/conflict classification failed",
            502,
        ) from exc
