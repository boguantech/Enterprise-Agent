"""
审核任务路由（跨域统一审核）。
旧: proposals/views.py ProposalReviewView + scripts/views.py ScriptReviewView
新: /api/v1/dam/review-tasks/*

关键架构变化:
- 旧项目中 proposal/script 主 CRUD 在同一个 Django 项目内，审核也在同一服务
- 新架构中 proposal/script 主数据归 Content 域，DAM 只做审核记录和结论
- Content 调用 POST /review-tasks 创建待审核任务
- DAM Admin 在审核工作台处理后，DAM 通过 content_gateway 回写结论
"""
import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select, and_, func
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from dependencies.auth import CurrentUser
from dependencies.permissions import can_review, get_dam_role
from dependencies.service_auth import verify_content_hmac, require_content_hmac_actor, require_content_hmac_actor_body, authorize_signed_actor, store_safe_response
from integrations.oss_client import get_download_url
from integrations.content_gateway import content_gateway
from models.review_task import DamProposal, ReviewTask
from models.integration_outbox import IntegrationOutbox
from models.script import Script
from models.finished_video import FinishedVideo
from models.user import WorkspaceMember
from services.business_projection import actor_display_names
from schemas.common import ok, paginated
from integrations.contract import contract_ok, contract_page
from schemas.review_task import (
    ReviewTaskCreateRequest,
    ReviewTaskResponse,
    ReviewTaskReviewRequest,
)

router = APIRouter(prefix="/review-tasks", tags=["review-tasks"])


def _contract_projection(task: ReviewTask, names: dict | None = None) -> dict:
    return {
        "review_task_id": task.id,
        "workspace_id": task.workspace_id,
        "target_id": task.target_id,
        "source_submission_id": task.source_submission_id,
        "target_type": task.target_type,
        "source_domain": task.source_domain,
        "display_title": task.display_title,
        "display_summary": task.display_summary,
        "status": task.status,
        # A DAM-local review task has no Content submission, so it has no
        # submission schema. Defaulting the empty value to
        # "content-submission.v1" made the projection advertise a Content
        # snapshot that does not exist.
        "snapshot_schema_version": (
            task.snapshot_schema_version
            or ("content-submission.v1" if task.source_domain == "content" else None)
        ),
        "snapshot_hash": task.snapshot_hash,
        "snapshot_json": task.snapshot_json or {},
        "attachment_refs": task.attachment_refs or [],
        "task_version": task.task_version or 1,
        "resource_version": task.resource_version or 1,
        "review_comment": task.review_comment or None,
        "reject_reason": task.reject_reason or None,
        "reviewer": {"reviewer_id": task.reviewer_id} if task.reviewer_id else None,
        "reviewed_at": task.reviewed_at,
        "created_at": task.created_at,
        "updated_at": task.updated_at,
        "submitted_by_name": (names or {}).get(task.created_by or task.origin_actor_id),
        "reviewer_name": (names or {}).get(task.reviewer_id),
        "source_script_submission_id": task.source_submission_id if task.target_type == "finished_video" else None,
    }


