import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import noload

from app.adapters.dam_contract import (
    DamHmacSigner,
    DamInboundReceiptService,
    require_real_mode_configuration,
)
from app.api.deps import PaginationDep
from app.application.account_context_service import enforce_request_workspace_id, get_request_user
from app.application.safe_projection import (
    public_channel_auth_config,
    public_channel_health,
    public_channel_message_preset,
    public_channel_routing_config,
    safe_business_error,
)
from app.application.channel_secrets import channel_endpoint_configured
from app.application.publishing_service import PublishingService
from app.application.dam_identity_service import dam_binding_resolver
from app.config import settings
from app.database import get_db
from app.exceptions import AppError
from app.schemas.common import PaginatedResponse
from app.schemas.publish import (
    DamReviewCallbackRequest,
    DamReviewCallbackData,
    DamReviewCallbackMeta,
    DamReviewCallbackResponse,
    DamReviewSubmitRequest,
    DamFinishedVideoJobCreate,
    DamIntegrationStatusResponse,
    FeishuApprovalDefinitionResponse,
    FeishuDirectoryDepartmentResponse,
    FeishuDirectoryUserResponse,
    WorkspaceFeishuConfigResponse,
    WorkspaceFeishuConfigUpdate,
    PublishActionRequest,
    PublishChannelCreate,
    PublishChannelHealthResponse,
    PublishChannelResponse,
    PublishChannelUpdate,
    PublishJobCreate,
    PublishJobMetricsUpdate,
    PublishJobResponse,
    _public_remote_refs as _public_remote_refs,
)
from app.models.asset import Asset
from app.models.publishing_job import PublishingJob
from app.models.workspace import Workspace
from app.security_roles import is_super_admin
from app.schemas.dam_integration import (
    DamFinishedVideoProjection,
    DamListResponse,
    DamSingleResponse,
    DamResponseMeta,
    DamScriptSubmissionProjection,
)


def _is_script_content_type(value: object) -> bool:
    normalized = str(value or "").strip().lower()
    return normalized == "script" or normalized.startswith("script_")

router = APIRouter(prefix="/publish", tags=["publish"])
publishing_jobs_router = APIRouter(prefix="/publishing-jobs", tags=["publishing-jobs"])

def _channel_response(channel) -> PublishChannelResponse:
    return PublishChannelResponse.model_validate(
        {
            "id": channel.id,
            "workspace_id": channel.workspace_id,
            "name": channel.name,
            "role": channel.role,
            "adapter_type": channel.adapter_type,
            "endpoint_configured": channel_endpoint_configured(channel.endpoint_url),
            "auth_config": public_channel_auth_config(channel.auth_config),
            "routing_config": public_channel_routing_config(channel.routing_config),
            "message_preset": public_channel_message_preset(channel.message_preset),
            "is_active": channel.is_active,
            "created_at": channel.created_at,
            "updated_at": channel.updated_at,
        }
    )


def _feishu_config_response(config) -> WorkspaceFeishuConfigResponse:
    return WorkspaceFeishuConfigResponse(
        id=config.id,
        workspace_id=config.workspace_id,
        app_id=config.app_id,
        has_app_secret=bool(config.app_secret),
        has_bot_verification_token=bool(config.bot_verification_token),
        is_active=config.is_active,
        created_at=config.created_at,
        updated_at=config.updated_at,
    )


def _as_feishu_http_error(exc: Exception) -> HTTPException:
    retryable = getattr(exc, "retryable", False)
    return HTTPException(
        status_code=502 if retryable else 400,
        detail=safe_business_error(exc, fallback="飞书连接检查未完成，请检查配置与权限。"),
    )


async def _resolve_publish_workspace_id(
    db: AsyncSession,
    request: Request,
    workspace_id: uuid.UUID | None,
) -> uuid.UUID:
    user = await get_request_user(db, request)
    if not user:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    resolved = await enforce_request_workspace_id(db, request, workspace_id)
    if resolved is not None:
        return resolved
    if user.workspace_id is not None:
        return user.workspace_id
    raise HTTPException(status_code=400, detail="workspace_id is required for this request")


