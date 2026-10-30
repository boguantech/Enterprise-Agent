"""
已发布脚本只读路由（DAM 消费 Content 域数据）。
旧: DAM 和 Content 同库直查 Script 表
新: DAM 前端直接调用 Content API，或通过此代理路由

此路由是 DAM 侧的"已发布脚本"入口，转发给 content_gateway。
DAM Editor 查看脚本列表、更新拍摄状态时使用此路由。
"""
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select, and_, func
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from dependencies.auth import CurrentUser
from dependencies.permissions import get_dam_role, is_owner_or_operator_or_admin
from dependencies.service_auth import require_content_hmac_actor, store_safe_response
from integrations.content_gateway import ContentGatewayError, content_gateway
from integrations.oss_client import get_download_url, delete_file
from schemas.common import ok, paginated
from schemas.script import ScriptResponse, ScriptCreateRequest, ScriptPatchRequest, ScriptDownloadResponse
from models.script import Script
from models.review_task import ReviewTask
from models.user import WorkspaceMember

router = APIRouter(prefix="/scripts", tags=["scripts"])


def _build_script_visibility_conditions(current_user: CurrentUser, dam_role: str):
    """
    脚本可见性规则：
    - admin/operator：可看全部脚本
    - editor：可看所有已通过脚本 + 自己的未审核/驳回/归档脚本
    - copywriter/downloader：只能看已通过脚本
    """
    if dam_role in {"dam_admin", "dam_operator"}:
        return None
    if dam_role == "dam_editor":
        return (Script.status == "approved") | (Script.created_by == current_user.id)
    return Script.status == "approved"


def _serialize_local_script(script: Script) -> dict:
    data = ScriptResponse.model_validate(script).model_dump()
    data["has_attachment"] = bool(script.storage_key)
    data["source"] = script.source or "dam_local"

    review_task = getattr(script, "_review_task", None)
    data["review_comment"] = review_task.review_comment if review_task else ""
    data["reject_reason"] = review_task.reject_reason if review_task else ""
    return data


@router.get(
    "/local",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_copywriter"))],
)
async def list_local_scripts(
    workspace_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    q: str | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
    has_attachment: bool | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    member_result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.user_id == current_user.id,
            WorkspaceMember.workspace_id == workspace_id,
        )
    )
    member = member_result.scalar_one_or_none()
    dam_role = get_dam_role(member, current_user.is_super_admin)

    conditions = [Script.workspace_id == workspace_id]
    visibility_condition = _build_script_visibility_conditions(current_user, dam_role)
    if visibility_condition is not None:
        conditions.append(visibility_condition)
    if q:
        conditions.append(
            (Script.title.ilike(f"%{q}%")) | (Script.content.ilike(f"%{q}%"))
        )
    if status_filter:
        conditions.append(Script.status == status_filter)
    if has_attachment is True:
        conditions.append(Script.storage_key != "")
    elif has_attachment is False:
        conditions.append(Script.storage_key == "")

    total_result = await db.execute(
        select(func.count()).select_from(Script).where(and_(*conditions))
    )
    total = total_result.scalar_one()

    result = await db.execute(
        select(Script)
        .where(and_(*conditions))
        .order_by(Script.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = result.scalars().all()

    if items:
        review_result = await db.execute(
            select(ReviewTask).where(
                ReviewTask.workspace_id == workspace_id,
                ReviewTask.target_type == "script",
                ReviewTask.target_id.in_([item.id for item in items]),
            )
        )
        review_map = {task.target_id: task for task in review_result.scalars().all()}
        for item in items:
            item._review_task = review_map.get(item.id)

    return paginated([_serialize_local_script(item) for item in items], total, page, page_size)


@router.post(
    "/local",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_content_hmac_actor("dam_editor"))],
)
async def create_local_script(
    request: Request,
    workspace_id: uuid.UUID,
    body: ScriptCreateRequest,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    replay = getattr(request.state, "replay_response", None)
    if replay is not None:
        return replay
    script = Script(
        workspace_id=workspace_id,
        title=body.title,
        content=body.content,
        status="pending_review",
        source="dam_local",
        created_by=current_user.id,
    )
    db.add(script)
    await db.flush()

    review_task = ReviewTask(
        workspace_id=workspace_id,
        target_type="script",
        target_id=script.id,
        source_domain="dam",
        display_title=script.title,
        display_summary=script.content[:500] if script.content else "",
        status="pending_review",
        created_by=current_user.id,
    )
    db.add(review_task)

    await db.flush()
    await db.refresh(script)
    response = ok(_serialize_local_script(script))
    store_safe_response(request, status_code=201, response=response)
    await db.commit()
    return response


@router.get(
    "/local/{script_id}",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_copywriter"))],
)
async def get_local_script(
    workspace_id: uuid.UUID,
    script_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    member_result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.user_id == current_user.id,
            WorkspaceMember.workspace_id == workspace_id,
        )
    )
    member = member_result.scalar_one_or_none()
    dam_role = get_dam_role(member, current_user.is_super_admin)

    result = await db.execute(
        select(Script).where(
            Script.id == script_id,
            Script.workspace_id == workspace_id,
        )
    )
    script = result.scalar_one_or_none()
    if script is None:
        raise HTTPException(status_code=404, detail="Script not found")

    visibility_condition = _build_script_visibility_conditions(current_user, dam_role)
    if visibility_condition is not None and script.status != "approved" and script.created_by != current_user.id:
        raise HTTPException(status_code=404, detail="Script not found")
    script._review_task = (await db.execute(select(ReviewTask).where(
        ReviewTask.workspace_id == workspace_id, ReviewTask.target_type == "script",
        ReviewTask.target_id == script.id,
    ).order_by(ReviewTask.updated_at.desc()))).scalars().first()
    return ok(_serialize_local_script(script))


