from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.adapters.ai import StubAIAdapter
from app.application import task_service
from app.application.assistant_service import AssistantService
from app.application.asset_service import AssetService
from app.application.report_service import ReportService
from app.application.setting_service import get_llm_config_for_scene
from app.application.strategy_simulation_service import StrategySimulationReviewService
from app.api import publish as publish_api
from app.models.creation import Creation
from app.models.offer import Offer
from app.models.task_run import TaskRun
from app.infrastructure.asset_repo import AssetRepository
from app.infrastructure.knowledge_repo import KnowledgeItemRepository
from app.exceptions import AppError


def _fixture_creation(*, offer_id=None):
    creation_id = uuid4()
    return SimpleNamespace(
        id=creation_id,
        workspace_id=uuid4(),
        offer_id=offer_id,
        title="acceptance-report-creation",
        content="disposable acceptance content",
        structured_content={
            "platform_id": "xiaohongshu",
            "oransim_prediction": {
                "roi_p50": 2.0,
                "per_platform": {"xiaohongshu": {"roi": 2.0}},
            },
        },
    )


@pytest.mark.asyncio
async def test_dam_capability_status_is_operation_scoped_and_real_failure_is_fail_closed(monkeypatch):
    workspace_id = uuid4()
    user = SimpleNamespace(id=uuid4())
    monkeypatch.setattr(publish_api, "_resolve_publish_workspace_id", AsyncMock(return_value=workspace_id))
    monkeypatch.setattr(publish_api, "get_request_user", AsyncMock(return_value=user))

    monkeypatch.setattr(publish_api.settings, "DAM_INTEGRATION_MODE", "compat")
    compat = await publish_api.get_dam_integration_status(SimpleNamespace(), workspace_id, SimpleNamespace())
    assert compat.mode == "compat"
    assert compat.review_submission_enabled is True
    assert compat.media_reference_enabled is False
    assert compat.finished_video_enabled is False

    monkeypatch.setattr(publish_api.settings, "DAM_INTEGRATION_MODE", "real")
    monkeypatch.setattr(
        publish_api,
        "require_real_mode_configuration",
        lambda: (_ for _ in ()).throw(AppError("DAM_REAL_PREFLIGHT_FAILED", "external preconditions unavailable")),
    )
    blocked = await publish_api.get_dam_integration_status(SimpleNamespace(), workspace_id, SimpleNamespace())
    assert blocked.mode == "real"
    assert blocked.ready is False
    assert blocked.review_submission_enabled is False
    assert blocked.media_reference_enabled is False
    assert blocked.finished_video_enabled is False


@pytest.mark.asyncio
async def test_knowledge_repository_applies_search_and_type_to_count_and_rows_before_paging():
    count_result = SimpleNamespace(scalar_one=lambda: 1)
    rows_result = SimpleNamespace(
        scalars=lambda: SimpleNamespace(all=lambda: []),
    )
    session = SimpleNamespace(execute=AsyncMock(side_effect=[count_result, rows_result]))
    scope_id = uuid4()

    items, total = await KnowledgeItemRepository(session).list(
        scope_type="workspace",
        scope_id=scope_id,
        knowledge_type=["general"],
        q="acceptance-filter-target",
        offset=8,
        limit=8,
    )

    assert items == []
    assert total == 1
    count_statement = session.execute.await_args_list[0].args[0]
    rows_statement = session.execute.await_args_list[1].args[0]
    count_sql = str(count_statement)
    rows_sql = str(rows_statement)
    shared_filters = (
        "knowledge_items.scope_type",
        "knowledge_items.scope_id",
        "knowledge_items.knowledge_type",
        "lower(knowledge_items.title) LIKE lower",
        "lower(knowledge_items.content_raw) LIKE lower",
    )
    for fragment in shared_filters:
        assert fragment in count_sql
        assert fragment in rows_sql
    assert " LIMIT " not in count_sql
    assert " OFFSET " not in count_sql
    assert " LIMIT " in rows_sql
    assert " OFFSET " in rows_sql


