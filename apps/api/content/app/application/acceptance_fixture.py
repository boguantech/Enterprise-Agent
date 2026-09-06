"""Audited, disposable Content-only fixtures for acceptance replay.

This module is deliberately not imported by the API router and exposes no
production endpoint.  It exists so acceptance scripts and integration tests
can share one narrow seam for the facts that the public product APIs cannot
create without an external platform or a configured provider.

The factory refuses to create or accept external success facts.  In
particular, it never creates a PlatformAccount, TaskRun, remote id, provider
completed result, platform evidence, or a real-user/history mutation.
"""
from __future__ import annotations

import asyncio
import os
import re
import uuid
from dataclasses import dataclass
from typing import Any, ClassVar

from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.assistant_service import AssistantService
from app.application.creation_service import CreationService
from app.application.offer_service import OfferService
from app.application.publishing_service import PublishingService
from app.models.assistant_message import AssistantMessage
from app.models.assistant_thread import AssistantThread
from app.models.creation import Creation
from app.models.memory_entry import MemoryEntry
from app.models.offer import Offer
from app.models.publishing_job import PublishingJob
from app.models.strategy_simulation import StrategySimulationReview
from app.models.task_run import TaskRun
from app.models.user import User
from app.schemas.creation import CreationCreate
from app.schemas.offer import OfferCreate
from app.schemas.publishing_executor import ExternalExecutionRef


class AcceptanceFixtureError(RuntimeError):
    """Raised when the acceptance seam would cross its safety boundary."""


class AcceptanceFixtureCleanupError(AcceptanceFixtureError):
    def __init__(self, message: str, *, residual_ids: dict[str, list[str]] | None = None):
        super().__init__(message)
        self.residual_ids = residual_ids or {}


@dataclass(frozen=True)
class AcceptanceFixtureIds:
    run_id: str
    actor_user_id: uuid.UUID
    workspace_id: uuid.UUID
    offer_id: uuid.UUID
    creation_id: uuid.UUID
    publishing_job_id: uuid.UUID
    review_id: uuid.UUID
    thread_id: uuid.UUID
    memory_id: uuid.UUID

    def as_public_dict(self) -> dict[str, str]:
        """Return IDs safe for an internal manifest (never secrets or raw facts)."""
        return {
            "run_id": self.run_id,
            "workspace_id": str(self.workspace_id),
            "offer_id": str(self.offer_id),
            "creation_id": str(self.creation_id),
            "publishing_job_id": str(self.publishing_job_id),
            "review_id": str(self.review_id),
            "thread_id": str(self.thread_id),
            "memory_id": str(self.memory_id),
        }


@dataclass(frozen=True)
class AcceptanceBaseline:
    """ID-only baseline for proving unrelated workspace rows were untouched."""

    workspace_ids: dict[str, frozenset[uuid.UUID]]
    task_run_ids: frozenset[uuid.UUID]


@dataclass(frozen=True)
class AcceptanceFixture:
    ids: AcceptanceFixtureIds
    baseline: AcceptanceBaseline

    def manifest(self) -> dict[str, Any]:
        return {
            "fixture": self.ids.as_public_dict(),
            "baseline": {
                name: sorted(str(item) for item in values)
                for name, values in self.baseline.workspace_ids.items()
            },
            "task_run_ids": sorted(str(item) for item in self.baseline.task_run_ids),
        }


@dataclass(frozen=True)
class AcceptanceLegacyFixtureIds:
    run_id: str
    actor_user_id: uuid.UUID
    workspace_id: uuid.UUID
    legacy_publishing_job_id: uuid.UUID
    orphan_publishing_job_id: uuid.UUID
    missing_creation_id: uuid.UUID
    array_creation_id: uuid.UUID
    scalar_creation_id: uuid.UUID

    def as_public_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "workspace_id": str(self.workspace_id),
            "shapes": [
                {
                    "type": "publishing_job_legacy_approval_status",
                    "id": str(self.legacy_publishing_job_id),
                },
                {
                    "type": "publishing_job_orphan_creation",
                    "id": str(self.orphan_publishing_job_id),
                    "missing_creation_id": str(self.missing_creation_id),
                },
                {
                    "type": "creation_structured_content_array",
                    "id": str(self.array_creation_id),
                },
                {
                    "type": "creation_structured_content_scalar",
                    "id": str(self.scalar_creation_id),
                },
            ],
        }


