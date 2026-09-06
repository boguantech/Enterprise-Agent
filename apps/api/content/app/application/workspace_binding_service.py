from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Iterable

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.asset import Asset
from app.models.content_audit_record import ContentAuditRecord
from app.models.creation import Creation
from app.models.knowledge_item import KnowledgeItem
from app.models.workspace import Workspace
from app.models.offer import Offer
from app.models.publishing_channel import PublishingChannel
from app.models.publishing_job import PublishingJob
from app.models.usage_event import UsageEvent
from app.models.user import User


@dataclass(slots=True)
class WorkspaceBindingChange:
    user_id: uuid.UUID
    old_workspace_id: uuid.UUID | None
    new_workspace_id: uuid.UUID


@dataclass(slots=True)
class WorkspaceSplitCandidate:
    user_id: uuid.UUID
    email: str
    is_admin: bool
    content_enabled: bool
    workspace_id: uuid.UUID | None
    created_at_sort_key: str


def pick_rebinding_target(
    current_workspace_id: uuid.UUID | None,
    workspace_scores: dict[uuid.UUID, int],
) -> uuid.UUID | None:
    """Return the single safe historical workspace candidate, if any.

    We only rebind when:
    - the current binding is empty/missing
    - there is exactly one alternate workspace with historical business data
    """

    if current_workspace_id and workspace_scores.get(current_workspace_id, 0) > 0:
        return None

    candidates = [
        workspace_id
        for workspace_id, score in workspace_scores.items()
        if score > 0 and workspace_id != current_workspace_id
    ]
    if len(candidates) != 1:
        return None
    return candidates[0]


def find_prunable_workspaces(
    workspace_scores: dict[uuid.UUID, int],
    bound_workspace_ids: set[uuid.UUID],
) -> set[uuid.UUID]:
    return {
        workspace_id
        for workspace_id, score in workspace_scores.items()
        if score <= 0 and workspace_id not in bound_workspace_ids
    }


def build_workspace_name(email: str) -> str:
    local_part = (email or "").split("@", 1)[0].strip()
    if not local_part:
        return "Workspace"
    local_part = local_part.replace(".", " ").replace("_", " ").replace("-", " ").strip()
    if not local_part:
        return "Workspace"
    words = [chunk for chunk in local_part.split() if chunk]
    cleaned = " ".join(words[:4]).strip()
    return cleaned or "Workspace"


def plan_single_account_workspace_splits(
    users: Iterable[WorkspaceSplitCandidate],
) -> list[uuid.UUID]:
    grouped: dict[uuid.UUID | None, list[WorkspaceSplitCandidate]] = {}
    for user in users:
        # Shared Workspace membership is the current Content tenancy model:
        # a workspace_admin and content_user deliberately collaborate in the
        # same Workspace.  This migration bridge is only for non-Content
        # legacy accounts that still require a single-account workspace.
        if user.content_enabled:
            continue
        grouped.setdefault(user.workspace_id, []).append(user)

    split_user_ids: list[uuid.UUID] = []

    for workspace_id, members in grouped.items():
        if workspace_id is None:
            split_user_ids.extend(
                user.user_id
                for user in members
                if not user.is_admin
            )
            continue

        if len(members) <= 1:
            continue

        ordered = sorted(
            members,
            key=lambda item: (
                item.created_at_sort_key,
                str(item.user_id),
            ),
        )
        admins = [user for user in ordered if user.is_admin]
        if admins:
            split_user_ids.extend(user.user_id for user in ordered if not user.is_admin)
            continue

        keeper = ordered[0]
        split_user_ids.extend(user.user_id for user in ordered if user.user_id != keeper.user_id)

    return split_user_ids


async def _collect_group_counts(
    db: AsyncSession,
    stmt: Select,
) -> dict[uuid.UUID, int]:
    rows = (await db.execute(stmt)).all()
    return {workspace_id: int(count or 0) for workspace_id, count in rows if workspace_id}