def test_acceptance_report_valid_roi_and_zero_cost_non_roi_are_distinct():
    published_at = datetime(2026, 7, 18, 8, 0, tzinfo=timezone.utc)
    creation = _fixture_creation(offer_id=uuid4())
    offer = SimpleNamespace(id=creation.offer_id, conv_value_cny=100.0)

    valid_job = SimpleNamespace(
        id=uuid4(),
        workspace_id=creation.workspace_id,
        creation_id=creation.id,
        source_platform_id="xiaohongshu",
        remote_refs={
            "actual_metrics": {
                "published_at": published_at.isoformat(),
                "actual_spend_cny": 100,
                "direct_attributed_net_revenue_cny": 300,
                "revenue_attribution": "direct_attribution",
                "content_performance": {"likes": 2},
            }
        },
    )
    valid = ReportService(None)._build_item(
        valid_job, creation, offer, published_at.date(), published_at.date(), platform=None
    )
    assert valid is not None
    assert valid.direct_attribution_roi == 2.0
    assert valid.roi_eligible is True

    zero_job = SimpleNamespace(
        id=uuid4(),
        workspace_id=creation.workspace_id,
        creation_id=creation.id,
        source_platform_id="xiaohongshu",
        remote_refs={
            "actual_metrics": {
                "published_at": published_at.isoformat(),
                "actual_spend_cny": 0,
                "content_performance": {"likes": 2},
            }
        },
    )
    zero = ReportService(None)._build_item(
        zero_job, creation, offer, published_at.date(), published_at.date(), platform=None
    )
    assert zero is not None
    assert zero.direct_attribution_roi is None
    assert zero.roi_eligible is False
    assert zero.unavailable_reason is not None


def test_acceptance_report_keeps_bound_prediction_when_content_platform_is_an_alias():
    published_at = datetime(2026, 7, 18, 8, 0, tzinfo=timezone.utc)
    creation = _fixture_creation(offer_id=uuid4())
    offer = SimpleNamespace(id=creation.offer_id, conv_value_cny=100.0)
    prediction_snapshot_id = uuid4()
    job = SimpleNamespace(
        id=uuid4(),
        workspace_id=creation.workspace_id,
        creation_id=creation.id,
        source_platform_id="xiaohongshu",
        remote_refs={
            "actual_metrics": {
                "published_at": published_at.isoformat(),
                "prediction_snapshot_id": str(prediction_snapshot_id),
                "actual_spend_cny": 100,
                "direct_attributed_net_revenue_cny": 300,
                "revenue_attribution": "direct_attribution",
            }
        },
    )
    binding = SimpleNamespace(platform="xhs")
    prediction_snapshot = SimpleNamespace(
        id=prediction_snapshot_id,
        prediction={"roi_p50": 2.0, "roi_p35": 1.8, "roi_p65": 2.2},
    )

    item = ReportService(None)._build_item(
        job,
        creation,
        offer,
        published_at.date(),
        published_at.date(),
        platform=None,
        binding=binding,
        prediction_snapshot=prediction_snapshot,
    )

    assert item is not None
    assert item.prediction_snapshot_id == prediction_snapshot_id


@pytest.mark.asyncio
async def test_acceptance_simulation_review_refresh_targets_only_fixture_creation(monkeypatch):
    offer = SimpleNamespace(id=uuid4(), conv_value_cny=100.0)
    creation = _fixture_creation(offer_id=offer.id)
    created: list[object] = []

    class Session:
        async def get(self, model, entity_id):
            if model is Creation and entity_id == creation.id:
                return creation
            if model is Offer and entity_id == offer.id:
                return offer
            return None

        def add(self, value):
            created.append(value)

        async def flush(self):
            return None

    async def fake_enqueue(_session, *, creation_id, params):
        assert creation_id == creation.id
        assert params["platform"] == "xhs"
        return SimpleNamespace(params=params)

    monkeypatch.setattr(
        "app.application.strategy_simulation_service._enqueue_strategy_review_task",
        fake_enqueue,
    )
    review = await StrategySimulationReviewService(Session()).create_review(
        creation_id=creation.id,
        refresh=True,
    )

    assert review.status == "pending"
    assert review.creation_id == creation.id
    assert review.offer_id == offer.id
    assert len(created) == 1


@pytest.mark.asyncio
async def test_acceptance_memory_candidate_accept_reject_keeps_actor_audit():
    memory = SimpleNamespace(
        id=uuid4(),
        content="acceptance-memory",
        status="candidate",
        accepted_at=None,
        rejected_at=None,
        accepted_by_user_id=None,
        rejected_by_user_id=None,
    )
    session = SimpleNamespace(flush=AsyncMock(), refresh=AsyncMock())
    service = AssistantService(session)
    service._get_memory = AsyncMock(return_value=memory)
    actor = uuid4()

    accepted = await service.accept_memory(
        memory_id=memory.id,
        workspace_id=uuid4(),
        user_id=actor,
    )
    assert accepted.status == "accepted"
    assert accepted.accepted_by_user_id == actor
    assert accepted.accepted_at is not None

    memory.status = "candidate"
    memory.rejected_at = None
    await service.reject_memory(memory_id=memory.id, workspace_id=uuid4(), user_id=actor)
    assert memory.status == "rejected"
    assert memory.rejected_by_user_id == actor
    assert memory.rejected_at is not None


