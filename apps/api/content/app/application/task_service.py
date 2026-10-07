from __future__ import annotations

import asyncio
import json
import logging
import os
import socket
import time
import uuid
from collections.abc import Awaitable, Callable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import DateTime, cast, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_factory
from app.application.platform_automation import raise_platform_automation_disabled
from app.models.task_run import TaskRun

logger = logging.getLogger(__name__)

STATUS_PENDING = "pending"
STATUS_RUNNING = "running"
STATUS_COMPLETED = "completed"
STATUS_FAILED = "failed"
STATUS_CANCELLED = "cancelled"
PERIODIC_FEISHU_APPROVAL_POLL_INTERVAL = timedelta(minutes=5)
WEEKLY_REPORT_TRIGGER_WEEKDAY = 0
WEEKLY_REPORT_TRIGGER_HOUR = 9

TaskHandler = Callable[[AsyncSession, TaskRun], Awaitable[None]]
_HANDLERS: dict[str, TaskHandler] = {}
_DISABLED_PLATFORM_AUTOMATION_TASKS = {
    "publish.external.draft.confirm",
    "publish.external.publish.poll",
    "publish.external.metrics.pull",
}


def _emit_terminal_task_security_event(task: TaskRun, *, result: str) -> None:
    """Expose a safe dead-letter fact for terminal DAM task failures.

    ``TaskRun`` remains the only durable task ledger.  The event deliberately
    omits task/entity identifiers and raw params; the target monitoring stack
    can aggregate it by operation and hashed Workspace without receiving
    cross-domain identities or payloads.
    """
    if not task.task_type.startswith("dam."):
        return
    from app.adapters.dam_contract import log_dam_security_event

    workspace_id: uuid.UUID | None = None
    raw_workspace_id = (task.params or {}).get("workspace_id")
    if raw_workspace_id:
        try:
            workspace_id = uuid.UUID(str(raw_workspace_id))
        except (TypeError, ValueError):
            workspace_id = None
    log_dam_security_event(
        event_type="dead_letter",
        operation=task.task_type,
        result=result,
        workspace_id=workspace_id,
        retry_classification="terminal",
    )


def register_task_handler(task_type: str) -> Callable[[TaskHandler], TaskHandler]:
    def _decorator(handler: TaskHandler) -> TaskHandler:
        _HANDLERS[task_type] = handler
        return handler

    return _decorator


