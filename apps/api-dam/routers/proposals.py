import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, and_, func
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from dependencies.auth import CurrentUser
from dependencies.permissions import get_dam_role, is_owner_or_operator_or_admin
from dependencies.service_auth import require_content_hmac_actor
from integrations.oss_client import get_download_url, delete_file
from models.review_task import ReviewTask, DamProposal
from models.user import WorkspaceMember
from schemas.common import ok, paginated
from schemas.proposal import (
    ProposalCreateRequest,
    ProposalDownloadResponse,
    ProposalPatchRequest,
    ProposalResponse,
)

router = APIRouter(prefix="/proposals", tags=["proposals"])


def _build_proposal_visibility_conditions(current_user: CurrentUser, dam_role: str):
    if dam_role in {"dam_admin", "dam_operator"}:
        return None
    return (DamProposal.status == "approved") | (
        (DamProposal.created_by == current_user.id)
        & (DamProposal.status.in_(["pending_review", "rejected", "approved", "archived"]))
    )


def _serialize_proposal(proposal: DamProposal, task: ReviewTask | None) -> dict:
    return ProposalResponse(
        id=proposal.id,
        workspace_id=proposal.workspace_id,
        title=proposal.title,
        summary=proposal.summary,
        status=proposal.status,
        source_domain="dam",
        has_attachment=bool(proposal.scheme_storage_key),
        original_filename=proposal.scheme_filename or "",
        file_size=proposal.scheme_size or 0,
        created_by=proposal.created_by,
        review_comment=task.review_comment if task else "",
        reject_reason=task.reject_reason if task else "",
        reviewer_id=task.reviewer_id if task else None,
        reviewed_at=task.reviewed_at if task else None,
        created_at=proposal.created_at,
        updated_at=proposal.updated_at,
    ).model_dump()