@pytest.mark.asyncio
async def test_asset_delete_removes_only_exact_asset_parse_task_run():
    asset_id = uuid4()
    asset = SimpleNamespace(id=asset_id, storage_uri=None, preview_uri=None)
    session = SimpleNamespace(
        execute=AsyncMock(),
        delete=AsyncMock(),
        flush=AsyncMock(),
        commit=AsyncMock(),
    )
    storage = SimpleNamespace(delete_file=AsyncMock())
    service = AssetService(session, storage)
    service.get = AsyncMock(return_value=asset)

    await service.delete_asset(asset_id)

    session.execute.assert_awaited_once()
    statement = session.execute.await_args.args[0]
    assert statement.table.name == TaskRun.__tablename__
    params = set(statement.compile().params.values())
    assert {"asset.parse", "asset", asset_id}.issubset(params)
    session.delete.assert_awaited_once_with(asset)
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_asset_reparse_preparation_clears_stale_ai_result_before_queueing():
    asset_id = uuid4()
    asset = SimpleNamespace(
        id=asset_id,
        parse_status="done",
        tags_json={"subject": ["stale"]},
        confidence=0.91,
        hook_score=0.8,
        reuse_score=0.7,
    )
    session = SimpleNamespace()
    service = AssetService(session, SimpleNamespace())
    service.get = AsyncMock(return_value=asset)
    service.repo.update = AsyncMock()

    prepared = await service.prepare_parse(asset_id)

    assert prepared is asset
    service.repo.update.assert_awaited_once_with(
        asset,
        parse_status="pending",
        tags_json={},
        confidence=None,
        hook_score=None,
        reuse_score=None,
    )


@pytest.mark.asyncio
async def test_asset_tagging_provider_failure_is_failed_not_empty_success():
    asset_id = uuid4()
    asset = SimpleNamespace(
        id=asset_id,
        storage_uri="fixture.png",
        preview_uri=None,
        mime_type="image/png",
        source_domain=None,
    )
    session = SimpleNamespace(
        commit=AsyncMock(),
        rollback=AsyncMock(),
    )
    storage = SimpleNamespace(
        get_absolute_path=lambda _uri: "fixture.png",
        delete_file=AsyncMock(),
    )
    extractor = SimpleNamespace(extract=AsyncMock(return_value={"width": 10, "height": 10}))
    parser = SimpleNamespace(parse=AsyncMock(return_value=[]))
    service = AssetService(session, storage)
    service.get = AsyncMock(return_value=asset)
    service.repo.update = AsyncMock()
    service.repo.get_by_id = AsyncMock(return_value=asset)
    processing_job = SimpleNamespace(
        status="pending",
        started_at=None,
        finished_at=None,
        error_msg=None,
    )
    service.job_repo.latest_by_asset = AsyncMock(side_effect=[None, processing_job])
    service.create_processing_job = AsyncMock(return_value=processing_job)
    service._generate_image_thumbnail = AsyncMock(return_value=None)
    service._auto_tag = AsyncMock(side_effect=RuntimeError("provider rejected model"))

    with pytest.raises(RuntimeError, match="provider rejected model"):
        await service.run_parse(asset_id, extractor, parser)

    # asset_processing_jobs.started_at is a TIMESTAMP WITHOUT TIME ZONE
    # column in the current canonical database; lifecycle writes must match it.
    assert processing_job.started_at.tzinfo is None
    assert processing_job.finished_at.tzinfo is None
    assert any(
        call.kwargs.get("parse_status") == "failed"
        for call in service.repo.update.await_args_list
    )
    assert not any(
        call.kwargs.get("parse_status") == "done"
        for call in service.repo.update.await_args_list
    )


@pytest.mark.asyncio
async def test_asset_auto_tag_stub_is_a_provider_failure(monkeypatch):
    async def resolve_stub(*_args, **_kwargs):
        return StubAIAdapter()

    monkeypatch.setattr("app.adapters.ai.get_ai_adapter", resolve_stub)
    service = AssetService(SimpleNamespace(), SimpleNamespace())

    with pytest.raises(RuntimeError, match="vision provider is not configured"):
        await service._auto_tag(SimpleNamespace(id=uuid4()), {})