async def enqueue_task(
    db: AsyncSession,
    *,
    task_type: str,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    params: dict[str, Any] | None = None,
    unique_key: str | None = None,
    max_attempts: int = 3,
    scheduled_at: datetime | None = None,
) -> TaskRun:
    """Create a durable task, deduping active work by unique_key.

    The caller owns transaction commit. Returning an existing active row keeps
    repeated upload/retry clicks from spawning duplicate long-running work.
    """
    if task_type in _DISABLED_PLATFORM_AUTOMATION_TASKS:
        # Legacy polling/sync inputs remain recognizable only so they can be
        # rejected before a TaskRun or metrics snapshot is created.
        raise_platform_automation_disabled()
    if unique_key:
        existing = (
            await db.execute(
                select(TaskRun).where(
                    TaskRun.unique_key == unique_key,
                    TaskRun.status.in_([STATUS_PENDING, STATUS_RUNNING]),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

    task_params = dict(params or {})
    from app.observability import current_traceparent, normalize_traceparent
    parent_trace = normalize_traceparent(current_traceparent.get())
    if parent_trace and "traceparent" not in task_params:
        task_params["traceparent"] = parent_trace
    if scheduled_at is not None:
        task_params["scheduled_at"] = scheduled_at.isoformat()

    task = TaskRun(
        task_type=task_type,
        entity_type=entity_type,
        entity_id=entity_id,
        params=task_params,
        unique_key=unique_key,
        max_attempts=max_attempts,
        status=STATUS_PENDING,
    )
    try:
        async with db.begin_nested():
            db.add(task)
            await db.flush()
    except IntegrityError:
        if not unique_key:
            raise
        existing = (
            await db.execute(
                select(TaskRun).where(
                    TaskRun.unique_key == unique_key,
                    TaskRun.status.in_([STATUS_PENDING, STATUS_RUNNING]),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing
        raise
    return task


async def enqueue_asset_parse(
    db: AsyncSession,
    asset_id: uuid.UUID,
    *,
    local_user_id: uuid.UUID | None = None,
) -> TaskRun:
    return await enqueue_task(
        db,
        task_type="asset.parse",
        entity_type="asset",
        entity_id=asset_id,
        params={"local_user_id": str(local_user_id)} if local_user_id is not None else None,
        unique_key=f"asset.parse:{asset_id}",
        max_attempts=2,
    )


async def enqueue_offer_model_inference(db: AsyncSession, offer_id: uuid.UUID) -> TaskRun:
    return await enqueue_task(
        db,
        task_type="offer.infer_model",
        entity_type="offer",
        entity_id=offer_id,
        unique_key=f"offer.infer_model:{offer_id}",
        max_attempts=2,
    )


async def enqueue_publish_review_delivery(
    db: AsyncSession,
    job_id: uuid.UUID,
    *,
    scheduled_at: datetime | None = None,
) -> TaskRun:
    return await enqueue_task(
        db,
        task_type="publish.review.deliver",
        entity_type="publish_job",
        entity_id=job_id,
        unique_key=f"publish.review.deliver:{job_id}",
        params={"job_id": str(job_id), "stage": "review"},
        max_attempts=1,
        scheduled_at=scheduled_at,
    )


async def enqueue_publish_dispatch_delivery(db: AsyncSession, job_id: uuid.UUID) -> TaskRun:
    return await enqueue_task(
        db,
        task_type="publish.dispatch.deliver",
        entity_type="publish_job",
        entity_id=job_id,
        unique_key=f"publish.dispatch.deliver:{job_id}",
        params={"job_id": str(job_id), "stage": "dispatch"},
        max_attempts=1,
    )


async def enqueue_feishu_approval_poll(db: AsyncSession) -> TaskRun:
    return await enqueue_task(
        db,
        task_type="feishu.approval.poll",
        entity_type="system",
        params={"scheduled_at": datetime.now(timezone.utc).isoformat()},
        unique_key="feishu.approval.poll",
        max_attempts=1,
    )


async def enqueue_weekly_report_if_due(
    db: AsyncSession,
    *,
    now: datetime | None = None,
) -> TaskRun | None:
    now = now or datetime.now(timezone.utc)
    if now.weekday() != WEEKLY_REPORT_TRIGGER_WEEKDAY or now.hour != WEEKLY_REPORT_TRIGGER_HOUR:
        return None

    start_date, end_date = _default_weekly_report_window(now.date())
    unique_key = f"weekly.report:{start_date.isoformat()}:{end_date.isoformat()}"
    existing = (
        await db.execute(select(TaskRun).where(TaskRun.unique_key == unique_key).limit(1))
    ).scalar_one_or_none()
    if existing is not None:
        return existing

    return await enqueue_task(
        db,
        task_type="weekly.report",
        entity_type="system",
        params={
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "scheduled_at": now.isoformat(),
            "trigger": "scheduler",
        },
        unique_key=unique_key,
        max_attempts=1,
    )


async def requeue_stale_running_tasks(
    db: AsyncSession,
    *,
    max_age: timedelta = timedelta(minutes=10),
) -> int:
    """Return tasks left running by a dead worker back to the pending queue."""
    stale_before = datetime.now(timezone.utc) - max_age
    result = await db.execute(
        update(TaskRun)
        .where(
            TaskRun.status == STATUS_RUNNING,
            TaskRun.locked_at.isnot(None),
            TaskRun.locked_at < stale_before,
        )
        .values(
            status=STATUS_PENDING,
            locked_by=None,
            locked_at=None,
            error_message="Recovered from stale worker lock",
        )
    )
    recovered = int(result.rowcount or 0)
    if recovered:
        from app.adapters.dam_contract import log_dam_security_event

        log_dam_security_event(
            event_type="backlog",
            operation="task.recovery",
            result="requeued",
        )
    return recovered


async def task_worker_loop(
    *,
    worker_id: str | None = None,
    poll_interval: float = 2.0,
    batch_size: int = 1,
) -> None:
    worker_id = worker_id or f"{socket.gethostname()}:{uuid.uuid4()}"
    logger.info("Task worker started: %s", worker_id)
    readiness_path = os.getenv("CONTENT_TASK_WORKER_READINESS_FILE", "").strip()
    worker_instance_id = uuid.uuid4().hex
    next_periodic_enqueue_at = datetime.now(timezone.utc)
    next_browser_profile_reap_at = datetime.now(timezone.utc)
    while True:
        if readiness_path:
            readiness = Path(readiness_path)
            readiness.parent.mkdir(parents=True, exist_ok=True)
            staging = readiness.with_suffix(".tmp")
            staging.write_text(
                json.dumps({
                    "checked_at": time.time(),
                    "worker_ready": True,
                    "worker_id": worker_id,
                    "worker_instance_id": worker_instance_id,
                }),
                encoding="utf-8",
            )
            staging.replace(readiness)
        try:
            now = datetime.now(timezone.utc)
            if worker_id.startswith("content-worker-browser") and now >= next_browser_profile_reap_at:
                from app.application.platform_account_runtime import reap_idle_browser_sessions

                reap_idle_browser_sessions()
                next_browser_profile_reap_at = now + timedelta(minutes=1)
            if now >= next_periodic_enqueue_at:
                await _ensure_periodic_tasks()
                next_periodic_enqueue_at = now + PERIODIC_FEISHU_APPROVAL_POLL_INTERVAL
            processed = await run_pending_tasks_once(worker_id=worker_id, limit=batch_size)
        except Exception:
            logger.warning("Task worker loop iteration failed", exc_info=True)
            processed = 0
        if processed == 0:
            await asyncio.sleep(poll_interval)


async def run_pending_tasks_once(*, worker_id: str, limit: int = 1) -> int:
    processed = 0
    for _ in range(limit):
        task_id = await _claim_next_task(worker_id)
        if task_id is None:
            break
        await _run_task(task_id)
        processed += 1
    return processed


async def _claim_next_task(worker_id: str) -> uuid.UUID | None:
    async with async_session_factory() as session:
        now = datetime.now(timezone.utc)
        scheduled_text = TaskRun.params["scheduled_at"].astext
        stmt = (
            select(TaskRun)
            .where(
                TaskRun.status == STATUS_PENDING,
                or_(
                    scheduled_text.is_(None),
                    cast(scheduled_text, DateTime(timezone=True)) <= now,
                ),
            )
            .order_by(TaskRun.created_at.asc())
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        task = (await session.execute(stmt)).scalar_one_or_none()
        if task is None:
            return None

        task.status = STATUS_RUNNING
        task.locked_by = worker_id
        task.locked_at = now
        task.started_at = task.started_at or now
        task.attempts += 1
        task.error_message = None
        await session.commit()
        return task.id


async def _run_task(task_id: uuid.UUID) -> None:
    async with async_session_factory() as session:
        task = await session.get(TaskRun, task_id)
        if task is None:
            return
        task_type = task.task_type

        from app.observability import current_traceparent, normalize_traceparent
        trace_token = current_traceparent.set(
            normalize_traceparent((task.params or {}).get("traceparent"))
        )

        try:
            if task.task_type in _DISABLED_PLATFORM_AUTOMATION_TASKS:
                task.status = STATUS_FAILED
                task.error_message = "PLATFORM_AUTOMATION_DISABLED: 产品能力已停用"
                task.locked_by = None
                task.locked_at = None
                task.finished_at = datetime.now(timezone.utc)
                _emit_terminal_task_security_event(task, result="automation_disabled")
                await session.commit()
                return

            handler = _HANDLERS.get(task_type)
            if handler is None:
                task.status = STATUS_FAILED
                task.error_message = f"No handler registered for task_type={task_type}"
                task.locked_by = None
                task.locked_at = None
                task.finished_at = datetime.now(timezone.utc)
                _emit_terminal_task_security_event(task, result="handler_missing")
                await session.commit()
                return

            try:
                await handler(session, task)
                if task.status == STATUS_CANCELLED:
                    task.progress = task.progress or 0
                    task.locked_by = None
                    task.locked_at = None
                    task.finished_at = task.finished_at or datetime.now(timezone.utc)
                    await session.commit()
                    return
                task.status = STATUS_COMPLETED
                task.progress = 100
                task.error_message = None
                task.locked_by = None
                task.locked_at = None
                task.finished_at = datetime.now(timezone.utc)
                await session.commit()
            except Exception as exc:
                logger.warning("Task %s (%s) failed", task_id, task_type, exc_info=True)
                # A handler may have rolled back its own work, which expires
                # this task instance. Re-read before applying the existing
                # retry/failed transition instead of lazily loading it here.
                await session.rollback()
                task = await session.get(TaskRun, task_id)
                if task is None:
                    logger.info("Task %s was deleted while its handler failed", task_id)
                    return
                task.error_message = str(exc)[:4000]
                task.locked_by = None
                task.locked_at = None
                if task.attempts >= task.max_attempts:
                    task.status = STATUS_FAILED
                    task.finished_at = datetime.now(timezone.utc)
                    _emit_terminal_task_security_event(task, result="max_attempts_exhausted")
                else:
                    task.status = STATUS_PENDING
                await session.commit()
        finally:
            current_traceparent.reset(trace_token)


async def _ensure_periodic_tasks() -> None:
    async with async_session_factory() as session:
        await enqueue_feishu_approval_poll(session)
        await enqueue_weekly_report_if_due(session)
        await session.commit()


@register_task_handler("asset.parse")
async def _handle_asset_parse(session: AsyncSession, task: TaskRun) -> None:
    if task.entity_id is None:
        raise ValueError("asset.parse requires entity_id")
    from app.adapters.asset_parser import LocalAssetParser, LocalMetadataExtractor
    from app.adapters.storage import LocalStorageAdapter
    from app.application.asset_service import AssetService

    extractor = LocalMetadataExtractor()
    parser = LocalAssetParser(extractor)
    svc = AssetService(session, LocalStorageAdapter())
    raw_actor = (task.params or {}).get("local_user_id")
    local_user_id = uuid.UUID(str(raw_actor)) if raw_actor else None
    await svc.run_parse(
        task.entity_id, extractor, parser, local_user_id=local_user_id
    )


@register_task_handler("offer.infer_model")
async def _handle_offer_model(session: AsyncSession, task: TaskRun) -> None:
    if task.entity_id is None:
        raise ValueError("offer.infer_model requires entity_id")
    from app.adapters.ai import get_ai_adapter
    from app.models.offer import Offer

    offer = await session.get(Offer, task.entity_id)
    if offer is None:
        logger.info("offer.infer_model skipped: offer %s not found", task.entity_id)
        return
    ai = await get_ai_adapter(session, scene_key="offer_model")
    model = await ai.infer_offer_model(
        name=offer.name,
        description=offer.description or "",
        offer_type=offer.offer_type,
    )
    offer.offer_model = model
    await session.flush()


@register_task_handler("dam.review.submit")
async def _handle_dam_review_submit(session: AsyncSession, task: TaskRun) -> None:
    from app.application.publishing_service import execute_dam_review_submit_task

    await execute_dam_review_submit_task(session, task)


@register_task_handler("dam.media.reconcile")
async def _handle_dam_media_reconcile(session: AsyncSession, task: TaskRun) -> None:
    from app.application.asset_service import execute_dam_media_reconcile_task

    await execute_dam_media_reconcile_task(session, task)


@register_task_handler("brandkit.voice.suggest")
async def _handle_brand_voice_suggestion(session: AsyncSession, task: TaskRun) -> None:
    from app.application.brand_voice_suggestion_service import execute_job

    await execute_job(session, task)


@register_task_handler("image.article_cover.generate")
async def _handle_article_cover_generation(session: AsyncSession, task: TaskRun) -> None:
    if task.entity_id is None:
        raise ValueError("image.article_cover.generate requires entity_id")
    from app.application.image_service import create_article_cover_job
    from app.config import settings
    from app.exceptions import AppError
    from app.models.image_generation_job import ImageGenerationJob
    from app.schemas.image_generation import ArticleCoverJobCreate

    params = dict(task.params or {})
    creation_id = uuid.UUID(str(params.get("creation_id") or ""))
    request = ArticleCoverJobCreate.model_validate(params.get("request") or {})
    try:
        await asyncio.wait_for(
            create_article_cover_job(
                session,
                creation_id,
                request,
                existing_job_id=task.entity_id,
            ),
            timeout=max(1.0, float(settings.IMAGE_WALL_TIMEOUT_SECONDS)),
        )
    except asyncio.TimeoutError as exc:
        job = await session.get(ImageGenerationJob, task.entity_id)
        if job is not None and job.status != "completed":
            job.status = "failed"
            job.params = {
                **(job.params or {}),
                "retryable": True,
                "provider_state": "failed",
            }
            job.error_message = "IMAGE_PROVIDER_TIMEOUT: 图片生成等待超时，任务可稍后重试。"
            job.finished_at = datetime.now(timezone.utc)
            await session.flush()
        raise AppError(
            "IMAGE_PROVIDER_TIMEOUT",
            "图片生成等待超时，任务可稍后重试。",
            504,
        ) from exc


@register_task_handler("publish.review.deliver")
async def _handle_publish_review(session: AsyncSession, task: TaskRun) -> None:
    if task.entity_id is None:
        raise ValueError("publish.review.deliver requires entity_id")
    from app.application.publishing_service import PublishingService

    svc = PublishingService(session)
    await svc.deliver_review_job(task.entity_id)


@register_task_handler("publish.dispatch.deliver")
async def _handle_publish_dispatch(session: AsyncSession, task: TaskRun) -> None:
    if task.entity_id is None:
        raise ValueError("publish.dispatch.deliver requires entity_id")
    from app.application.publishing_service import PublishingService

    svc = PublishingService(session)
    await svc.deliver_dispatch_job(task.entity_id)


@register_task_handler("publish.external.execute")
async def _handle_publish_external_execute(session: AsyncSession, task: TaskRun) -> None:
    from app.application.publishing_executor_service import PublishingExecutorService

    await PublishingExecutorService(session).execute_task(task)


@register_task_handler("publish.external.draft.confirm")
async def _handle_publish_external_draft_confirm(session: AsyncSession, task: TaskRun) -> None:
    from app.application.publishing_executor_service import PublishingExecutorService

    await PublishingExecutorService(session).confirm_draft_task(task)


@register_task_handler("publish.external.publish.poll")
async def _handle_publish_external_publish_poll(session: AsyncSession, task: TaskRun) -> None:
    from app.application.publishing_executor_service import PublishingExecutorService

    await PublishingExecutorService(session).poll_publish_task(task)


@register_task_handler("publish.external.metrics.pull")
async def _handle_publish_external_metrics_pull(session: AsyncSession, task: TaskRun) -> None:
    from app.application.publishing_executor_service import PublishingExecutorService

    await PublishingExecutorService(session).pull_metrics_task(task)


@register_task_handler("platform.account.login")
async def _handle_platform_account_login(session: AsyncSession, task: TaskRun) -> None:
    from app.application.platform_account_task_service import PlatformAccountTaskService

    await PlatformAccountTaskService(session).handle_task(task)


@register_task_handler("platform.account.verify")
async def _handle_platform_account_verify(session: AsyncSession, task: TaskRun) -> None:
    from app.application.platform_account_task_service import PlatformAccountTaskService

    await PlatformAccountTaskService(session).handle_task(task)


@register_task_handler("feishu.approval.poll")
async def _handle_feishu_approval_poll(session: AsyncSession, _task: TaskRun) -> None:
    from app.application.feishu_approval_service import sync_pending_feishu_approvals

    await sync_pending_feishu_approvals(session)


@register_task_handler("predict.oransim")
async def _handle_oransim_predict(session: AsyncSession, task: TaskRun) -> None:
    if task.entity_id is None:
        raise ValueError("predict.oransim requires entity_id")
    from app.application.prediction_service import (
        PREDICTION_INTERNAL_INPUT,
        PredictionRouteError,
        _resolve_platform,
        persist_prediction_result,
        predict_creation,
    )
    from app.models.creation import Creation
    from app.models.offer import Offer
    from app.models.workspace import Workspace
    from app.models.strategy_simulation import StrategySimulationReview
    from app.application.strategy_simulation_service import StrategySimulationReviewService

    creation = await session.get(Creation, task.entity_id)
    if creation is None:
        logger.info("predict.oransim skipped: creation %s not found", task.entity_id)
        return
    offer = await session.get(Offer, creation.offer_id) if creation.offer_id else None
    review = None
    review_id = (task.params or {}).get("strategy_simulation_review_id")
    if review_id:
        review = await session.get(StrategySimulationReview, uuid.UUID(str(review_id)))
        if review is None or review.creation_id != creation.id:
            raise ValueError("predict.oransim review does not belong to the task Creation")
        review.status = "running"
        review.error_message = None
        await session.commit()

    workspace_is_test = False
    workspace = await session.get(Workspace, creation.workspace_id)
    if workspace is not None:
        workspace_is_test = bool(workspace.is_test)

    # Resolve only the approved business prediction settings. Technical
    # Oransim parameters are no longer read from task/runtime settings.
    from app.application.setting_service import get_workspace_prediction_settings

    prediction_settings = await get_workspace_prediction_settings(session, creation.workspace_id)
    prediction_profile = prediction_settings.prediction_profile.value

    # Business routing is authoritative. Task payloads cannot select a
    # sidecar/legacy profile or silently disable the Persona route.
    merged_params = dict(task.params or {})
    merged_params["persona_ai_enabled"] = bool(prediction_settings.persona_ai_enabled)
    merged_params["prediction_profile"] = prediction_profile
    merged_params.pop("use_llm", None)
    llm_config = None
    if prediction_profile == "lightgbm_persona_accuracy":
        from app.application.setting_service import resolve_prediction_llm_config

        # There is exactly one Persona provider path: Workspace safe
        # reference -> global oransim_prediction/text_llm scene -> active and
        # approved global credential.  The resolver deliberately treats an
        # invalid/empty Workspace reference as an error, so this handler must
        # never branch on truthiness and silently fall back to another scene
        # or credential.
        try:
            llm_config = await resolve_prediction_llm_config(session, creation.workspace_id)
        except Exception as exc:
            # Provider governance failures happen before the HTTP call, but
            # are still prediction attempts and therefore require the same
            # immutable failed snapshot/provenance as upstream failures.
            provider_provenance = None
            override = getattr(prediction_settings, "override", None)
            provider_config_id = getattr(override, "provider_config_id", None)
            provider_model = getattr(override, "provider_model", None)
            if provider_config_id is not None or provider_model:
                provider_provenance = [
                    {
                        "source": "configuration",
                        "provider_config_id": str(provider_config_id or ""),
                        "model": str(provider_model or ""),
                        "provider_source": "workspace_override",
                        "attempt_only": True,
                    }
                ]
            else:
                # Preserve safe global-scene identity even when authorization
                # rejects the Workspace. Never include key/base URL material.
                effective_provider = getattr(prediction_settings, "effective_provider", None)
                if effective_provider is not None:
                    provider_provenance = [
                        {
                            "source": "configuration",
                            "provider": str(getattr(effective_provider, "provider", "")),
                            "model": str(getattr(effective_provider, "model", "")),
                            "provider_config_id": str(getattr(effective_provider, "config_id", "")),
                            "provider_source": str(getattr(effective_provider, "source", "global_scene_default")),
                            "attempt_only": True,
                        }
                    ]
            route_error = PredictionRouteError(
                failure_source="CONTENT_PREDICTION_PROVIDER_UNAVAILABLE",
                profile=prediction_profile,
                mode="lightgbm_persona",
                platform=_resolve_platform(merged_params.get("platform") or "douyin"),
                input_snapshot={"task_params": merged_params},
                message=str(exc),
                persona_provenance=provider_provenance,
                persona_source="configuration",
            )
            _snapshot, failure = await persist_prediction_result(
                session,
                creation=creation,
                error=route_error,
            )
            structured = dict(creation.structured_content or {})
            structured["oransim_prediction"] = failure
            structured["prediction_error"] = str(route_error)
            creation.structured_content = structured
            if review is not None:
                await StrategySimulationReviewService(session).record_failure(
                    review=review,
                    error=route_error,
                    terminal=task.attempts >= task.max_attempts,
                )
            # Persist the immutable failed prediction snapshot before
            # re-raising. The worker's outer error handler rolls back its
            # transaction, so this commit is required to retain provenance.
            await session.commit()
            raise route_error from exc

    try:
        prediction = await predict_creation(
            creation,
            task_params=merged_params,
            offer=offer,
            workspace_is_test=workspace_is_test,
            llm_config=llm_config,
        )
    except PredictionRouteError as exc:
        _snapshot, failure = await persist_prediction_result(
            session,
            creation=creation,
            error=exc,
        )
        structured = dict(creation.structured_content or {})
        structured["oransim_prediction"] = failure
        structured["prediction_error"] = str(exc)
        creation.structured_content = structured
        if review is not None:
            await StrategySimulationReviewService(session).record_failure(
                review=review,
                error=exc,
                terminal=task.attempts >= task.max_attempts,
            )
        # Preserve failed Persona/LightGBM snapshot provenance before the
        # worker catches and rolls back the task transaction.
        await session.commit()
        raise
    except Exception as exc:
        if review is not None:
            await StrategySimulationReviewService(session).record_failure(
                review=review,
                error=exc,
                terminal=task.attempts >= task.max_attempts,
            )
            await session.commit()
        raise
    if PREDICTION_INTERNAL_INPUT in prediction:
        _snapshot, prediction = await persist_prediction_result(
            session,
            creation=creation,
            prediction=prediction,
        )
    if review is not None:
        await StrategySimulationReviewService(session).complete_review(
            review=review,
            creation=creation,
            prediction=prediction,
        )
    else:
        structured = dict(creation.structured_content or {})
        structured["oransim_prediction"] = prediction
        creation.structured_content = structured
        await session.flush()


@register_task_handler("weekly.report")
async def _handle_weekly_report(session: AsyncSession, task: TaskRun) -> None:
    from app.application.report_service import ReportService
    from app.models.workspace import Workspace

    params = dict(task.params or {})
    start_date = date.fromisoformat(str(params.get("start_date") or _default_weekly_report_window(date.today())[0]))
    end_date = date.fromisoformat(str(params.get("end_date") or _default_weekly_report_window(date.today())[1]))
    platform = str(params.get("platform") or "").strip() or None
    workspace_id_raw = str(params.get("workspace_id") or "").strip()

    if workspace_id_raw:
        workspace_ids = [uuid.UUID(workspace_id_raw)]
    else:
        result = await session.execute(select(Workspace.id))
        workspace_ids = list(result.scalars().all())

    svc = ReportService(session)
    reports: list[dict[str, Any]] = []
    total = len(workspace_ids)
    for index, workspace_id in enumerate(workspace_ids, start=1):
        report = await svc.generate_weekly_report(
            workspace_id=workspace_id,
            start_date=start_date,
            end_date=end_date,
            platform=platform,
        )
        reports.append(report.model_dump(mode="json"))
        task.progress = int(index * 100 / total) if total else 100
        await session.flush()

    params["generated_at"] = datetime.now(timezone.utc).isoformat()
    params["workspace_count"] = len(workspace_ids)
    params["reports"] = reports
    task.params = params
    task.progress = 100
    await session.flush()


def _default_weekly_report_window(today: date) -> tuple[date, date]:
    end_date = today - timedelta(days=1)
    start_date = end_date - timedelta(days=6)
    return start_date, end_date