@dataclass(frozen=True)
class AcceptanceLegacyFixture:
    ids: AcceptanceLegacyFixtureIds
    baseline: AcceptanceBaseline

    def manifest(self) -> dict[str, Any]:
        return {
            "fixture": self.ids.as_public_dict(),
            "baseline": {
                name: sorted(str(item) for item in values)
                for name, values in self.baseline.workspace_ids.items()
            },
            "task_run_ids": sorted(str(item) for item in self.baseline.task_run_ids),
        }


class AcceptanceFixtureFactory:
    """Create and clean one isolated Content acceptance fixture."""

    _PREFIX_RE: ClassVar[re.Pattern[str]] = re.compile(r"^acceptance-[a-z0-9][a-z0-9-]{2,119}$")
    _WORKSPACE_MODELS: ClassVar[dict[str, Any]] = {
        "offers": Offer,
        "creations": Creation,
        "publishing_jobs": PublishingJob,
        "reviews": StrategySimulationReview,
        "threads": AssistantThread,
        "messages": AssistantMessage,
        "memories": MemoryEntry,
    }

    def __init__(self, session: AsyncSession, *, actor_email: str | None = None):
        self.session = session
        self.actor_email = actor_email or os.getenv("ACCEPTANCE_EMAIL", "acceptance-admin@example.com")

    @classmethod
    def require_enabled(cls) -> None:
        if os.getenv("CONTENT_ACCEPTANCE_FIXTURES") != "1":
            raise AcceptanceFixtureError(
                "Acceptance fixtures are disabled; set CONTENT_ACCEPTANCE_FIXTURES=1 for an explicit test run"
            )

    @classmethod
    def validate_run_id(cls, run_id: str) -> str:
        value = str(run_id or "").strip().lower()
        if not cls._PREFIX_RE.fullmatch(value):
            raise AcceptanceFixtureError(
                "run_id must match acceptance-<run-id> and contain only lowercase letters, numbers, and hyphens"
            )
        return value

    @staticmethod
    def build_local_draft_fact(*, platform: str = "xiaohongshu") -> dict[str, Any]:
        """Build the only external-execution fact legal for this factory.

        ``local_draft_saved`` is an internal same-profile draft fact.  It has
        no remote id, task run, evidence reference, platform completion, or
        provider completion and is explicitly marked unavailable externally.
        """
        if platform not in {"xiaohongshu", "wechat_official_account"}:
            raise AcceptanceFixtureError("Acceptance draft fixtures support only the existing draft platforms")
        return ExternalExecutionRef(
            platform=platform,
            mode="draft",
            status="local_draft_saved",
            draft_status="local_draft_saved",
            confirmation_scope="same_profile_local",
            local_draft_id="acceptance-local-draft-fact",
            availability="unavailable",
            availability_reason="acceptance fixture is Content-only; no platform account is used",
            status_summary="内容侧临时草稿事实，未由平台核验",
            evidence_refs=[],
            public_observation_status="not_started",
        ).model_dump(mode="json")

    @classmethod
    def reject_external_truth(cls, external: dict[str, Any]) -> None:
        """Reject caller-provided data that could masquerade as platform truth."""
        status = str(external.get("status") or "")
        forbidden_statuses = {"draft_saved", "completed", "provider_completed"}
        if status in forbidden_statuses:
            raise AcceptanceFixtureError(f"Acceptance fixture cannot create external status: {status}")
        forbidden_fields = {
            "remote_id",
            "remote_url",
            "task_id",
            "task_run_id",
            "platform_timestamp",
            "evidence_refs",
            "public_candidates",
            "public_candidate_confirmation",
        }
        present = sorted(key for key in forbidden_fields if external.get(key))
        if present:
            raise AcceptanceFixtureError(
                "Acceptance fixture cannot fabricate external facts: " + ", ".join(present)
            )
        if status != "local_draft_saved":
            raise AcceptanceFixtureError("Acceptance fixture external status must be local_draft_saved")

    async def create(self, *, run_id: str, platform: str = "xiaohongshu") -> AcceptanceFixture:
        self.require_enabled()
        normalized_run_id = self.validate_run_id(run_id)
        actor = await self.session.scalar(select(User).where(User.email == self.actor_email))
        if actor is None or actor.workspace_id is None:
            raise AcceptanceFixtureError(f"Acceptance actor is not bound to a workspace: {self.actor_email}")

        baseline = await self._capture_baseline(actor.workspace_id)
        review_id = uuid.uuid4()
        memory_id = uuid.uuid4()

        offer = await OfferService(self.session).create(
            OfferCreate(
                workspace_id=actor.workspace_id,
                name=f"{normalized_run_id}-offer",
                description="Content-only disposable acceptance offer",
                conv_value_cny=100.0,
                learning_rate_gamma=0.5,
            )
        )
        offer_id = offer.id

        creation = await CreationService(self.session).create(
            CreationCreate(
                workspace_id=actor.workspace_id,
                offer_id=offer_id,
                title=f"{normalized_run_id}-creation",
                content="Content-only disposable acceptance fixture; no external send.",
                content_type="article",
                tags=["acceptance-disposable"],
                source_app="acceptance_fixture",
                source_note=normalized_run_id,
                structured_content={
                    "platform_id": platform,
                    "oransim_prediction": {
                        "status": "internal_fixture_projection",
                        "roi_p50": 2.0,
                        "per_platform": {platform: {"roi": 2.0}},
                        "source": "acceptance-local-prediction-fact",
                    },
                },
            )
        )
        creation_id = creation.id

        publishing_job = await PublishingService(self.session).create_compatibility_approved_job(
            workspace_id=actor.workspace_id,
            creation=creation,
            snapshot_overrides={
                "acceptance_run_id": normalized_run_id,
                "source_platform_id": platform,
            },
        )
        external = self.build_local_draft_fact(platform=platform)
        self.reject_external_truth(external)
        publishing_job.remote_refs = {"external_execution": external}

        review = StrategySimulationReview(
            id=review_id,
            workspace_id=actor.workspace_id,
            offer_id=offer_id,
            creation_id=creation_id,
            platform=platform,
            status="failed",
            review_summary={
                "acceptance_run_id": normalized_run_id,
                "fixture_state": "terminal_retry_prerequisite",
            },
            error_message="Acceptance-only retry prerequisite; no Oransim execution is claimed.",
        )
        self.session.add(review)

        thread = await AssistantService(self.session).create_thread(
            workspace_id=actor.workspace_id,
            title=f"{normalized_run_id}-assistant",
            focus_offer_id=offer_id,
            created_by_user_id=actor.id,
        )
        thread_id = thread.id
        memory = MemoryEntry(
            id=memory_id,
            workspace_id=actor.workspace_id,
            scope_type="workspace",
            scope_id=actor.workspace_id,
            surface="assistant",
            content=f"{normalized_run_id} disposable assistant memory candidate",
            status="candidate",
            memory_type="preference",
            confidence=0.5,
            source="assistant",
            is_active=False,
            source_thread_id=thread_id,
            created_by_user_id=actor.id,
            metadata_json={"acceptance_run_id": normalized_run_id},
        )
        self.session.add(memory)
        await self.session.flush()
        await self.session.refresh(offer)
        await self.session.refresh(creation)
        await self.session.refresh(publishing_job)
        await self.session.refresh(review)
        await self.session.refresh(thread)
        await self.session.refresh(memory)

        return AcceptanceFixture(
            ids=AcceptanceFixtureIds(
                run_id=normalized_run_id,
                actor_user_id=actor.id,
                workspace_id=actor.workspace_id,
                offer_id=offer.id,
                creation_id=creation.id,
                publishing_job_id=publishing_job.id,
                review_id=review.id,
                thread_id=thread.id,
                memory_id=memory.id,
            ),
            baseline=baseline,
        )

    async def create_legacy_shapes(self, *, run_id: str) -> AcceptanceLegacyFixture:
        """Create audited historical shapes that normal product writes reject.

        This acceptance-only seam intentionally uses the existing ORM models,
        never raw SQL. The rows contain no platform account, remote identity,
        TaskRun, provider result, evidence reference, or external success fact.
        """
        self.require_enabled()
        normalized_run_id = self.validate_run_id(run_id)
        actor = await self.session.scalar(select(User).where(User.email == self.actor_email))
        if actor is None or actor.workspace_id is None:
            raise AcceptanceFixtureError(f"Acceptance actor is not bound to a workspace: {self.actor_email}")

        baseline = await self._capture_baseline(actor.workspace_id)
        missing_creation_id = uuid.uuid4()
        array_creation = Creation(
            workspace_id=actor.workspace_id,
            title=f"{normalized_run_id}-structured-array",
            content="Audited historical JSON array shape.",
            content_type="article",
            tags=["acceptance-disposable"],
            source_app="acceptance_fixture",
            source_note=normalized_run_id,
            structured_content=[{"legacy_section": "array"}],
        )
        scalar_creation = Creation(
            workspace_id=actor.workspace_id,
            title=f"{normalized_run_id}-structured-scalar",
            content="Audited historical JSON scalar shape.",
            content_type="article",
            tags=["acceptance-disposable"],
            source_app="acceptance_fixture",
            source_note=normalized_run_id,
            structured_content="legacy-scalar",
        )
        self.session.add_all([array_creation, scalar_creation])
        await self.session.flush()

        legacy_job = PublishingJob(
            workspace_id=actor.workspace_id,
            creation_id=array_creation.id,
            source_platform_id=None,
            payload_snapshot={
                "acceptance_run_id": normalized_run_id,
                "title": f"{normalized_run_id}-legacy-status",
                "content": "Content-only historical status fixture.",
                "content_type": "article",
            },
            review_status="sent",
            approval_status="accepted",
            dispatch_status="not_requested",
            status="sent",
        )
        orphan_job = PublishingJob(
            workspace_id=actor.workspace_id,
            creation_id=missing_creation_id,
            source_platform_id=None,
            payload_snapshot={
                "acceptance_run_id": normalized_run_id,
                "title": f"{normalized_run_id}-orphan-creation",
                "content": "Content-only orphan association fixture.",
                "content_type": "article",
            },
            review_status="delivered",
            approval_status="rejected",
            dispatch_status="not_requested",
            status="failed",
        )
        self.session.add_all([legacy_job, orphan_job])
        await self.session.flush()

        return AcceptanceLegacyFixture(
            ids=AcceptanceLegacyFixtureIds(
                run_id=normalized_run_id,
                actor_user_id=actor.id,
                workspace_id=actor.workspace_id,
                legacy_publishing_job_id=legacy_job.id,
                orphan_publishing_job_id=orphan_job.id,
                missing_creation_id=missing_creation_id,
                array_creation_id=array_creation.id,
                scalar_creation_id=scalar_creation.id,
            ),
            baseline=baseline,
        )

    async def cleanup_legacy_shapes(
        self,
        fixture: AcceptanceLegacyFixture,
    ) -> dict[str, Any]:
        self.require_enabled()
        ids = fixture.ids
        await self.session.execute(
            delete(PublishingJob).where(
                PublishingJob.id.in_(
                    [ids.legacy_publishing_job_id, ids.orphan_publishing_job_id]
                )
            )
        )
        await self.session.execute(
            delete(Creation).where(
                Creation.id.in_([ids.array_creation_id, ids.scalar_creation_id])
            )
        )
        await self.session.commit()

        residual = await self._legacy_residual_ids(ids)
        if residual:
            raise AcceptanceFixtureCleanupError(
                "Acceptance legacy fixture cleanup incomplete",
                residual_ids=residual,
            )
        current_baseline = await self._capture_baseline(ids.workspace_id)
        drift = _baseline_drift(fixture.baseline, current_baseline)
        if drift:
            raise AcceptanceFixtureCleanupError(
                "Legacy cleanup removed the fixture but unrelated baseline IDs changed",
                residual_ids=drift,
            )
        return {
            "run_id": ids.run_id,
            "residual_ids": {},
            "unrelated_baseline_unchanged": True,
        }

    async def cleanup(
        self,
        fixture: AcceptanceFixture,
        *,
        retries: int = 3,
        retry_delay_seconds: float = 0.05,
    ) -> dict[str, Any]:
        self.require_enabled()
        if retries < 1:
            raise ValueError("retries must be positive")
        ids = fixture.ids
        entity_ids = [ids.publishing_job_id, ids.creation_id, ids.thread_id, ids.memory_id]
        last_residual: dict[str, list[str]] = {}
        for attempt in range(1, retries + 1):
            try:
                await self.session.execute(
                    delete(TaskRun).where(
                        or_(
                            TaskRun.entity_id.in_(entity_ids),
                            TaskRun.params["publishing_job_id"].as_string() == str(ids.publishing_job_id),
                        )
                    )
                )
                await self.session.execute(delete(MemoryEntry).where(MemoryEntry.id == ids.memory_id))
                await self.session.execute(
                    delete(AssistantMessage).where(AssistantMessage.thread_id == ids.thread_id)
                )
                await self.session.execute(delete(AssistantThread).where(AssistantThread.id == ids.thread_id))
                await self.session.execute(
                    delete(StrategySimulationReview).where(
                        or_(
                            StrategySimulationReview.creation_id == ids.creation_id,
                            StrategySimulationReview.offer_id == ids.offer_id,
                        )
                    )
                )
                await self.session.execute(delete(PublishingJob).where(PublishingJob.id == ids.publishing_job_id))
                await self.session.execute(delete(Creation).where(Creation.id == ids.creation_id))
                await self.session.execute(delete(Offer).where(Offer.id == ids.offer_id))
                await self.session.commit()
            except Exception:
                await self.session.rollback()

            last_residual = await self._residual_ids(ids)
            if not last_residual:
                current_baseline = await self._capture_baseline(ids.workspace_id)
                drift = _baseline_drift(fixture.baseline, current_baseline)
                if drift:
                    raise AcceptanceFixtureCleanupError(
                        "Cleanup removed the fixture but unrelated baseline IDs changed",
                        residual_ids=drift,
                    )
                return {
                    "run_id": ids.run_id,
                    "attempts": attempt,
                    "residual_ids": {},
                    "unrelated_baseline_unchanged": True,
                }
            if attempt < retries:
                await asyncio.sleep(retry_delay_seconds)

        raise AcceptanceFixtureCleanupError(
            f"Acceptance fixture cleanup incomplete after {retries} attempts",
            residual_ids=last_residual,
        )

    async def _capture_baseline(self, workspace_id: uuid.UUID) -> AcceptanceBaseline:
        ids: dict[str, frozenset[uuid.UUID]] = {}
        for name, model in self._WORKSPACE_MODELS.items():
            values = (
                await self.session.execute(
                    select(model.id).where(model.workspace_id == workspace_id)
                )
            ).scalars().all()
            ids[name] = frozenset(values)
        # TaskRun is a live global queue and can legitimately change while a
        # browser replay is in progress. Exact fixture-entity predicates and
        # `_residual_ids` protect TaskRuns owned by this fixture; a global ID
        # snapshot would falsely classify unrelated worker activity as cleanup
        # corruption and can produce an unbounded manifest.
        return AcceptanceBaseline(workspace_ids=ids, task_run_ids=frozenset())

    async def _residual_ids(self, ids: AcceptanceFixtureIds) -> dict[str, list[str]]:
        residual: dict[str, list[str]] = {}
        checks = {
            "offer": (Offer, Offer.id == ids.offer_id),
            "creation": (Creation, Creation.id == ids.creation_id),
            "publishing_job": (PublishingJob, PublishingJob.id == ids.publishing_job_id),
            "review": (
                StrategySimulationReview,
                or_(
                    StrategySimulationReview.creation_id == ids.creation_id,
                    StrategySimulationReview.offer_id == ids.offer_id,
                ),
            ),
            "thread": (AssistantThread, AssistantThread.id == ids.thread_id),
            "message": (AssistantMessage, AssistantMessage.thread_id == ids.thread_id),
            "memory": (MemoryEntry, MemoryEntry.id == ids.memory_id),
            "task_run": (
                TaskRun,
                or_(
                    TaskRun.entity_id.in_([ids.publishing_job_id, ids.creation_id, ids.thread_id]),
                    TaskRun.params["publishing_job_id"].as_string() == str(ids.publishing_job_id),
                ),
            ),
        }
        for name, (model, clause) in checks.items():
            values = (await self.session.execute(select(model.id).where(clause))).scalars().all()
            if values:
                residual[name] = sorted(str(value) for value in values)
        return residual

    async def _legacy_residual_ids(
        self,
        ids: AcceptanceLegacyFixtureIds,
    ) -> dict[str, list[str]]:
        residual: dict[str, list[str]] = {}
        checks = {
            "publishing_job": (
                PublishingJob,
                PublishingJob.id.in_(
                    [ids.legacy_publishing_job_id, ids.orphan_publishing_job_id]
                ),
            ),
            "creation": (
                Creation,
                Creation.id.in_([ids.array_creation_id, ids.scalar_creation_id]),
            ),
        }
        for name, (model, clause) in checks.items():
            values = (await self.session.execute(select(model.id).where(clause))).scalars().all()
            if values:
                residual[name] = sorted(str(value) for value in values)
        return residual


def _baseline_drift(before: AcceptanceBaseline, after: AcceptanceBaseline) -> dict[str, list[str]]:
    drift: dict[str, list[str]] = {}
    for name in sorted(set(before.workspace_ids) | set(after.workspace_ids)):
        removed = before.workspace_ids.get(name, frozenset()) - after.workspace_ids.get(name, frozenset())
        added = after.workspace_ids.get(name, frozenset()) - before.workspace_ids.get(name, frozenset())
        if removed or added:
            drift[name] = sorted([*(f"removed:{item}" for item in removed), *(f"added:{item}" for item in added)])
    return drift
