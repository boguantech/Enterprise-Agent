from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.adapters.ai import StubAIAdapter
from app.api.creations import _serialize_creation
from app.application import prediction_service
from app.application.acceptance_fixture import (
    AcceptanceBaseline,
    AcceptanceFixture,
    AcceptanceFixtureFactory,
    AcceptanceFixtureIds,
    _baseline_drift,
)
from app.application.assistant_service import AssistantService
from app.application.publishing_service import PublishingService
from app.application.report_service import ReportService
from app.application.strategy_simulation_service import StrategySimulationReviewService
from app.application.task_service import _handle_oransim_predict
from app.database import async_session_factory, engine
from app.exceptions import ConflictError
from app.models.assistant_message import AssistantMessage
from app.models.assistant_thread import AssistantThread
from app.models.creation import Creation
from app.models.memory_entry import MemoryEntry
from app.models.publishing_job import PublishingJob
from app.models.strategy_simulation import StrategySimulationReview
from app.models.task_run import TaskRun
from app.schemas.publish import PublishJobMetricsUpdate
from app.schemas.publishing_executor import ExternalExecutionRef


def test_acceptance_factory_requires_explicit_opt_in(monkeypatch):
    monkeypatch.delenv("CONTENT_ACCEPTANCE_FIXTURES", raising=False)
    with pytest.raises(RuntimeError, match="fixtures are disabled"):
        AcceptanceFixtureFactory.require_enabled()


@pytest.mark.parametrize("run_id", ["publish-fixture", "acceptance-x/unsafe", "acceptance-短"])
def test_acceptance_factory_rejects_non_auditable_run_id(run_id):
    with pytest.raises(RuntimeError, match="run_id"):
        AcceptanceFixtureFactory.validate_run_id(run_id)


def test_acceptance_factory_local_draft_fact_cannot_contain_external_truth():
    external = AcceptanceFixtureFactory.build_local_draft_fact()
    assert external["status"] == "local_draft_saved"
    assert external["remote_id"] is None
    assert external["task_run_id"] is None
    assert external["evidence_refs"] == []

    with pytest.raises(RuntimeError, match="external status"):
        AcceptanceFixtureFactory.reject_external_truth({"status": "completed"})
    with pytest.raises(RuntimeError, match="fabricate external facts"):
        AcceptanceFixtureFactory.reject_external_truth(
            {"status": "local_draft_saved", "remote_id": "platform-id"}
        )


def test_acceptance_baseline_ignores_unrelated_live_task_queue_drift():
    stable_workspace_ids = {"offers": frozenset({uuid4()})}
    before = AcceptanceBaseline(
        workspace_ids=stable_workspace_ids,
        task_run_ids=frozenset({uuid4()}),
    )
    after = AcceptanceBaseline(
        workspace_ids=stable_workspace_ids,
        task_run_ids=frozenset({uuid4()}),
    )

    assert _baseline_drift(before, after) == {}


@pytest.mark.parametrize(
    "legacy_value",
    ([{"legacy_section": "array"}], "legacy-scalar"),
)
def test_creation_public_projection_tolerates_legacy_json_shapes(legacy_value):
    now = datetime.now(timezone.utc)
    creation = SimpleNamespace(
        id=uuid4(),
        workspace_id=uuid4(),
        offer_id=None,
        title="acceptance-legacy-projection",
        content="Audited historical payload.",
        content_type="article",
        tags=["acceptance-disposable"],
        source_note="acceptance-legacy-projection",
        source_app="acceptance_fixture",
        user_rating=None,
        created_at=now,
        updated_at=now,
        structured_content=legacy_value,
        review_batch_id=None,
        cover_image_url=None,
    )

    response = _serialize_creation(creation)

    assert response.structured_content is None
    assert response.prediction_status == "pending"


@pytest.mark.asyncio
async def test_user_confirmation_rejects_a_job_without_a_legal_draft_fact():
    job = SimpleNamespace(id=uuid4(), remote_refs=None)
    service = PublishingService(SimpleNamespace())
    service.get_job = AsyncMock(return_value=job)

    with pytest.raises(ConflictError, match="confirmed draft fact"):
        await service.confirm_user_sent(job.id, actor_user_id=uuid4())