@pytest.mark.asyncio
async def test_task_runner_rereads_after_handler_rollback_before_marking_failure(monkeypatch):
    task_id = uuid4()

    class Task:
        def __init__(self, *, stale: bool = False):
            self.id = task_id
            self.params = {}
            self.task_type = "acceptance.expiring-handler"
            self.status = task_service.STATUS_RUNNING
            self.error_message = None
            self.locked_by = "acceptance-worker"
            self.locked_at = datetime.now(timezone.utc)
            self.attempts = 1
            self.max_attempts = 1
            self.finished_at = None
            self.stale = stale

        def __getattribute__(self, name):
            if name in {"attempts", "max_attempts"} and object.__getattribute__(self, "stale"):
                raise RuntimeError("expired task must be reread after rollback")
            return object.__getattribute__(self, name)

    original = Task()
    refreshed = Task()

    class Session:
        reread = False
        commits = 0

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def get(self, _model, _id):
            return refreshed if self.reread else original

        async def rollback(self):
            self.reread = True

        async def commit(self):
            self.commits += 1

    session = Session()

    async def handler(current_session, _task):
        await current_session.rollback()
        original.stale = True
        raise RuntimeError("provider connection failed")

    monkeypatch.setattr(task_service, "async_session_factory", lambda: session)
    monkeypatch.setattr(task_service, "_emit_terminal_task_security_event", lambda *_args, **_kwargs: None)
    monkeypatch.setitem(task_service._HANDLERS, original.task_type, handler)

    await task_service._run_task(task_id)

    assert refreshed.status == task_service.STATUS_FAILED
    assert refreshed.error_message == "provider connection failed"
    assert refreshed.finished_at is not None
    assert session.commits == 1


@pytest.mark.asyncio
async def test_scene_model_resolution_does_not_dirty_global_llm_config():
    config_id = uuid4()
    scene_row = SimpleNamespace(config_id=config_id, model_name="scene-vision-model")
    global_config = SimpleNamespace(
        id=config_id,
        label="acceptance-provider",
        provider="custom",
        api_key="not-recorded",
        base_url="https://provider.invalid/v1",
            model_name="global-default-model",
            is_active=True,
            is_approved=True,
        )

    class Result:
        def __init__(self, value):
            self.value = value

        def scalar_one_or_none(self):
            return self.value

    class Session:
        def __init__(self):
            self.results = iter([Result(scene_row), Result(global_config)])

        async def execute(self, _statement):
            return next(self.results)

    resolved = await get_llm_config_for_scene(
        Session(),
        scene_key="asset_tagging",
        model_type="vision_llm",
    )

    assert resolved is not global_config
    assert resolved.model_name == "scene-vision-model"
    assert global_config.model_name == "global-default-model"


@pytest.mark.asyncio
async def test_asset_repository_applies_explicit_none_to_clear_ai_scores():
    asset = SimpleNamespace(confidence=0.91, hook_score=0.8, reuse_score=0.7)
    session = SimpleNamespace(flush=AsyncMock(), refresh=AsyncMock())

    await AssetRepository(session).update(
        asset,
        confidence=None,
        hook_score=None,
        reuse_score=None,
    )

    assert asset.confidence is None
    assert asset.hook_score is None
    assert asset.reuse_score is None


def test_tts_synthesize_route_stays_withdrawn_while_the_application_function_survives():
    """``ORPHAN-03``: the TTS HTTP surface is gone, the capability is not.

    ``close-content-unwired-surface-gaps`` removed the ``POST /tts/synthesize``
    route because no surface called it, while the voice capability the product
    UI really consumes is ``/brandkits/{kit_id}/voice-suggestion-jobs``. This
    test freezes both halves of that decision so a future reader cannot mistake
    the removed route for a regression, and cannot "restore" the capability by
    deleting the application-layer function instead of re-registering a route.
    """
    from app.api import tts as tts_api
    from app.main import _fastapi_app

    paths = _fastapi_app.openapi()["paths"]
    assert "/api/v1/tts/synthesize" not in paths
    assert not [path for path in paths if path.startswith("/api/v1/tts")]

    # The application-layer implementation is deliberately kept importable.
    assert callable(tts_api.synthesize_tts)
    assert tts_api.synthesize_tts.__name__ == "synthesize_tts"

    # And the sibling capability that replaced it is still a real route.
    assert "/api/v1/brandkits/{kit_id}/voice-suggestion-jobs" in paths