@router.patch(
    "/local/{script_id}",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_editor"))],
)
async def patch_local_script(
    request: Request,
    workspace_id: uuid.UUID,
    script_id: uuid.UUID,
    body: ScriptPatchRequest,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    replay = getattr(request.state, "replay_response", None)
    if replay is not None:
        return replay
    result = await db.execute(
        select(Script).where(
            Script.id == script_id,
            Script.workspace_id == workspace_id,
        )
    )
    script = result.scalar_one_or_none()
    if script is None:
        raise HTTPException(status_code=404, detail="Script not found")

    member_result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.user_id == current_user.id,
            WorkspaceMember.workspace_id == workspace_id,
        )
    )
    member = member_result.scalar_one_or_none()
    dam_role = get_dam_role(member, current_user.is_super_admin)
    if not is_owner_or_operator_or_admin(script.created_by, current_user.id, dam_role):
        raise HTTPException(status_code=403, detail="No permission to modify this script")

    if body.status is not None:
        raise HTTPException(status_code=422, detail="Script review status is controlled by ReviewTask")

    task = (
        await db.execute(
            select(ReviewTask)
            .where(
                ReviewTask.workspace_id == workspace_id,
                ReviewTask.target_type == "script",
                ReviewTask.target_id == script.id,
                ReviewTask.source_domain == "dam",
            )
            .order_by(ReviewTask.updated_at.desc())
            .with_for_update()
        )
    ).scalars().first()
    if task is None:
        task = ReviewTask(
            workspace_id=workspace_id,
            target_type="script",
            target_id=script.id,
            source_domain="dam",
            display_title=script.title,
            display_summary=script.content[:500] if script.content else "",
            status="pending_review",
            created_by=script.created_by,
        )
        db.add(task)
    if body.title is not None or body.content is not None:
        if body.title is not None:
            script.title = body.title
        if body.content is not None:
            script.content = body.content
        script.status = "pending_review"
        task.status = "pending_review"
        task.display_title = script.title
        task.display_summary = script.content[:500] if script.content else ""
        task.task_version = (task.task_version or 1) + 1
        task.resource_version = (task.resource_version or 1) + 1
        task.review_comment = ""
        task.reject_reason = ""
        task.reviewer_id = None
        task.reviewed_at = None

    await db.flush()
    await db.refresh(script)
    response = ok(_serialize_local_script(script))
    store_safe_response(request, status_code=200, response=response)
    await db.commit()
    return response


@router.delete(
    "/local/{script_id}",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_content_hmac_actor("dam_editor"))],
)
async def delete_local_script(
    request: Request,
    workspace_id: uuid.UUID,
    script_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    replay = getattr(request.state, "replay_response", None)
    if replay is not None:
        return replay
    result = await db.execute(
        select(Script).where(
            Script.id == script_id,
            Script.workspace_id == workspace_id,
        )
    )
    script = result.scalar_one_or_none()
    if script is None:
        raise HTTPException(status_code=404, detail="Script not found")

    member_result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.user_id == current_user.id,
            WorkspaceMember.workspace_id == workspace_id,
        )
    )
    member = member_result.scalar_one_or_none()
    dam_role = get_dam_role(member, current_user.is_super_admin)
    if not is_owner_or_operator_or_admin(script.created_by, current_user.id, dam_role):
        raise HTTPException(status_code=403, detail="No permission to delete this script")

    if script.storage_key:
        delete_file(script.storage_key)

    await db.delete(script)
    response = ok({"deleted": True, "script_id": str(script_id)})
    store_safe_response(request, status_code=200, response=response)
    await db.commit()
    return response


