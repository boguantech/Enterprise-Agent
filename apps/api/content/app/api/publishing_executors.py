from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.account_context_service import get_request_user, is_global_admin_account
from app.application.platform_account_handoff_service import BrowserHandoffService
from app.application.platform_account_runtime import (
    ensure_profile_writable,
    browser_account_runtime_status,
    novnc_assets_ready,
    read_worker_runtime_readiness,
    worker_runtime_identity_ready,
)
from app.application.platform_account_service import PlatformAccountService
from app.application.platform_metrics_catalog import (
    engagement_rate_rule,
    list_catalog_definitions,
    platform_display_name,
)
from app.application.platform_automation import raise_platform_automation_disabled
from app.application.publishing_service import PublishingService
from app.config import settings
from app.database import get_db
from app.exceptions import NotFoundError
from app.models.publishing_job import PublishingJob
from app.models.task_run import TaskRun
from app.models.user import User
from app.schemas.publishing_executor import (
    ContentPerformanceMetrics,
    PublishDraftConfirmationTaskParams,
    ExternalExecutionRef,
    PublishExecutionTaskParams,
    PublishExternalPollTaskParams,
    PublishLastError,
    PublishMetricsPullTaskParams,
    PublishingExecutorCapabilitiesResponse,
    PublishingExecutorJobResponse,
    PublishingExecutorSubmitRequest,
    PublishingExecutorSyncMetricsResponse,
    PlatformMetricsCatalogEntry,
    PlatformMetricsCatalogResponse,
    PublishingPublicCandidateConfirmRequest,
    PublicContentCandidate,
)

router = APIRouter(prefix="/publishing-executors", tags=["publishing-executors"])


def _automation_disabled() -> None:
    raise_platform_automation_disabled()


async def _ensure_job_access(
    db: AsyncSession,
    request: Request,
    job: PublishingJob,
) -> None:
    user = await get_request_user(db, request)
    if not user:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    if is_global_admin_account(user):
        return
    if not user.workspace_id or user.workspace_id != job.workspace_id:
        raise HTTPException(status_code=403, detail="Resource not accessible for this account")


async def _get_task_or_404(db: AsyncSession, task_run_id: uuid.UUID) -> TaskRun:
    task = await db.get(TaskRun, task_run_id)
    if task is None:
        raise NotFoundError("TaskRun", str(task_run_id))
    return task


ExecutorTaskParams = PublishExecutionTaskParams | PublishDraftConfirmationTaskParams | PublishExternalPollTaskParams | PublishMetricsPullTaskParams


def _parse_task_params(task: TaskRun) -> ExecutorTaskParams:
    errors: list[str] = []
    for schema in (PublishExecutionTaskParams, PublishDraftConfirmationTaskParams, PublishExternalPollTaskParams, PublishMetricsPullTaskParams):
        try:
            return schema.model_validate(task.params or {})
        except ValidationError as exc:
            errors.append(str(exc))
    raise HTTPException(
        status_code=409,
        detail=f"TaskRun params do not match publishing executor task params: {'; '.join(errors)}",
    )


def _parse_last_error(job: PublishingJob) -> PublishLastError | None:
    try:
        return PublishLastError.model_validate(job.last_error) if job.last_error else None
    except ValidationError:
        return None


def _parse_external_execution(job: PublishingJob) -> ExternalExecutionRef | None:
    refs = job.remote_refs or {}
    if not isinstance(refs, dict) or not refs.get("external_execution"):
        return None
    try:
        return ExternalExecutionRef.model_validate(refs["external_execution"])
    except ValidationError:
        return None


def _parse_content_performance(job: PublishingJob) -> ContentPerformanceMetrics | None:
    refs = job.remote_refs or {}
    actual_metrics = refs.get("actual_metrics") if isinstance(refs, dict) else None
    if not isinstance(actual_metrics, dict) or not actual_metrics.get("content_performance"):
        return None
    try:
        return ContentPerformanceMetrics.model_validate(actual_metrics["content_performance"])
    except ValidationError:
        return None