@pytest.mark.skipif(
    os.getenv("CONTENT_ACCEPTANCE_INTEGRATION") != "1",
    reason="integration fixture replay is opt-in",
)
@pytest.mark.asyncio
async def test_acceptance_fixture_create_read_mutate_refresh_and_cleanup():
    run_id = f"acceptance-fixture-{uuid4().hex[:12]}"
    async with async_session_factory() as session:
        fixture = await AcceptanceFixtureFactory(session).create(run_id=run_id)
        await session.commit()
        ids = fixture.ids

    async with async_session_factory() as session:
        job = await session.get(PublishingJob, ids.publishing_job_id)
        assert job is not None
        initial_review = await session.get(StrategySimulationReview, ids.review_id)
        assert initial_review is not None
        assert initial_review.status == "failed"
        assert initial_review.verdict is None
        assert initial_review.oransim_response is None
        assert initial_review.review_summary == {
            "acceptance_run_id": run_id,
            "fixture_state": "terminal_retry_prerequisite",
        }
        assert (
            await session.execute(
                select(TaskRun).where(
                    TaskRun.entity_type == "creation",
                    TaskRun.entity_id == ids.creation_id,
                    TaskRun.task_type == "predict.oransim",
                )
            )
        ).scalars().all() == []
        initial_external = ExternalExecutionRef.model_validate(
            job.remote_refs["external_execution"]
        )
        assert initial_external.status == "local_draft_saved"
        assert initial_external.remote_id is None

        service = PublishingService(session)
        confirmed = await service.confirm_user_sent(ids.publishing_job_id, actor_user_id=ids.actor_user_id)
        await session.commit()
        external = ExternalExecutionRef.model_validate(
            confirmed.remote_refs["external_execution"]
        )
        assert external.status == "user_confirmed_sent"
        assert external.draft_status == "local_draft_saved"
        first_confirmation = external.user_confirmation.confirmed_at

        snapshot_at = datetime.now(timezone.utc)
        await service.update_job_metrics(
            ids.publishing_job_id,
            PublishJobMetricsUpdate(
                platform_key="xiaohongshu",
                content_type_key="image_note",
                snapshot_at=snapshot_at,
                source="acceptance-manual",
                source_reference="验收人工累计快照",
                cost=0,
                content_performance={"likes": 0, "comments": 1, "collects": 2},
            ),
            actor_user_id=ids.actor_user_id,
        )
        await session.commit()

    async with async_session_factory() as session:
        persisted = await session.get(PublishingJob, ids.publishing_job_id)
        assert persisted is not None
        actual = persisted.remote_refs["actual_metrics"]
        assert actual["cost"] == 0
        assert actual["content_performance"]["likes"] == 0
        assert actual["manual_snapshot"]["source_reference"] == "验收人工累计快照"

        service = PublishingService(session)
        replayed = await service.confirm_user_sent(ids.publishing_job_id, actor_user_id=uuid4())
        assert (
            ExternalExecutionRef.model_validate(
                replayed.remote_refs["external_execution"]
            ).user_confirmation.confirmed_at
            == first_confirmation
        )
        await session.commit()

        secondary_creation = Creation(
            workspace_id=ids.workspace_id,
            offer_id=ids.offer_id,
            title=f"{run_id}-secondary-creation",
            content="Disposable acceptance creation that may be deleted before its async review arrives.",
            content_type="article",
            tags=["acceptance-disposable"],
            source_app="acceptance_fixture",
            source_note=run_id,
            structured_content={},
        )
        session.add(secondary_creation)
        await session.flush()
        delayed_review = StrategySimulationReview(
            workspace_id=ids.workspace_id,
            offer_id=ids.offer_id,
            creation_id=secondary_creation.id,
            platform="xiaohongshu",
            status="completed",
            review_summary={"acceptance_run_id": run_id},
        )
        session.add(delayed_review)
        await session.flush()
        delayed_review_id = delayed_review.id
        await session.delete(secondary_creation)
        await session.commit()

        result = await AcceptanceFixtureFactory(session).cleanup(fixture)
        assert result["residual_ids"] == {}
        assert result["unrelated_baseline_unchanged"] is True
        assert await session.get(StrategySimulationReview, delayed_review_id) is None