async def collect_workspace_scores(db: AsyncSession) -> dict[uuid.UUID, int]:
    scores: dict[uuid.UUID, int] = {}

    def merge(counts: dict[uuid.UUID, int]) -> None:
        for workspace_id, count in counts.items():
            scores[workspace_id] = scores.get(workspace_id, 0) + int(count or 0)

    workspace_ids = (
        await db.execute(select(Workspace.id))
    ).scalars().all()
    for workspace_id in workspace_ids:
        scores[workspace_id] = 0

    merge(
        await _collect_group_counts(
            db,
            select(Offer.workspace_id, func.count(Offer.id)).group_by(Offer.workspace_id),
        )
    )
    merge(
        await _collect_group_counts(
            db,
            select(Creation.workspace_id, func.count(Creation.id)).group_by(Creation.workspace_id),
        )
    )
    merge(
        await _collect_group_counts(
            db,
            select(PublishingChannel.workspace_id, func.count(PublishingChannel.id)).group_by(PublishingChannel.workspace_id),
        )
    )
    merge(
        await _collect_group_counts(
            db,
            select(PublishingJob.workspace_id, func.count(PublishingJob.id)).group_by(PublishingJob.workspace_id),
        )
    )
    merge(
        await _collect_group_counts(
            db,
            select(UsageEvent.workspace_id, func.count(UsageEvent.id)).group_by(UsageEvent.workspace_id),
        )
    )
    merge(
        await _collect_group_counts(
            db,
            select(ContentAuditRecord.workspace_id, func.count(ContentAuditRecord.id)).group_by(ContentAuditRecord.workspace_id),
        )
    )
    merge(
        await _collect_group_counts(
            db,
            select(Asset.scope_id, func.count(Asset.id))
            .where(Asset.scope_type == "workspace")
            .group_by(Asset.scope_id),
        )
    )
    merge(
        await _collect_group_counts(
            db,
            select(KnowledgeItem.scope_id, func.count(KnowledgeItem.id))
            .where(KnowledgeItem.scope_type == "workspace")
            .group_by(KnowledgeItem.scope_id),
        )
    )
    return scores


async def consolidate_historical_user_workspace_bindings(
    db: AsyncSession,
) -> tuple[list[WorkspaceBindingChange], list[uuid.UUID]]:
    scores = await collect_workspace_scores(db)
    users = (await db.execute(select(User).order_by(User.created_at.asc()))).scalars().all()
    changes: list[WorkspaceBindingChange] = []

    for user in users:
        target = pick_rebinding_target(user.workspace_id, scores)
        if not target or target == user.workspace_id:
            continue
        changes.append(
            WorkspaceBindingChange(
                user_id=user.id,
                old_workspace_id=user.workspace_id,
                new_workspace_id=target,
            )
        )
        user.workspace_id = target

    if changes:
        await db.flush()

    bound_workspace_ids = {
        workspace_id
        for workspace_id in (
            await db.execute(select(User.workspace_id).where(User.workspace_id.is_not(None)))
        ).scalars().all()
        if workspace_id
    }
    prunable = sorted(find_prunable_workspaces(scores, bound_workspace_ids), key=str)
    if prunable:
        workspaces = (
            await db.execute(select(Workspace).where(Workspace.id.in_(prunable)))
        ).scalars().all()
        for workspace in workspaces:
            await db.delete(workspace)

    return changes, prunable


async def ensure_single_account_workspaces(
    db: AsyncSession,
) -> list[WorkspaceBindingChange]:
    users = (await db.execute(select(User).order_by(User.created_at.asc()))).scalars().all()
    candidates = [
        WorkspaceSplitCandidate(
            user_id=user.id,
            email=user.email,
            is_admin=user.is_admin,
            content_enabled=user.content_enabled,
            workspace_id=user.workspace_id,
            created_at_sort_key=user.created_at.isoformat() if user.created_at else "",
        )
        for user in users
    ]
    split_user_ids = set(plan_single_account_workspace_splits(candidates))
    changes: list[WorkspaceBindingChange] = []

    for user in users:
        if user.id not in split_user_ids:
            continue
        workspace = Workspace(name=build_workspace_name(user.email))
        db.add(workspace)
        await db.flush()
        changes.append(
            WorkspaceBindingChange(
                user_id=user.id,
                old_workspace_id=user.workspace_id,
                new_workspace_id=workspace.id,
            )
        )
        user.workspace_id = workspace.id

    return changes