async def _original_submission_user_id(db: AsyncSession, task: TaskRun) -> uuid.UUID | None:
    current = task
    visited: set[uuid.UUID] = set()
    for _ in range(8):
        if current.id in visited:
            break
        visited.add(current.id)
        params = _parse_task_params(current)
        if isinstance(params, PublishExecutionTaskParams):
            return params.requested_by_user_id
        source_id = getattr(params, "source_task_run_id", None)
        if not source_id:
            break
        current = await _get_task_or_404(db, source_id)
    raise HTTPException(status_code=409, detail="Original draft submitter could not be resolved")


async def _candidate_confirmation_authority(
    db: AsyncSession,
    *,
    actor: User,
    job: PublishingJob,
    source_task: TaskRun,
) -> str:
    submitter_id = await _original_submission_user_id(db, source_task)
    if submitter_id and actor.id == submitter_id:
        return "original_submitter"
    submitter = await db.get(User, submitter_id) if submitter_id else None
    if submitter is not None and submitter.is_active and submitter.workspace_id == job.workspace_id:
        raise HTTPException(status_code=403, detail="Only the original submitter can confirm while that account is available")
    if is_global_admin_account(actor):
        return "global_admin_takeover"
    # Keep the authority check fail-closed for detached/test projections that
    # predate the explicit Content role fields.  Missing fields must never
    # grant takeover access, while real User rows always expose both fields.
    if (
        getattr(actor, "is_active", False)
        and getattr(actor, "content_role", "none") != "none"
        and getattr(actor, "content_role", None) == "workspace_admin"
        and getattr(actor, "workspace_id", None) == job.workspace_id
    ):
        return "workspace_admin_takeover"
    raise HTTPException(status_code=403, detail="Candidate takeover requires a workspace administrator")


def _validate_scheduled_at(scheduled_at: datetime | None) -> datetime | None:
    if scheduled_at is None:
        return None
    normalized = scheduled_at if scheduled_at.tzinfo else scheduled_at.replace(tzinfo=timezone.utc)
    if normalized <= datetime.now(timezone.utc):
        raise HTTPException(status_code=422, detail="scheduled_at must be in the future")
    return normalized


def _profile_root_writable() -> bool:
    try:
        ensure_profile_writable(settings.CONTENT_EXECUTOR_PROFILE_ROOT)
    except Exception:
        return False
    return True