@pytest.mark.skipif(
    os.getenv("CONTENT_ACCEPTANCE_INTEGRATION") != "1",
    reason="integration fixture replay is opt-in",
)
@pytest.mark.asyncio
async def test_acceptance_reports_simulation_and_assistant_replay_are_persistent_and_cleanable(monkeypatch):
    """Replay ISSUE-25/26 without borrowing a real Creation or platform fact."""

    monkeypatch.setenv("CONTENT_ACCEPTANCE_FIXTURES", "1")
    # pytest-asyncio creates a function-scoped event loop.  Dispose the
    # process-global pool before this opt-in replay so a previous integration
    # test cannot hand us a connection bound to a closed loop.
    await engine.dispose()
    run_id = f"acceptance-surface-{uuid4().hex[:12]}"
    fixture = None

    async def fake_predict(
        _creation,
        *,
        task_params=None,
        offer=None,
        workspace_is_test=False,
    ):
        assert task_params["platform"] == "xhs"
        assert task_params["strategy_simulation_review_id"]
        assert offer is not None
        assert workspace_is_test is False
        return {"roi_p50": 2.0, "per_platform": {"xhs": {"roi": 2.0}}}

    monkeypatch.setattr(prediction_service, "predict_creation", fake_predict)

    async def fake_assistant_adapter(*_args, **_kwargs):
        return StubAIAdapter()

    monkeypatch.setattr(
        "app.application.assistant_service.get_ai_adapter",
        fake_assistant_adapter,
    )

    try:
        async with async_session_factory() as session:
            fixture = await AcceptanceFixtureFactory(session).create(run_id=run_id)
            await session.commit()

        ids = fixture.ids
        first_snapshot = datetime.now(timezone.utc).replace(microsecond=0)

        async with async_session_factory() as session:
            job = await session.get(PublishingJob, ids.publishing_job_id)
            assert job is not None
            assert job.remote_refs["external_execution"]["remote_id"] is None
            assert job.remote_refs["external_execution"]["status"] == "local_draft_saved"

            publishing = PublishingService(session)
            await publishing.confirm_user_sent(
                ids.publishing_job_id,
                actor_user_id=ids.actor_user_id,
            )
            await publishing.update_job_metrics(
                ids.publishing_job_id,
                PublishJobMetricsUpdate(
                    platform_key="xiaohongshu",
                    content_type_key="image_note",
                    snapshot_at=first_snapshot,
                    source="acceptance-manual",
                    source_reference="ISSUE-25 disposable report snapshot",
                    cost=100,
                    revenue=300,
                    content_performance={"likes": 2, "comments": 1, "collects": 3},
                ),
                actor_user_id=ids.actor_user_id,
            )
            await session.commit()

        async with async_session_factory() as session:
            report = await ReportService(session).generate_weekly_report(
                workspace_id=ids.workspace_id,
                start_date=first_snapshot.date(),
                end_date=first_snapshot.date(),
            )
            item = next(item for item in report.items if item.publishing_job_id == ids.publishing_job_id)
            assert item.actual_roi == 2.0
            assert item.roi_eligible is True

            zero_snapshot = first_snapshot + timedelta(seconds=1)
            await PublishingService(session).update_job_metrics(
                ids.publishing_job_id,
                PublishJobMetricsUpdate(
                    platform_key="xiaohongshu",
                    content_type_key="image_note",
                    snapshot_at=zero_snapshot,
                    source="acceptance-manual",
                    source_reference="ISSUE-25 disposable zero-cost snapshot",
                    cost=0,
                    content_performance={"likes": 4, "comments": 2, "collects": 5},
                ),
                actor_user_id=ids.actor_user_id,
            )
            await session.commit()

        async with async_session_factory() as session:
            zero_report = await ReportService(session).generate_weekly_report(
                workspace_id=ids.workspace_id,
                start_date=zero_snapshot.date(),
                end_date=zero_snapshot.date(),
            )
            zero_item = next(item for item in zero_report.items if item.publishing_job_id == ids.publishing_job_id)
            assert zero_item.actual_roi is None
            assert zero_item.roi_eligible is False
            assert zero_item.content_performance["likes"] == 4

            empty_report = await ReportService(session).generate_weekly_report(
                workspace_id=ids.workspace_id,
                start_date=first_snapshot.date() - timedelta(days=30),
                end_date=first_snapshot.date() - timedelta(days=29),
            )
            assert empty_report.items == []

            review = await StrategySimulationReviewService(session).create_review(
                creation_id=ids.creation_id,
                refresh=True,
            )
            await session.commit()
            prediction_task = (
                await session.execute(
                    select(TaskRun).where(
                        TaskRun.task_type == "predict.oransim",
                        TaskRun.entity_type == "creation",
                        TaskRun.entity_id == ids.creation_id,
                    )
                )
            ).scalar_one()
            await _handle_oransim_predict(session, prediction_task)
            await session.commit()
            replayed_review = await session.get(StrategySimulationReview, review.id)
            assert replayed_review is not None
            assert replayed_review.creation_id == ids.creation_id
            assert replayed_review.status == "completed"
            assert replayed_review.raw_score == 2.0

            assistant = AssistantService(session)
            events = [
                event
                async for event in assistant.stream_reply(
                    thread_id=ids.thread_id,
                    workspace_id=ids.workspace_id,
                    user_id=ids.actor_user_id,
                    message="请概括本次验收范围，只引用内容侧临时事实。",
                )
            ]
            assert any(event.startswith("event: token") for event in events)
            assert any(event.startswith("event: answer_done") for event in events)
            assert any(event.startswith("event: done") for event in events)

            messages = await assistant.list_messages(
                thread_id=ids.thread_id,
                workspace_id=ids.workspace_id,
            )
            assert any(message.role == "assistant" for message in messages)
            await session.commit()

        async with async_session_factory() as session:
            thread = await session.get(AssistantThread, ids.thread_id)
            memory = await session.get(MemoryEntry, ids.memory_id)
            messages = list(
                (
                    await session.execute(
                        select(AssistantMessage).where(AssistantMessage.thread_id == ids.thread_id)
                    )
                ).scalars().all()
            )
            assert thread is not None
            assert memory is not None and memory.status == "candidate"
            assert messages

            assistant = AssistantService(session)
            accepted_memory = await assistant.accept_memory(
                memory_id=ids.memory_id,
                workspace_id=ids.workspace_id,
                user_id=ids.actor_user_id,
            )
            assert accepted_memory.status == "accepted"
            assert accepted_memory.accepted_by_user_id == ids.actor_user_id
            assert accepted_memory.accepted_at is not None
            await assistant.update_memory(
                memory_id=ids.memory_id,
                workspace_id=ids.workspace_id,
                status="candidate",
                user_id=ids.actor_user_id,
            )
            rejected_memory = await assistant.reject_memory(
                memory_id=ids.memory_id,
                workspace_id=ids.workspace_id,
                user_id=ids.actor_user_id,
            )
            assert rejected_memory.status == "rejected"
            assert rejected_memory.rejected_by_user_id == ids.actor_user_id
            assert rejected_memory.rejected_at is not None

            archived = await assistant.update_thread(
                thread_id=ids.thread_id,
                workspace_id=ids.workspace_id,
                status="archived",
            )
            await session.commit()
            assert archived.status == "archived"

            refreshed_thread = await session.get(AssistantThread, ids.thread_id)
            assert refreshed_thread is not None
            assert refreshed_thread.status == "archived"

            await assistant.delete_thread(
                thread_id=ids.thread_id,
                workspace_id=ids.workspace_id,
            )
            await session.commit()
            assert await session.get(AssistantThread, ids.thread_id) is None
            assert (
                await session.execute(
                    select(AssistantMessage).where(AssistantMessage.thread_id == ids.thread_id)
                )
            ).scalars().all() == []
    finally:
        if fixture is not None:
            async with async_session_factory() as session:
                cleanup = await AcceptanceFixtureFactory(session).cleanup(fixture)
                assert cleanup["residual_ids"] == {}
                assert cleanup["unrelated_baseline_unchanged"] is True

                assert await session.get(PublishingJob, fixture.ids.publishing_job_id) is None
                assert await session.get(StrategySimulationReview, fixture.ids.review_id) is None
                assert await session.get(AssistantThread, fixture.ids.thread_id) is None
                assert await session.get(MemoryEntry, fixture.ids.memory_id) is None
            await engine.dispose()