async def _ensure_channel_access(
    svc: PublishingService,
    db: AsyncSession,
    request: Request,
    channel_id: uuid.UUID,
):
    channel = await svc.get_channel(channel_id)
    user = await get_request_user(db, request)
    if not user:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    if is_super_admin(user):
        selected = await enforce_request_workspace_id(db, request, channel.workspace_id)
        if selected != channel.workspace_id:
            raise HTTPException(status_code=403, detail="Resource not accessible for this account")
        return channel
    if not user.workspace_id or channel.workspace_id != user.workspace_id:
        raise HTTPException(status_code=403, detail="Resource not accessible for this account")
    return channel


async def _ensure_job_access(
    svc: PublishingService,
    db: AsyncSession,
    request: Request,
    job_id: uuid.UUID,
):
    job = await svc.get_job(job_id)
    user = await get_request_user(db, request)
    if not user:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    if is_super_admin(user):
        selected = await enforce_request_workspace_id(db, request, job.workspace_id)
        if selected != job.workspace_id:
            raise HTTPException(status_code=403, detail="Resource not accessible for this account")
        return job
    if not user.workspace_id or job.workspace_id != user.workspace_id:
        raise HTTPException(status_code=403, detail="Resource not accessible for this account")
    return job


@router.get("/feishu-config", response_model=WorkspaceFeishuConfigResponse)
async def get_publish_feishu_config(
    request: Request,
    workspace_id: uuid.UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    scoped_workspace_id = await _resolve_publish_workspace_id(db, request, workspace_id)
    svc = PublishingService(db)
    config = await svc.get_workspace_feishu_config(scoped_workspace_id)
    if config is None:
        raise HTTPException(status_code=404, detail="Workspace Feishu config not found")
    return _feishu_config_response(config)


@router.put("/feishu-config", response_model=WorkspaceFeishuConfigResponse)
async def put_publish_feishu_config(
    data: WorkspaceFeishuConfigUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    scoped_workspace_id = await _resolve_publish_workspace_id(db, request, data.workspace_id)
    svc = PublishingService(db)
    config = await svc.upsert_workspace_feishu_config(
        scoped_workspace_id,
        data.model_copy(update={"workspace_id": scoped_workspace_id}),
    )
    await db.commit()
    await db.refresh(config)
    return _feishu_config_response(config)


@router.get("/feishu/approvals", response_model=list[FeishuApprovalDefinitionResponse])
async def list_feishu_approvals(
    request: Request,
    workspace_id: uuid.UUID | None = Query(None),
    page_size: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    scoped_workspace_id = await _resolve_publish_workspace_id(db, request, workspace_id)
    from app.application.feishu_approval_service import FeishuApprovalService

    service = FeishuApprovalService(session=db)
    try:
        return await service.list_approval_definitions(
            workspace_id=scoped_workspace_id,
            page_size=page_size,
        )
    except Exception as exc:
        svc = PublishingService(db)
        fallback_channels = await svc.list_channels(
            scoped_workspace_id,
            role="review",
            adapter_type="feishu_approval",
        )
        fallback: list[dict] = []
        seen: set[str] = set()
        for channel in fallback_channels:
            code = str((channel.auth_config or {}).get("approval_code") or "").strip()
            if not code or code in seen:
                continue
            seen.add(code)
            try:
                fallback.append(
                    await service.get_approval_definition(
                        workspace_id=scoped_workspace_id,
                        approval_code=code,
                    )
                )
            except Exception:
                continue
        if fallback:
            return fallback
        raise _as_feishu_http_error(exc) from exc


@router.get("/feishu/approvals/{approval_code}", response_model=FeishuApprovalDefinitionResponse)
async def get_feishu_approval(
    approval_code: str,
    request: Request,
    workspace_id: uuid.UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    scoped_workspace_id = await _resolve_publish_workspace_id(db, request, workspace_id)
    from app.application.feishu_approval_service import FeishuApprovalService

    try:
        return await FeishuApprovalService(session=db).get_approval_definition(
            workspace_id=scoped_workspace_id,
            approval_code=approval_code,
        )
    except Exception as exc:
        raise _as_feishu_http_error(exc) from exc


@router.get("/feishu/users", response_model=list[FeishuDirectoryUserResponse])
async def list_feishu_users(
    request: Request,
    workspace_id: uuid.UUID | None = Query(None),
    q: str | None = Query(None),
    page_size: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    scoped_workspace_id = await _resolve_publish_workspace_id(db, request, workspace_id)
    from app.application.feishu_approval_service import FeishuApprovalService

    try:
        return await FeishuApprovalService(session=db).list_users(
            workspace_id=scoped_workspace_id,
            query=q,
            page_size=page_size,
        )
    except Exception as exc:
        raise _as_feishu_http_error(exc) from exc


@router.get("/feishu/departments", response_model=list[FeishuDirectoryDepartmentResponse])
async def list_feishu_departments(
    request: Request,
    workspace_id: uuid.UUID | None = Query(None),
    parent_department_id: str = Query("0"),
    page_size: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    scoped_workspace_id = await _resolve_publish_workspace_id(db, request, workspace_id)
    from app.application.feishu_approval_service import FeishuApprovalService

    try:
        return await FeishuApprovalService(session=db).list_departments(
            workspace_id=scoped_workspace_id,
            parent_department_id=parent_department_id,
            page_size=page_size,
        )
    except Exception as exc:
        raise _as_feishu_http_error(exc) from exc


@router.get("/channels", response_model=list[PublishChannelResponse])
async def list_publish_channels(
    request: Request,
    workspace_id: uuid.UUID | None = Query(None),
    role: str | None = Query(None),
    adapter_type: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    workspace_id = await _resolve_publish_workspace_id(db, request, workspace_id)
    svc = PublishingService(db)
    channels = await svc.list_channels(workspace_id, role=role, adapter_type=adapter_type)
    return [_channel_response(channel) for channel in channels]


@router.post("/channels", response_model=PublishChannelResponse, status_code=201)
async def create_publish_channel(
    data: PublishChannelCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    workspace_id = await _resolve_publish_workspace_id(db, request, data.workspace_id)
    svc = PublishingService(db)
    channel = await svc.create_channel(data.model_copy(update={"workspace_id": workspace_id}))
    await db.commit()
    await db.refresh(channel)
    return _channel_response(channel)


@router.patch("/channels/{channel_id}", response_model=PublishChannelResponse)
async def update_publish_channel(
    channel_id: uuid.UUID,
    data: PublishChannelUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    svc = PublishingService(db)
    await _ensure_channel_access(svc, db, request, channel_id)
    channel = await svc.update_channel(channel_id, data)
    await db.commit()
    await db.refresh(channel)
    return _channel_response(channel)


@router.post("/channels/{channel_id}/check", response_model=PublishChannelHealthResponse)
async def check_publish_channel(
    channel_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    svc = PublishingService(db)
    await _ensure_channel_access(svc, db, request, channel_id)
    health = await svc.check_channel_health(channel_id)
    await db.commit()
    return public_channel_health(health)


@router.delete("/channels/{channel_id}", status_code=204)
async def delete_publish_channel(
    channel_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    svc = PublishingService(db)
    await _ensure_channel_access(svc, db, request, channel_id)
    await svc.delete_channel(channel_id)
    await db.commit()


async def _dam_script_projection(
    db: AsyncSession,
    *,
    job,
    workspace: Workspace,
) -> DamScriptSubmissionProjection:
    snapshot = dict(job.payload_snapshot or {})
    if (
        snapshot.get("review_mode") != "dam_real"
        or not _is_script_content_type(snapshot.get("content_type"))
        or job.approval_status != "confirmed"
        or not job.snapshot_hash
        or not job.confirmed_at
    ):
        raise HTTPException(status_code=404, detail="Confirmed script submission not found")
    availability = "available"
    submission = snapshot.get("dam_submission")
    payload_value = submission.get("payload") if isinstance(submission, dict) else {}
    payload = payload_value if isinstance(payload_value, dict) else {}
    for ref in payload.get("asset_refs") or []:
        if not isinstance(ref, dict) or ref.get("ref_type") != "dam_media":
            continue
        asset = (
            await db.execute(
                select(Asset).options(noload(Asset.slices)).where(
                    Asset.scope_type == "workspace",
                    Asset.scope_id == job.workspace_id,
                    Asset.source_domain == "dam",
                    Asset.source_resource_id == str(ref.get("ref_id") or ""),
                )
            )
        ).scalar_one_or_none()
        source = (asset.metadata_json or {}).get("source") if asset else None
        if not isinstance(source, dict) or source.get("availability") != "available":
            availability = "unavailable"
            break
    return DamScriptSubmissionProjection(
        publishing_job_id=job.id,
        workspace_id=workspace.dam_workspace_id,
        creation_id=job.creation_id,
        content_type="script",
        title=str(snapshot.get("title") or "(untitled)"),
        approval_status="confirmed",
        snapshot_hash=job.snapshot_hash,
        confirmed_at=job.confirmed_at,
        source_availability=availability,
        updated_at=job.updated_at,
    )


def _verify_dam_service_get(request: Request):
    return DamHmacSigner.inbound_from_settings().verify(
        headers=request.headers,
        method=request.method,
        path=request.url.path,
        query_items=list(request.query_params.multi_items()),
        raw_body=b"",
    )


@router.get(
    "/jobs",
    response_model=PaginatedResponse[PublishJobResponse]
    | DamListResponse[DamScriptSubmissionProjection],
)
async def list_publish_jobs(
    request: Request,
    pagination: PaginationDep,
    workspace_id: uuid.UUID | None = Query(None),
    status_bucket: str | None = Query(None),
    q: str | None = Query(None),
    source_platform_id: str | None = Query(None),
    platform: str | None = Query(None),
    content_type: str | None = Query(None),
    approval_status: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    if request.headers.get("X-Service-Id") == "dam":
        verified = _verify_dam_service_get(request)
        if workspace_id is None or content_type != "script" or approval_status != "confirmed":
            raise HTTPException(
                status_code=422,
                detail="workspace_id, content_type=script and approval_status=confirmed are required",
            )
        workspace = (
            await db.execute(
                select(Workspace)
                .options(noload(Workspace.offers))
                .where(Workspace.dam_workspace_id == workspace_id)
            )
        ).scalar_one_or_none()
        if (
            workspace is None
            or not workspace.is_active
            or not workspace.dam_binding_enabled
            or workspace.dam_binding_verified_at is None
        ):
            raise HTTPException(status_code=403, detail="DAM Workspace binding is unavailable")
        rows = (
            await db.execute(
                select(PublishingJob)
                .where(
                    PublishingJob.workspace_id == workspace.id,
                    PublishingJob.approval_status == "confirmed",
                )
                .order_by(PublishingJob.updated_at.desc())
            )
        ).scalars().all()
        if q:
            needle = q.casefold()
            rows = [
                job
                for job in rows
                if needle in str((job.payload_snapshot or {}).get("title") or "").casefold()
            ]
        eligible = [
            job
            for job in rows
            if (job.payload_snapshot or {}).get("review_mode") == "dam_real"
            and _is_script_content_type((job.payload_snapshot or {}).get("content_type"))
        ]
        total = len(eligible)
        selected = eligible[(pagination["page"] - 1) * pagination["page_size"] : pagination["page"] * pagination["page_size"]]
        return DamListResponse[DamScriptSubmissionProjection](
            data=[
                await _dam_script_projection(db, job=job, workspace=workspace)
                for job in selected
            ],
            total=total,
            page=pagination["page"],
            page_size=pagination["page_size"],
            meta=DamResponseMeta(
                request_id=uuid.uuid4(),
                correlation_id=verified.correlation_id,
                contract_version="dam-content.v1",
            ),
        )
    workspace_id = await _resolve_publish_workspace_id(db, request, workspace_id)
    svc = PublishingService(db)
    items, total = await svc.list_jobs(
        workspace_id,
        status_bucket=status_bucket,
        q=q,
        source_platform_id=source_platform_id,
        platform=platform,
        content_type=content_type,
        page=pagination["page"],
        page_size=pagination["page_size"],
    )
    return PaginatedResponse(items=items, total=total, **pagination)


@router.post("/jobs", response_model=PublishJobResponse, status_code=201)
async def create_publish_job(
    data: PublishJobCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    workspace_id = await _resolve_publish_workspace_id(db, request, data.workspace_id)
    svc = PublishingService(db)
    job = await svc.create_job(data.model_copy(update={"workspace_id": workspace_id}))
    await db.commit()
    await db.refresh(job)
    return job


@router.get("/dam-integration-status", response_model=DamIntegrationStatusResponse)
async def get_dam_integration_status(
    request: Request,
    workspace_id: uuid.UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    local_workspace_id = await _resolve_publish_workspace_id(db, request, workspace_id)
    user = await get_request_user(db, request)
    if user is None:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    mode = settings.DAM_INTEGRATION_MODE.strip().lower()
    if mode == "compat":
        return DamIntegrationStatusResponse(
            mode="compat",
            ready=True,
            review_submission_enabled=True,
            media_reference_enabled=False,
            finished_video_enabled=False,
            status_message="当前使用兼容审核流程",
        )
    if mode != "real":
        raise HTTPException(status_code=503, detail="DAM integration mode is invalid")
    try:
        require_real_mode_configuration()
        await dam_binding_resolver.resolve(
            db,
            local_user_id=user.id,
            local_workspace_id=local_workspace_id,
        )
    except AppError:
        return DamIntegrationStatusResponse(
            mode="real",
            ready=False,
            review_submission_enabled=False,
            media_reference_enabled=False,
            finished_video_enabled=False,
            status_message="跨域能力前置条件尚未就绪",
        )
    return DamIntegrationStatusResponse(
        mode="real",
        ready=True,
        review_submission_enabled=True,
        media_reference_enabled=True,
        finished_video_enabled=True,
        status_message="跨域能力已就绪",
    )


@router.get(
    "/finished-videos",
    response_model=DamListResponse[DamFinishedVideoProjection],
)
async def list_dam_finished_videos(
    request: Request,
    workspace_id: uuid.UUID | None = Query(None),
    q: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    local_workspace_id = await _resolve_publish_workspace_id(db, request, workspace_id)
    user = await get_request_user(db, request)
    if user is None:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    return await PublishingService(db).list_dam_finished_videos(
        local_user_id=user.id,
        local_workspace_id=local_workspace_id,
        q=q,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/finished-videos/{video_id}",
    response_model=DamSingleResponse[DamFinishedVideoProjection],
)
async def get_dam_finished_video(
    video_id: uuid.UUID,
    request: Request,
    workspace_id: uuid.UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    local_workspace_id = await _resolve_publish_workspace_id(db, request, workspace_id)
    user = await get_request_user(db, request)
    if user is None:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    video = await PublishingService(db).get_dam_finished_video(
        local_user_id=user.id,
        local_workspace_id=local_workspace_id,
        video_id=video_id,
    )
    return DamSingleResponse[DamFinishedVideoProjection](
        data=video,
        meta=DamResponseMeta(
            request_id=uuid.uuid4(),
            correlation_id=uuid.uuid4(),
            contract_version="dam-content.v1",
        ),
    )


@router.post(
    "/jobs/from-dam-finished-video",
    response_model=PublishJobResponse,
    status_code=201,
)
async def create_publish_job_from_dam_finished_video(
    data: DamFinishedVideoJobCreate,
    request: Request,
    workspace_id: uuid.UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    local_workspace_id = await _resolve_publish_workspace_id(db, request, workspace_id)
    user = await get_request_user(db, request)
    if user is None:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    job = await PublishingService(db).create_job_from_dam_finished_video(
        local_user_id=user.id,
        local_workspace_id=local_workspace_id,
        video_id=data.video_id,
    )
    await db.commit()
    await db.refresh(job)
    return job


@router.get(
    "/jobs/{job_id}",
    response_model=PublishJobResponse | DamSingleResponse[DamScriptSubmissionProjection],
)
async def get_publish_job(job_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db)):
    svc = PublishingService(db)
    if request.headers.get("X-Service-Id") == "dam":
        verified = _verify_dam_service_get(request)
        job = await svc.get_job(job_id)
        workspace = (
            await db.execute(
                select(Workspace)
                .options(noload(Workspace.offers))
                .where(Workspace.id == job.workspace_id)
            )
        ).scalar_one_or_none()
        if (
            workspace is None
            or workspace.dam_workspace_id is None
            or not workspace.is_active
            or not workspace.dam_binding_enabled
            or workspace.dam_binding_verified_at is None
        ):
            raise HTTPException(status_code=403, detail="DAM Workspace binding is unavailable")
        return DamSingleResponse[DamScriptSubmissionProjection](
            data=await _dam_script_projection(db, job=job, workspace=workspace),
            meta=DamResponseMeta(
                request_id=uuid.uuid4(),
                correlation_id=verified.correlation_id,
                contract_version="dam-content.v1",
            ),
        )
    return await _ensure_job_access(svc, db, request, job_id)


@router.post("/jobs/{job_id}/dam-review", status_code=410, deprecated=True)
async def submit_publish_job_dam_review(
    job_id: uuid.UUID,
    data: DamReviewSubmitRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    svc = PublishingService(db)
    await _ensure_job_access(svc, db, request, job_id)
    raise HTTPException(
        status_code=410,
        detail=(
            "Synchronous DAM submission was removed. "
            "Submit the review list so Content can freeze a PublishingJob and queue TaskRun delivery."
        ),
    )


@router.post("/callback", response_model=DamReviewCallbackResponse)
async def receive_publish_callback(
    data: DamReviewCallbackRequest,
    request: Request,
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
):
    if not idempotency_key or len(idempotency_key) > 160:
        raise HTTPException(status_code=400, detail="Idempotency-Key is required and must be at most 160 chars")
    verified = DamHmacSigner.inbound_from_settings().verify(
        headers=request.headers,
        method=request.method,
        path=request.url.path,
        query_items=list(request.query_params.multi_items()),
        raw_body=await request.body(),
    )
    receipts = DamInboundReceiptService()
    await receipts.reserve_nonce(db, verified=verified)

    workspace = (
        await db.execute(
            select(Workspace)
            .options(noload(Workspace.offers))
            .where(Workspace.dam_workspace_id == data.workspace_id)
        )
    ).scalar_one_or_none()
    if (
        workspace is None
        or not workspace.is_active
        or not workspace.dam_binding_enabled
        or workspace.dam_binding_verified_at is None
    ):
        raise HTTPException(status_code=403, detail="DAM Workspace binding is unavailable")

    receipt, duplicate = await receipts.reserve_event(
        db,
        verified=verified,
        event_id=data.event_id,
        dam_workspace_id=data.workspace_id,
    )
    if duplicate:
        if not isinstance(receipt.safe_response_json, dict):
            raise HTTPException(status_code=409, detail="Callback event is still being processed")
        response = DamReviewCallbackResponse.model_validate(receipt.safe_response_json)
        await db.commit()
        return response.model_copy(
            update={
                "data": response.data.model_copy(update={"duplicate": True}),
            }
        )

    svc = PublishingService(db)
    job, result = await svc.apply_dam_review_callback(data)
    if job.workspace_id != workspace.id:
        raise HTTPException(status_code=403, detail="Publishing job does not belong to the bound Workspace")
    response = DamReviewCallbackResponse(
        data=DamReviewCallbackData(
            status=result,
            event_id=data.event_id,
            publishing_job_id=job.id,
            approval_status=job.approval_status,
            duplicate=False,
        ),
        meta=DamReviewCallbackMeta(
            request_id=uuid.uuid4(),
            correlation_id=verified.correlation_id,
            contract_version="dam-content.v1",
        ),
    )
    await receipts.store_safe_response(
        db,
        receipt=receipt,
        status_code=200,
        response_json=response.model_dump(mode="json"),
    )
    await db.commit()
    return response


@router.put("/jobs/{job_id}/metrics", status_code=410, deprecated=True)
async def update_publish_job_metrics(
    job_id: uuid.UUID,
    data: PublishJobMetricsUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    raise HTTPException(
        status_code=410,
        detail="PUT /api/v1/publish/jobs/{id}/metrics is deprecated. Use PATCH /api/v1/publishing-jobs/{id}/metrics.",
    )


@publishing_jobs_router.patch("/{job_id}/metrics", response_model=PublishJobResponse)
async def patch_publishing_job_metrics(
    job_id: uuid.UUID,
    data: PublishJobMetricsUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    svc = PublishingService(db)
    await _ensure_job_access(svc, db, request, job_id)
    actor = await get_request_user(db, request)
    if actor is None:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    job = await svc.update_job_metrics(job_id, data, actor_user_id=actor.id)
    await db.commit()
    await db.refresh(job)
    return job


@publishing_jobs_router.post("/{job_id}/confirm-sent", response_model=PublishJobResponse)
async def confirm_publishing_job_sent(
    job_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    svc = PublishingService(db)
    await _ensure_job_access(svc, db, request, job_id)
    actor = await get_request_user(db, request)
    if actor is None:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    job = await svc.confirm_user_sent(job_id, actor_user_id=actor.id)
    await db.commit()
    await db.refresh(job)
    return job


@publishing_jobs_router.get("", response_model=DamListResponse[DamScriptSubmissionProjection])
async def list_publishing_jobs_for_dam(
    workspace_id: uuid.UUID = Query(..., description="Workspace ID filter"),
    status: str | None = Query(None, pattern="^(confirmed|pending|rejected)$"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    request: Request = None,
    db: AsyncSession = Depends(get_db),
):
    """
    C-03: DAM 查询 Content 脚本列表（服务鉴权）

    22 号契约 C-03 接口实现
    """
    require_real_mode_configuration()

    verified = await DamInboundReceiptService.verify_and_record(
        db=db,
        request=request,
        expected_service_id="dam",
    )

    query = select(PublishingJob).where(
        PublishingJob.workspace_id == workspace_id,
        PublishingJob.approval_status == "confirmed",
    )

    # ``created_at`` alone is not a total order: jobs created within the same
    # batch share a timestamp, and Postgres is then free to return tied rows in
    # any physical order -- so the same page-2 URL could yield different rows on
    # successive calls (observed: 6 identical requests returned 2 distinct rows).
    # ``id`` is the tiebreaker that makes OFFSET/LIMIT paging deterministic.
    query = query.order_by(PublishingJob.created_at.desc(), PublishingJob.id.desc())

    count_query = select(PublishingJob).where(
        PublishingJob.workspace_id == workspace_id,
        PublishingJob.approval_status == "confirmed",
    )
    total = len((await db.execute(count_query)).scalars().all())

    query = query.limit(limit).offset(offset)
    jobs = (await db.execute(query)).scalars().all()

    items = []
    for job in jobs:
        items.append(
            DamScriptSubmissionProjection(
                publishing_job_id=job.id,
                workspace_id=job.workspace_id,
                creation_id=job.creation_id,
                content_type="script",
                title=job.payload_snapshot.get("title", "Untitled"),
                approval_status="confirmed",
                snapshot_hash=job.snapshot_hash or "",
                confirmed_at=job.approved_at or job.created_at,
                source_availability="available",
                updated_at=job.updated_at,
            )
        )

    page = (offset // limit) + 1 if limit > 0 else 1

    return DamListResponse(
        data=items,
        total=total,
        page=page,
        page_size=limit,
        meta=DamResponseMeta(
            request_id=uuid.uuid4(),
            correlation_id=verified.correlation_id,
            contract_version="dam-content.v1",
        ),
    )


@publishing_jobs_router.get("/{job_id}", response_model=DamSingleResponse[DamScriptSubmissionProjection])
async def get_publishing_job_for_dam(
    job_id: uuid.UUID,
    request: Request = None,
    db: AsyncSession = Depends(get_db),
):
    """
    C-04: DAM 查询 Content 脚本详情（服务鉴权）

    22 号契约 C-04 接口实现
    """
    require_real_mode_configuration()

    verified = await DamInboundReceiptService.verify_and_record(
        db=db,
        request=request,
        expected_service_id="dam",
    )

    job = await db.get(PublishingJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Publishing job not found")

    if job.approval_status != "confirmed":
        raise HTTPException(status_code=404, detail="Only confirmed jobs are visible to DAM")

    projection = DamScriptSubmissionProjection(
        publishing_job_id=job.id,
        workspace_id=job.workspace_id,
        creation_id=job.creation_id,
        content_type="script",
        title=job.payload_snapshot.get("title", "Untitled"),
        approval_status="confirmed",
        snapshot_hash=job.snapshot_hash or "",
        confirmed_at=job.approved_at or job.created_at,
        source_availability="available",
        updated_at=job.updated_at,
    )

    return DamSingleResponse(
        data=projection,
        meta=DamResponseMeta(
            request_id=uuid.uuid4(),
            correlation_id=verified.correlation_id,
            contract_version="dam-content.v1",
        ),
    )


@router.delete("/jobs/{job_id}", status_code=204)
async def delete_publish_job(job_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db)):
    svc = PublishingService(db)
    await _ensure_job_access(svc, db, request, job_id)
    await svc.delete_job(job_id)
    await db.commit()


@router.post("/jobs/{job_id}/confirm", response_model=PublishJobResponse)
async def confirm_publish_job(
    job_id: uuid.UUID,
    request: Request,
    _body: PublishActionRequest | None = None,
    db: AsyncSession = Depends(get_db),
):
    svc = PublishingService(db)
    await _ensure_job_access(svc, db, request, job_id)
    job = await svc.confirm_job(job_id)
    await db.commit()
    await db.refresh(job)
    return job


@router.post("/jobs/{job_id}/reject", response_model=PublishJobResponse)
async def reject_publish_job(
    job_id: uuid.UUID,
    request: Request,
    _body: PublishActionRequest | None = None,
    db: AsyncSession = Depends(get_db),
):
    svc = PublishingService(db)
    await _ensure_job_access(svc, db, request, job_id)
    job = await svc.reject_job(job_id)
    await db.commit()
    await db.refresh(job)
    return job


@router.post("/jobs/{job_id}/retry", response_model=PublishJobResponse)
async def retry_publish_job(
    job_id: uuid.UUID,
    request: Request,
    _body: PublishActionRequest | None = None,
    db: AsyncSession = Depends(get_db),
):
    svc = PublishingService(db)
    await _ensure_job_access(svc, db, request, job_id)
    job = await svc.retry_job(job_id)
    await db.commit()
    await db.refresh(job)
    return job