@router.get(
    "/local",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_copywriter"))],
)
async def list_local_proposals(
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

    conditions = [DamProposal.workspace_id == workspace_id]
    visibility_condition = _build_proposal_visibility_conditions(current_user, dam_role)
    if visibility_condition is not None:
        conditions.append(visibility_condition)
    if q:
        conditions.append(
            (DamProposal.title.ilike(f"%{q}%"))
            | (DamProposal.summary.ilike(f"%{q}%"))
        )
    if status_filter:
        conditions.append(DamProposal.status == status_filter)
    if has_attachment is True:
        conditions.append(DamProposal.scheme_storage_key != "")
    elif has_attachment is False:
        conditions.append(DamProposal.scheme_storage_key == "")

    total_result = await db.execute(
        select(func.count()).select_from(DamProposal).where(and_(*conditions))
    )
    total = total_result.scalar_one()

    result = await db.execute(
        select(DamProposal)
        .where(and_(*conditions))
        .order_by(DamProposal.updated_at.desc(), DamProposal.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = result.scalars().all()
    task_result = await db.execute(
        select(ReviewTask).where(
            ReviewTask.workspace_id == workspace_id,
            ReviewTask.target_type == "proposal",
            ReviewTask.source_domain == "dam",
            ReviewTask.target_id.in_([item.id for item in items]),
        )
    ) if items else None
    task_map = {task.target_id: task for task in (task_result.scalars().all() if task_result else [])}
    return paginated([_serialize_proposal(item, task_map.get(item.id)) for item in items], total, page, page_size)


@router.post(
    "/local",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_content_hmac_actor("dam_editor"))],
)
async def create_local_proposal(
    workspace_id: uuid.UUID,
    body: ProposalCreateRequest,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    proposal = DamProposal(
        workspace_id=workspace_id,
        title=body.title,
        summary=body.summary,
        status="pending_review",
        created_by=current_user.id,
    )
    db.add(proposal)
    await db.flush()
    task = ReviewTask(
        workspace_id=workspace_id,
        target_type="proposal",
        target_id=proposal.id,
        source_domain="dam",
        display_title=proposal.title,
        display_summary=proposal.summary,
        status="pending_review",
        created_by=current_user.id,
    )
    db.add(task)
    await db.commit()
    await db.refresh(proposal)
    await db.refresh(task)
    return ok(_serialize_proposal(proposal, task))


@router.get(
    "/local/{proposal_id}",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_copywriter"))],
)
async def get_local_proposal(
    workspace_id: uuid.UUID,
    proposal_id: uuid.UUID,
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

    proposal = (await db.execute(select(DamProposal).where(DamProposal.id == proposal_id, DamProposal.workspace_id == workspace_id))).scalar_one_or_none()
    if proposal is None:
        raise HTTPException(status_code=404, detail="Proposal not found")
    task = (await db.execute(select(ReviewTask).where(ReviewTask.target_id == proposal.id, ReviewTask.workspace_id == workspace_id, ReviewTask.target_type == "proposal", ReviewTask.source_domain == "dam").order_by(ReviewTask.updated_at.desc()))).scalars().first()

    visibility_condition = _build_proposal_visibility_conditions(current_user, dam_role)
    if visibility_condition is not None and proposal.status != "approved" and proposal.created_by != current_user.id:
        raise HTTPException(status_code=404, detail="Proposal not found")

    return ok(_serialize_proposal(proposal, task))


@router.patch(
    "/local/{proposal_id}",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_editor"))],
)
async def patch_local_proposal(
    workspace_id: uuid.UUID,
    proposal_id: uuid.UUID,
    body: ProposalPatchRequest,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    proposal = (await db.execute(select(DamProposal).where(DamProposal.id == proposal_id, DamProposal.workspace_id == workspace_id))).scalar_one_or_none()
    if proposal is None:
        raise HTTPException(status_code=404, detail="Proposal not found")

    member_result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.user_id == current_user.id,
            WorkspaceMember.workspace_id == workspace_id,
        )
    )
    member = member_result.scalar_one_or_none()
    dam_role = get_dam_role(member, current_user.is_super_admin)
    if not is_owner_or_operator_or_admin(proposal.created_by, current_user.id, dam_role):
        raise HTTPException(status_code=403, detail="No permission to modify this proposal")

    task = (await db.execute(select(ReviewTask).where(ReviewTask.target_id == proposal.id, ReviewTask.workspace_id == workspace_id, ReviewTask.target_type == "proposal", ReviewTask.source_domain == "dam").order_by(ReviewTask.updated_at.desc()).with_for_update())).scalars().first()
    if task is None:
        task = ReviewTask(workspace_id=workspace_id, target_type="proposal", target_id=proposal.id, source_domain="dam", created_by=proposal.created_by)
        db.add(task)
    if body.title is not None or body.summary is not None:
        if body.title is not None:
            proposal.title = body.title
        if body.summary is not None:
            proposal.summary = body.summary
        proposal.status = "pending_review"
        task.status = "pending_review"
        task.display_title = proposal.title
        task.display_summary = proposal.summary
        task.task_version = (task.task_version or 1) + 1
        task.resource_version = (task.resource_version or 1) + 1
        task.review_comment = ""
        task.reject_reason = ""
        task.reviewer_id = None
        task.reviewed_at = None

    await db.commit()
    await db.refresh(proposal)
    await db.refresh(task)
    return ok(_serialize_proposal(proposal, task))


@router.delete(
    "/local/{proposal_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_content_hmac_actor("dam_editor"))],
)
async def delete_local_proposal(
    workspace_id: uuid.UUID,
    proposal_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    proposal = (await db.execute(select(DamProposal).where(DamProposal.id == proposal_id, DamProposal.workspace_id == workspace_id))).scalar_one_or_none()
    if proposal is None:
        raise HTTPException(status_code=404, detail="Proposal not found")

    member_result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.user_id == current_user.id,
            WorkspaceMember.workspace_id == workspace_id,
        )
    )
    member = member_result.scalar_one_or_none()
    dam_role = get_dam_role(member, current_user.is_super_admin)
    if not is_owner_or_operator_or_admin(proposal.created_by, current_user.id, dam_role):
        raise HTTPException(status_code=403, detail="No permission to delete this proposal")

    if proposal.scheme_storage_key:
        delete_file(proposal.scheme_storage_key)

    task = (await db.execute(select(ReviewTask).where(ReviewTask.target_id == proposal.id, ReviewTask.workspace_id == workspace_id, ReviewTask.target_type == "proposal", ReviewTask.source_domain == "dam"))).scalars().all()
    for item in task:
        await db.delete(item)
    await db.delete(proposal)
    await db.commit()


@router.get(
    "/local/{proposal_id}/download",
    response_model=dict,
    dependencies=[Depends(require_content_hmac_actor("dam_downloader"))],
)
async def download_local_proposal_attachment(
    workspace_id: uuid.UUID,
    proposal_id: uuid.UUID,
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

    proposal = (await db.execute(select(DamProposal).where(DamProposal.id == proposal_id, DamProposal.workspace_id == workspace_id))).scalar_one_or_none()
    if proposal is None:
        raise HTTPException(status_code=404, detail="Proposal not found")
    task = (await db.execute(select(ReviewTask).where(ReviewTask.target_id == proposal.id, ReviewTask.workspace_id == workspace_id, ReviewTask.target_type == "proposal", ReviewTask.source_domain == "dam").order_by(ReviewTask.updated_at.desc()))).scalars().first()

    if dam_role not in {"dam_admin", "dam_operator"}:
        if proposal.status != "approved" and proposal.created_by != current_user.id:
            raise HTTPException(status_code=404, detail="Proposal not found")

    if not proposal.scheme_storage_key:
        raise HTTPException(status_code=404, detail="Proposal has no attachment")

    filename = proposal.scheme_filename or proposal.title or "proposal"
    url = get_download_url(proposal.scheme_storage_key, filename)
    if url is None:
        raise HTTPException(status_code=503, detail="Download not available in current storage mode")
    return ok(ProposalDownloadResponse(url=url).model_dump())