@router.get(
    "/local/{script_id}/download",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_downloader"))],
)
async def download_local_script_attachment(
    workspace_id: uuid.UUID,
    script_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    member_result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.user_id == current_user.id,
            WorkspaceMember.workspace_id == workspace_id,
        )
    )
    member = member_result.scalar_one_or_none()
    dam_role = get_dam_role(member, current_user.is_super_admin)

    result = await db.execute(
        select(Script).where(
            Script.id == script_id,
            Script.workspace_id == workspace_id,
        )
    )
    script = result.scalar_one_or_none()
    if script is None:
        raise HTTPException(status_code=404, detail="Script not found")

    if dam_role not in {"dam_admin", "dam_operator"}:
        if dam_role == "dam_editor":
            if script.status != "approved" and script.created_by != current_user.id:
                raise HTTPException(status_code=404, detail="Script not found")
        else:
            if script.status != "approved":
                raise HTTPException(status_code=404, detail="Script not found")

    if not script.storage_key:
        raise HTTPException(status_code=404, detail="Script has no attachment")

    filename = script.original_filename or script.title or "script"
    url = get_download_url(script.storage_key, filename)
    if url is None:
        raise HTTPException(status_code=503, detail="Download not available in current storage mode")
    return ok(ScriptDownloadResponse(url=url).model_dump())


@router.get(
    "",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_copywriter"))],
)
async def list_published_scripts(
    workspace_id: uuid.UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """
    获取 Content 域已发布脚本列表（只读）。
    旧: GET /api/scripts/?review_status=approved  ScriptListView
    新: 通过 content_gateway 代理调用 Content 服务

    权限: dam_copywriter 及以上（文案/拍摄/运营/管理员均可查看）
    """
    try:
        result = await content_gateway.get_published_scripts(
            workspace_id=workspace_id,
            page=page,
            page_size=page_size,
        )
    except ContentGatewayError as exc:
        raise HTTPException(status_code=502, detail="CONTENT_SCRIPT_CONTRACT_UNAVAILABLE") from exc
    return result.model_dump(mode="json")


@router.get(
    "/{script_id}",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_copywriter"))],
)
async def get_script_detail(
    workspace_id: uuid.UUID,
    script_id: uuid.UUID,
):
    """
    获取单个已发布脚本详情（只读）。
    旧: GET /api/scripts/{pk}/
    新: 通过 content_gateway 代理调用 Content 服务
    """
    try:
        script = await content_gateway.get_script_detail(workspace_id, script_id)
    except ContentGatewayError as exc:
        raise HTTPException(status_code=502, detail="CONTENT_SCRIPT_CONTRACT_UNAVAILABLE") from exc
    if script is None:
        raise HTTPException(status_code=404, detail="Script not found or not published")
    return ok(script.model_dump(mode="json"))


@router.patch(
    "/{script_id}/shoot-status",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_editor"))],
)
async def update_shoot_status(
    workspace_id: uuid.UUID,
    script_id: uuid.UUID,
    current_user: CurrentUser,
    shoot_status: str,  # pending / in_progress / done
):
    """
    更新脚本拍摄状态（DAM Editor 专属操作）。
    旧: ScriptDetailView.update() - 仅允许 editor 改 shoot_status
    新: 通过 content_gateway 调用 Content 服务专用接口

    状态值: pending / in_progress / done
    """
    # Content 未提供拍摄状态写入合同；拒绝旧 X-Internal-Key 旧协议和静默成功。
    raise HTTPException(status_code=410, detail="SHOOT_STATUS_CONTRACT_UNAVAILABLE")


@router.get(
    "/dam/{script_id}/download",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_downloader"))],
)
async def download_script_attachment(
    workspace_id: uuid.UUID,
    script_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """
    获取 DAM 域脚本附件的下载地址（预签名临时 URL）。

    权限: dam_downloader 及以上
    """
    result = await db.execute(
        select(Script).where(
            Script.id == script_id,
            Script.workspace_id == workspace_id,
        )
    )
    script = result.scalar_one_or_none()
    if script is None:
        raise HTTPException(status_code=404, detail="Script not found")

    if not script.storage_key:
        raise HTTPException(status_code=404, detail="Script has no attachment")

    filename = script.original_filename or script.title or "script"
    url = get_download_url(script.storage_key, filename)
    if url is None:
        raise HTTPException(status_code=503, detail="Download not available in current storage mode")

    return ok({"url": url})