async def _executor_job_response(
    db: AsyncSession,
    task: TaskRun,
) -> PublishingExecutorJobResponse:
    params = _parse_task_params(task)
    job = await PublishingService(db).get_job(params.publishing_job_id)
    external = _parse_external_execution(job)
    error = _parse_last_error(job)
    return PublishingExecutorJobResponse(
        task_run_id=task.id,
        publishing_job_id=params.publishing_job_id,
        platform_account_id=params.platform_account_id,
        task_status=task.status,
        platform=params.platform,
        mode=params.mode if hasattr(params, "mode") else "draft",
        platform_status=external.status if external else None,
        status_message=external.status_summary if external else None,
        evidence_available=bool(external and external.evidence_refs),
        platform_timestamp=external.platform_timestamp if external else None,
        window_started_at=external.window_started_at if external else None,
        window_ended_at=external.window_ended_at if external else None,
        confirmed_at=external.confirmed_at if external else None,
        content_performance=_parse_content_performance(job),
        failure_message=("平台任务执行未完成，请检查账号登录状态后重试。" if error else None),
        confirmation_scope=external.confirmation_scope if external else None,
        availability=external.availability if external else "unknown",
        availability_reason=external.availability_reason if external else None,
        public_observation_status=external.public_observation_status if external else "not_started",
        public_candidates=(
            [
                PublicContentCandidate(
                    public_url=candidate.public_url,
                    title=candidate.title,
                    published_at=candidate.published_at,
                    counters=candidate.counters,
                )
                for candidate in external.public_candidates
            ]
            if external and external.status != "completed"
            else []
        ),
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


@router.get("/capabilities", response_model=PublishingExecutorCapabilitiesResponse)
async def get_publishing_executor_capabilities(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    user = await get_request_user(db, request)
    if not user:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    enabled = bool(settings.CONTENT_EXECUTOR_ENABLED)
    handoff = BrowserHandoffService()
    worker_readiness = read_worker_runtime_readiness()
    worker_identity_ready = worker_runtime_identity_ready(worker_readiness)
    browser_runtime_configured = bool(
        settings.CONTENT_BROWSER_RUNTIME_ENABLED
        and worker_readiness.get("worker_ready") is True
        and worker_identity_ready
    )
    opencli_configured = bool(worker_readiness.get("opencli_ready") is True)
    profile_root_writable = _profile_root_writable()
    chromium_configured = bool(worker_readiness.get("chromium_ready") is True)
    browser_worker_ready = bool(
        worker_readiness.get("worker_ready") is True
        and worker_identity_ready
        and worker_readiness.get("xvfb_ready") is True
        and worker_readiness.get("x11vnc_ready") is True
        and worker_readiness.get("profile_root_writable") is True
    )
    novnc_assets_available = novnc_assets_ready()
    account_runtime_ready = bool(
        enabled
        and opencli_configured
        and chromium_configured
        and browser_runtime_configured
        and browser_worker_ready
        and profile_root_writable
        and handoff.is_configured
        and novnc_assets_available
    )
    shared_runtime_ready, _runtime_reason = browser_account_runtime_status()
    account_runtime_ready = bool(account_runtime_ready and shared_runtime_ready)
    return PublishingExecutorCapabilitiesResponse(
        enabled=enabled,
        real_runner=bool(settings.CONTENT_EXECUTOR_ENABLED),
        supported_platforms=["xiaohongshu", "wechat_official_account"],
        supported_modes_by_platform={
            "xiaohongshu": ["draft"],
            "wechat_official_account": ["draft"],
        },
        default_mode="draft",
        account_login_tasks_enabled=account_runtime_ready,
        draft_polling_enabled=False,
        metrics_pull_enabled=False,
        opencli_configured=opencli_configured,
        # The legacy bridge setting is intentionally not an MVP readiness signal.
        wechatsync_bridge_configured=False,
        profile_root_configured=bool(settings.CONTENT_EXECUTOR_PROFILE_ROOT.strip()),
        browser_handoff_enabled=handoff.is_configured,
        browser_handoff_provider=handoff.provider_name,
        browser_runtime_configured=browser_runtime_configured,
        browser_gateway_enabled=bool(settings.CONTENT_BROWSER_GATEWAY_ENABLED),
        browser_worker_ready=browser_worker_ready,
        browser_max_sessions=int(worker_readiness.get("max_sessions") or 0),
        profile_root_writable=profile_root_writable,
        chromium_configured=chromium_configured,
        novnc_assets_ready=novnc_assets_available,
        draft_only_product=True,
    )


@router.get("/metrics-catalog", response_model=PlatformMetricsCatalogResponse)
async def get_platform_metrics_catalog(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    if not await get_request_user(db, request):
        raise HTTPException(status_code=401, detail="Authenticated account required")
    entries = []
    for definition in list_catalog_definitions():
        entries.append(
            PlatformMetricsCatalogEntry.model_validate(
                {
                    "shipped_label": definition.shipped_label,
                    "canonical_platform": definition.canonical_platform,
                    "display_name": platform_display_name(definition.shipped_label),
                    "default_content_type": definition.default_content_type,
                    "executor_alias": definition.executor_alias,
                    "draft_supported": definition.draft_supported,
                    "metrics_by_content_type": {
                        content_type: [
                            {
                                **field.__dict__,
                                # Provider aliases are accepted only at ingest.  The
                                # public catalog must never advertise the retired
                                # aggregate key as a client-facing field.
                                "synonyms": [
                                    synonym
                                    for synonym in field.synonyms
                                    if synonym not in {"interactions", "total_interactions", "actual_interactions"}
                                ],
                                "raw_field_aliases": [
                                    alias
                                    for alias in field.raw_field_aliases
                                    if alias not in {"interactions", "total_interactions", "actual_interactions"}
                                ],
                            }
                            for field in fields
                        ]
                        for content_type, fields in definition.metrics_by_content_type.items()
                    },
                    "rate_rules_by_content_type": {
                        content_type: rule.__dict__
                        for content_type in definition.metrics_by_content_type
                        if (rule := engagement_rate_rule(
                            definition.canonical_platform,
                            content_type,
                        )) is not None
                    },
                    "unsupported_reason": definition.unsupported_reason,
                }
            )
        )
    return PlatformMetricsCatalogResponse(entries=entries)


@router.post("/jobs", response_model=PublishingExecutorJobResponse, status_code=201)
async def submit_publishing_executor_job(
    data: PublishingExecutorSubmitRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    user = await get_request_user(db, request)
    if not user:
        raise HTTPException(status_code=401, detail="Authenticated account required")

    publish_svc = PublishingService(db)
    account_svc = PlatformAccountService(db)
    job = await publish_svc.get_job(data.publishing_job_id)
    await _ensure_job_access(db, request, job)
    account = await account_svc.get_account(data.platform_account_id)
    if account.workspace_id != job.workspace_id:
        raise HTTPException(status_code=403, detail="platform_account_id must belong to the publishing job workspace")
    scheduled_at = _validate_scheduled_at(data.scheduled_at)

    task = await publish_svc.submit_external_execution_task(
        job=job,
        platform_account=account,
        mode=data.mode,
        scheduled_at=scheduled_at,
        requested_by_user_id=user.id,
    )
    await db.commit()
    await db.refresh(task)
    return await _executor_job_response(db, task)


@router.get("/jobs/{task_run_id}", response_model=PublishingExecutorJobResponse)
async def get_publishing_executor_job(
    task_run_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    task = await _get_task_or_404(db, task_run_id)
    params = _parse_task_params(task)
    job = await PublishingService(db).get_job(params.publishing_job_id)
    await _ensure_job_access(db, request, job)
    return await _executor_job_response(db, task)


@router.post("/jobs/{task_run_id}/sync-metrics", response_model=PublishingExecutorSyncMetricsResponse, status_code=201)
async def sync_publishing_executor_metrics(
    task_run_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    if not await get_request_user(db, request):
        raise HTTPException(status_code=401, detail="Authenticated account required")
    _automation_disabled()


@router.post("/jobs/{task_run_id}/confirm-draft", response_model=PublishingExecutorJobResponse, status_code=201)
async def confirm_existing_publishing_draft(
    task_run_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    if not await get_request_user(db, request):
        raise HTTPException(status_code=401, detail="Authenticated account required")
    _automation_disabled()


@router.post("/jobs/{task_run_id}/restart-poll", response_model=PublishingExecutorJobResponse, status_code=201)
async def restart_publishing_executor_poll(
    task_run_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    if not await get_request_user(db, request):
        raise HTTPException(status_code=401, detail="Authenticated account required")
    _automation_disabled()


@router.post("/jobs/{task_run_id}/confirm-public-candidate", response_model=PublishingExecutorJobResponse)
async def confirm_publishing_public_candidate(
    task_run_id: uuid.UUID,
    data: PublishingPublicCandidateConfirmRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    if not await get_request_user(db, request):
        raise HTTPException(status_code=401, detail="Authenticated account required")
    _automation_disabled()