@router.post(
    "",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_content_hmac_actor_body("dam_downloader"))],
)
async def create_review_task(
    workspace_id: uuid.UUID,
    body: ReviewTaskCreateRequest,
    request: Request,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """
    Content 域发布 proposal/script 后调用此接口，创建待审核任务。
    旧: Content 和 DAM 在同一进程，通过内部函数调用
    新: Content 通过 HTTP POST 调用此接口
    注: 同一 target_type + target_id 不能同时存在多个 pending_review 任务
    """
    if getattr(request.state, "replay_response", None) is not None:
        from fastapi.responses import JSONResponse
        return JSONResponse(
            status_code=getattr(request.state, "replay_status", 200),
            content=jsonable_encoder(request.state.replay_response),
        )
    snapshot_hash = body.snapshot_hash or str((body.snapshot or {}).get("hash") or "")
    existing_same = await db.execute(
        select(ReviewTask).where(
            ReviewTask.workspace_id == workspace_id,
            ReviewTask.source_submission_id == body.source_submission_id,
            ReviewTask.snapshot_hash == snapshot_hash,
        )
    )
    same_task = existing_same.scalars().first()
    if same_task is not None:
        from fastapi.responses import JSONResponse
        return JSONResponse(
            status_code=200,
            content=jsonable_encoder(contract_ok(_contract_projection(same_task), correlation_id=body.correlation_id)),
        )

    conflict = await db.execute(
        select(ReviewTask).where(
            ReviewTask.workspace_id == workspace_id,
            ReviewTask.source_submission_id == body.source_submission_id,
            ReviewTask.snapshot_hash != snapshot_hash,
        )
    )
    if conflict.scalars().first() is not None:
        raise HTTPException(status_code=409, detail="SNAPSHOT_HASH_CONFLICT")

    # 检查是否已存在活跃待审核任务
    existing = await db.execute(
        select(ReviewTask).where(
            ReviewTask.workspace_id == workspace_id,
            ReviewTask.target_type == body.target_type,
            ReviewTask.target_id == body.target_id,
            ReviewTask.status == "pending_review",
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Active review task already exists for this target")

    actor_id = current_user.id if hasattr(current_user, "id") else None
    if body.actor and body.actor.get("actor_id"):
        try:
            actor_id = uuid.UUID(str(body.actor["actor_id"]))
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="Invalid actor identity") from exc
    actor_workspace = str((body.actor or {}).get("workspace_id") or workspace_id)
    if actor_workspace != str(workspace_id):
        raise HTTPException(status_code=403, detail="Actor workspace mismatch")
    try:
        actor_uuid = uuid.UUID(str(actor_id)) if actor_id else None
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Invalid actor identity") from exc
    if actor_uuid is None:
        raise HTTPException(status_code=403, detail="ACTOR_NOT_AUTHORIZED")
    await authorize_signed_actor(
        db, workspace_id=workspace_id, actor_id=actor_uuid, min_role="dam_downloader"
    )
    actor_id = actor_uuid
    task = ReviewTask(
        workspace_id=workspace_id,
        target_type=body.target_type,
        target_id=body.target_id,
        source_submission_id=body.source_submission_id or body.target_id,
        snapshot_hash=snapshot_hash,
        source_domain=body.source_domain or "content",
        display_title=body.display_title or "",
        display_summary=body.display_summary or "",
        status="pending_review",
        # Content Actor UUIDs are authoritative in Content IAM and are not
        # local DAM users; retain them in the unconstrained audit fields.
        created_by=actor_id if (body.source_domain or "content") == "dam" else None,
        snapshot_schema_version=str((body.snapshot or {}).get("schema_version") or ""),
        snapshot_json=(body.snapshot or {}).get("payload") or {},
        attachment_refs=((body.snapshot or {}).get("payload") or {}).get("asset_refs") or [],
        source_service_id="content",
        origin_actor_id=actor_id,
        origin_actor_role_snapshot=str((body.actor or {}).get("role_snapshot") or ""),
        correlation_id=body.correlation_id,
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    response = contract_ok(_contract_projection(task), correlation_id=body.correlation_id)
    store_safe_response(request, status_code=201, response=response)
    return response


@router.get(
    "",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_downloader"))],
)
async def list_review_tasks(
    workspace_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    review_status: str | None = Query(None),
    target_type: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """
    审核工作台列表。
    旧: 旧项目分散在 proposals/views.py + scripts/views.py 的各自列表
    新: 统一审核任务列表，可按 target_type / status 筛选
    权限: dam_operator / dam_admin 可查看待审核列表
    """
    conditions = [ReviewTask.workspace_id == workspace_id]
    if review_status:
        conditions.append(ReviewTask.status == review_status)
    if target_type:
        conditions.append(ReviewTask.target_type == target_type)

    total_result = await db.execute(
        select(func.count()).select_from(ReviewTask).where(and_(*conditions))
    )
    total = total_result.scalar_one()

    result = await db.execute(
        select(ReviewTask)
        .where(and_(*conditions))
        .order_by(ReviewTask.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = result.scalars().all()
    names = await actor_display_names(db, [actor for t in items for actor in (t.created_by, t.origin_actor_id, t.reviewer_id)])
    return contract_page(
        [_contract_projection(t, names) for t in items],
        total,
        page,
        page_size,
        correlation_id=None,
    )


@router.get(
    "/{task_id}",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_downloader"))],
)
async def get_review_task(
    workspace_id: uuid.UUID,
    task_id: uuid.UUID,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """审核任务详情。"""
    result = await db.execute(
        select(ReviewTask).where(
            ReviewTask.id == task_id,
            ReviewTask.workspace_id == workspace_id,
        )
    )
    task = result.scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="Review task not found")
    names = await actor_display_names(db, [task.created_by, task.origin_actor_id, task.reviewer_id])
    projection = _contract_projection(task, names)
    if task.source_domain == "dam" and task.target_type in {"script", "proposal"}:
        model = Script if task.target_type == "script" else DamProposal
        source = (await db.execute(select(model).where(model.id == task.target_id, model.workspace_id == workspace_id))).scalar_one_or_none()
        if source is None:
            raise HTTPException(status_code=404, detail="Review source not found")
        projection["body"] = source.content if task.target_type == "script" else source.summary
    return contract_ok(projection, correlation_id=getattr(request, "state", None) and getattr(request.state, "correlation_id", None))


def emits_content_review_callback(task: object) -> bool:
    """Does approving/rejecting this task emit the C-01 ``review.callback``?

    Only a Content-submitted *script or proposal* is acknowledged through the
    C-01 callback. ``source_domain`` records which domain owns the source
    submission — migration ``009_scope_review_identity_uniqueness`` copies it
    onto a finished video's review task as well — so testing it alone would emit
    a script-shaped callback for a video. Content rejects that with
    ``REVIEW_TASK_MISMATCH`` and the outbox event dead-letters, i.e. the reviewer
    sees a failure for an approval that did happen. A Content-sourced finished
    video belongs to the ``video.review_changed`` branch instead.
    """
    return (
        getattr(task, "source_domain", None) == "content"
        and getattr(task, "target_type", None) in {"script", "proposal"}
    )


@router.post(
    "/{task_id}/review",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor_body("dam_operator"))],
)
async def execute_review(
    workspace_id: uuid.UUID,
    task_id: uuid.UUID,
    body: ReviewTaskReviewRequest,
    request: Request,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """
    执行审核（通过/驳回）。
    旧: ProposalReviewView.post() + ScriptReviewView.post()
    新: 统一 POST /api/v1/dam/review-tasks/{id}/review
    权限: dam_operator / dam_admin（proposal/script 审核可执行）

    审核完成后需通过 content_gateway 回写 Content 域主对象状态。
    """
    replay = getattr(request.state, "replay_response", None)
    if replay is not None:
        return replay
    result = await db.execute(
        select(ReviewTask).where(
            ReviewTask.id == task_id,
            ReviewTask.workspace_id == workspace_id,
        ).with_for_update()
    )
    task = result.scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="Review task not found")

    if body.expected_task_version != task.task_version:
        raise HTTPException(status_code=409, detail="REVIEW_VERSION_CONFLICT")
    requested_status = "approved" if body.action == "approve" else "rejected"
    reviewer_id = body.actor_id or current_user.id
    if reviewer_id is None:
        raise HTTPException(status_code=403, detail="REVIEWER_ID_REQUIRED")
    if reviewer_id != current_user.id:
        raise HTTPException(status_code=403, detail="ACTOR_BINDING_MISMATCH")
    membership = await authorize_signed_actor(
        db, workspace_id=workspace_id, actor_id=reviewer_id, min_role="dam_operator"
    )
    if task.status != "pending_review":
        if task.status == requested_status:
            response = contract_ok(_contract_projection(task), correlation_id=task.correlation_id)
            store_safe_response(request, status_code=200, response=response)
            return response
        raise HTTPException(status_code=409, detail=f"Task is not pending review (current: {task.status})")

    task.status = requested_status
    task.review_comment = body.review_comment or ""
    task.reject_reason = body.reject_reason or ""
    task.reviewer_id = reviewer_id
    task.reviewed_at = datetime.now(timezone.utc)
    task.task_version = (task.task_version or 1) + 1
    task.resource_version = (task.resource_version or 1) + 1

    dam_role = membership.dam_role

    if task.target_type == "script":
        script_result = await db.execute(
            select(Script).where(
                Script.id == task.target_id,
                Script.workspace_id == workspace_id,
            )
        )
        script = script_result.scalar_one_or_none()
        if script is not None:
            script.status = "approved" if body.action == "approve" else "rejected"
    elif task.target_type == "proposal":
        from models.review_task import DamProposal
        proposal_result = await db.execute(
            select(DamProposal).where(
                DamProposal.id == task.target_id,
                DamProposal.workspace_id == workspace_id,
            )
        )
        proposal = proposal_result.scalar_one_or_none()
        if proposal is not None:
            proposal.status = requested_status
    elif task.target_type == "finished_video":
        video_result = await db.execute(
            select(FinishedVideo).where(
                FinishedVideo.id == task.target_id,
                FinishedVideo.workspace_id == workspace_id,
            )
        )
        video = video_result.scalar_one_or_none()
        if video is not None:
            video.review_status = "approved" if body.action == "approve" else "rejected"
            video.review_comment = body.review_comment or ""
            video.reject_reason = body.reject_reason or ""
            video.reviewed_by = reviewer_id
            video.reviewed_at = task.reviewed_at
            video.resource_version = (video.resource_version or 1) + 1

    if emits_content_review_callback(task):
        callback_payload = {
            "contract_version": "dam-content.v1",
            "event_id": str(uuid.uuid4()),
            "correlation_id": str(task.correlation_id or uuid.uuid4()),
            "workspace_id": str(workspace_id),
            "review_task_id": str(task.id),
            "source_submission_id": str(task.source_submission_id or task.target_id),
            "snapshot_hash": task.snapshot_hash,
            "approval_status": "approved" if body.action == "approve" else "rejected",
            "task_version": task.task_version,
            "review_comment": task.review_comment or None,
            "reject_reason": task.reject_reason or None,
            "reviewer": {"reviewer_id": str(reviewer_id)},
            "reviewed_at": task.reviewed_at.isoformat() if task.reviewed_at else None,
            "actor": {
                "actor_id": str(reviewer_id),
                "actor_type": "user",
                "origin_domain": "dam",
                "workspace_id": str(workspace_id),
                "role_snapshot": dam_role,
            },
        }
        db.add(
            IntegrationOutbox(
                event_id=uuid.UUID(callback_payload["event_id"]),
                event_type="review.callback",
                workspace_id=workspace_id,
                aggregate_type="review_task",
                aggregate_id=task.id,
                aggregate_version=task.task_version,
                payload_json=callback_payload,
            )
        )
    elif task.target_type == "finished_video":
        event_id = uuid.uuid4()
        occurred_at = task.reviewed_at or datetime.now(timezone.utc)
        db.add(
            IntegrationOutbox(
                event_id=event_id,
                event_type="video.review_changed",
                workspace_id=workspace_id,
                aggregate_type="finished_video",
                aggregate_id=task.target_id,
                aggregate_version=task.resource_version,
                payload_json={
                    "contract_version": "dam-content.v1",
                    "event_id": str(event_id),
                    "correlation_id": str(task.correlation_id or uuid.uuid4()),
                    "event_type": "video.review_changed",
                    "workspace_id": str(workspace_id),
                    "aggregate_type": "finished_video",
                    "aggregate_id": str(task.target_id),
                    "resource_version": task.resource_version,
                    "data": {"review_status": requested_status, "review_task_id": str(task.id)},
                    "occurred_at": occurred_at.isoformat(),
                    "actor": {
                        "actor_id": str(reviewer_id),
                        "actor_type": "user",
                        "origin_domain": "dam",
                        "workspace_id": str(workspace_id),
                        "role_snapshot": dam_role,
                        "origin_actor_id": str(reviewer_id),
                    },
                },
            )
        )
    await db.flush()
    await db.refresh(task)
    response = contract_ok(
        _contract_projection(task),
        correlation_id=getattr(task, "correlation_id", None),
    )
    store_safe_response(request, status_code=200, response=response)
    await db.commit()
    return response


@router.get(
    "/{task_id}/scheme/download",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_downloader"))],
)
async def download_scheme_attachment(
    workspace_id: uuid.UUID,
    task_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """
    获取审核任务方案附件的下载地址（预签名临时 URL）。

    权限: dam_downloader 及以上
    """
    result = await db.execute(
        select(ReviewTask).where(
            ReviewTask.id == task_id,
            ReviewTask.workspace_id == workspace_id,
        )
    )
    task = result.scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=404, detail="Review task not found")

    if not task.scheme_storage_key:
        raise HTTPException(status_code=404, detail="Review task has no scheme attachment")

    filename = task.scheme_filename or task.display_title or "scheme"
    url = get_download_url(task.scheme_storage_key, filename)
    if url is None:
        raise HTTPException(status_code=503, detail="Download not available in current storage mode")

    return ok({"url": url})