@pytest.mark.skipif(
    os.getenv("CONTENT_ACCEPTANCE_INTEGRATION") != "1",
    reason="integration fixture replay is opt-in",
)
@pytest.mark.asyncio
async def test_acceptance_factory_creates_and_cleans_audited_legacy_shapes():
    run_id = f"acceptance-legacy-{uuid4().hex[:12]}"
    fixture = None
    try:
        async with async_session_factory() as session:
            factory = AcceptanceFixtureFactory(session)
            fixture = await factory.create_legacy_shapes(run_id=run_id)
            await session.commit()

            manifest = fixture.manifest()
            shapes = {
                item["type"]: item["id"]
                for item in manifest["fixture"]["shapes"]
            }
            assert set(shapes) == {
                "publishing_job_legacy_approval_status",
                "publishing_job_orphan_creation",
                "creation_structured_content_array",
                "creation_structured_content_scalar",
            }

            legacy_job = await session.get(
                PublishingJob,
                fixture.ids.legacy_publishing_job_id,
            )
            orphan_job = await session.get(
                PublishingJob,
                fixture.ids.orphan_publishing_job_id,
            )
            array_creation = await session.get(
                Creation,
                fixture.ids.array_creation_id,
            )
            scalar_creation = await session.get(
                Creation,
                fixture.ids.scalar_creation_id,
            )

            assert legacy_job is not None
            assert legacy_job.approval_status == "accepted"
            assert orphan_job is not None
            assert orphan_job.creation_id == fixture.ids.missing_creation_id
            assert await session.get(Creation, fixture.ids.missing_creation_id) is None
            assert isinstance(array_creation.structured_content, list)
            assert isinstance(scalar_creation.structured_content, str)
    finally:
        if fixture is not None:
            async with async_session_factory() as session:
                result = await AcceptanceFixtureFactory(session).cleanup_legacy_shapes(fixture)
                assert result["residual_ids"] == {}
                assert result["unrelated_baseline_unchanged"] is True
        await engine.dispose()


@pytest.mark.asyncio
async def test_acceptance_cleanup_retries_and_reports_residuals(monkeypatch):
    monkeypatch.setenv("CONTENT_ACCEPTANCE_FIXTURES", "1")
    workspace_id = uuid4()
    fixture = AcceptanceFixture(
        ids=AcceptanceFixtureIds(
            run_id="acceptance-cleanup-retry",
            actor_user_id=uuid4(),
            workspace_id=workspace_id,
            offer_id=uuid4(),
            creation_id=uuid4(),
            publishing_job_id=uuid4(),
            review_id=uuid4(),
            thread_id=uuid4(),
            memory_id=uuid4(),
        ),
        baseline=AcceptanceBaseline(
            workspace_ids={
                "offers": frozenset(),
                "creations": frozenset(),
                "publishing_jobs": frozenset(),
                "reviews": frozenset(),
                "threads": frozenset(),
                "messages": frozenset(),
                "memories": frozenset(),
            },
            task_run_ids=frozenset(),
        ),
    )
    session = SimpleNamespace(
        execute=AsyncMock(),
        commit=AsyncMock(side_effect=[RuntimeError("transient cleanup failure"), None]),
        rollback=AsyncMock(),
    )
    factory = AcceptanceFixtureFactory(session)
    factory._residual_ids = AsyncMock(side_effect=[{"job": ["residual"]}, {}])
    factory._capture_baseline = AsyncMock(return_value=fixture.baseline)

    result = await factory.cleanup(fixture, retries=2)

    assert result["attempts"] == 2
    assert result["residual_ids"] == {}
    assert session.rollback.await_count == 1
