import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.dam_contract import require_real_mode_configuration
from app.application.account_context_service import (
    enforce_request_workspace_id,
    get_request_user,
)
from app.application.dam_identity_service import dam_binding_resolver
from app.config import settings

from app.application.publishing_service import PublishingService
from app.database import get_db
from app.models.creation import Creation
from app.models.kol_profile import KOLProfile
from app.models.publishing_job import PublishingJob
from app.schemas.review_list import (
    ReviewListItemResponse,
    ReviewListResponse,
    ReviewListSubmitRequest,
    ReviewListSubmitResponse,
    ReviewSubmissionJobResponse,
)

router = APIRouter(prefix="/review-list", tags=["review-list"])


def _is_script_content_type(value: str | None) -> bool:
    normalized = str(value or "").strip().lower()
    return normalized == "script" or normalized.startswith("script_")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _selected_kol_from(creation: Creation) -> tuple[uuid.UUID | None, str | None]:
    structured = dict(creation.structured_content or {})
    review_config = structured.get("review_config")
    if not isinstance(review_config, dict):
        return None, None
    raw_id = review_config.get("kol_profile_id")
    display_name = review_config.get("kol_display_name")
    try:
        return (uuid.UUID(str(raw_id)) if raw_id else None, display_name)
    except (ValueError, TypeError):
        return None, display_name


async def _load_review_batch_creations(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    review_batch_id: uuid.UUID,
    lock_for_submit: bool = False,
) -> list[Creation]:
    statement = (
        select(Creation)
        .where(
            Creation.workspace_id == workspace_id,
            Creation.review_batch_id == review_batch_id,
        )
        .order_by(Creation.created_at.asc())
    )
    if lock_for_submit:
        statement = statement.with_for_update()
    rows = (await db.execute(statement)).scalars().all()
    return list(rows)


@router.get("/{review_batch_id}", response_model=ReviewListResponse)
async def get_review_list(
    review_batch_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    workspace_id = await enforce_request_workspace_id(db, request, None)
    if workspace_id is None:
        rows = (
            await db.execute(
                select(Creation)
                .where(Creation.review_batch_id == review_batch_id)
                .order_by(Creation.created_at.asc())
                .limit(1)
            )
        ).scalars().all()
        if not rows:
            raise HTTPException(status_code=404, detail="Review batch not found")
        workspace_id = rows[0].workspace_id
    creations = await _load_review_batch_creations(db, workspace_id=workspace_id, review_batch_id=review_batch_id)
    if not creations:
        raise HTTPException(status_code=404, detail="Review batch not found")

    items: list[ReviewListItemResponse] = []
    for creation in creations:
        structured = dict(creation.structured_content or {})
        prediction = structured.get("oransim_prediction") or {}
        kol_profile_id, kol_display_name = _selected_kol_from(creation)
        items.append(
            ReviewListItemResponse(
                creation_id=creation.id,
                title=creation.title,
                roi_p50=prediction.get("roi_p50"),
                platform_id=structured.get("platform_id"),
                prediction_status="completed" if prediction else "pending",
                kol_profile_id=kol_profile_id,
                kol_display_name=kol_display_name,
            )
        )

    return ReviewListResponse(
        review_batch_id=review_batch_id,
        workspace_id=workspace_id,
        items=items,
        review_channels=[],
    )


@router.post("/{review_batch_id}/submit", response_model=ReviewListSubmitResponse, status_code=201)
async def submit_review_list(
    review_batch_id: uuid.UUID,
    data: ReviewListSubmitRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    workspace_id = await enforce_request_workspace_id(db, request, None)
    if workspace_id is None:
        rows = (
            await db.execute(
                select(Creation)
                .where(Creation.review_batch_id == review_batch_id)
                .order_by(Creation.created_at.asc())
                .limit(1)
            )
        ).scalars().all()
        if not rows:
            raise HTTPException(status_code=404, detail="Review batch not found")
        workspace_id = rows[0].workspace_id

    creations = await _load_review_batch_creations(
        db,
        workspace_id=workspace_id,
        review_batch_id=review_batch_id,
        lock_for_submit=True,
    )
    if not creations:
        raise HTTPException(status_code=404, detail="Review batch not found")

    mode = settings.DAM_INTEGRATION_MODE.strip().lower()
    if mode not in {"compat", "real"}:
        raise HTTPException(status_code=503, detail="DAM integration mode is invalid")
    actor = await get_request_user(db, request)
    if actor is None:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    if mode == "real":
        require_real_mode_configuration()
        await dam_binding_resolver.resolve(
            db,
            local_user_id=actor.id,
            local_workspace_id=workspace_id,
        )

    creation_map = {creation.id: creation for creation in creations}
    requested_ids = [item.creation_id for item in data.items]
    if set(requested_ids) != set(creation_map.keys()):
        raise HTTPException(status_code=400, detail="Submit payload must match all creations in the review batch")

    existing_jobs = (
        await db.execute(
            select(PublishingJob)
            .where(PublishingJob.creation_id.in_(list(creation_map.keys())))
        )
    ).scalars().all()
    for job in existing_jobs:
        if (
            job.review_status in {"queued", "sending"}
            or job.approval_status == "confirmed"
            or (job.review_status == "delivered" and job.approval_status == "pending")
        ):
            raise HTTPException(status_code=409, detail="One or more creations already have an active review submission")

    requested_kol_ids = [item.kol_profile_id for item in data.items if item.kol_profile_id]
    kol_profiles = {}
    if requested_kol_ids:
        rows = (
            await db.execute(select(KOLProfile).where(KOLProfile.id.in_(requested_kol_ids)))
        ).scalars().all()
        kol_profiles = {profile.id: profile for profile in rows}
        missing = [str(kol_id) for kol_id in requested_kol_ids if kol_id not in kol_profiles]
        if missing:
            raise HTTPException(status_code=400, detail=f"KOL profile not found: {', '.join(missing)}")

    svc = PublishingService(db)
    jobs: list[PublishingJob] = []
    now = _utcnow()
    for item in data.items:
        creation = creation_map[item.creation_id]
        structured = dict(creation.structured_content or {})
        selected_kol = None
        if item.kol_profile_id:
            kol = kol_profiles[item.kol_profile_id]
            selected_kol = {
                "kol_profile_id": str(kol.id),
                "kol_display_name": kol.display_name,
                "platform": kol.platform,
                "niche": kol.niche,
                "handle": kol.handle,
                "profile_url": kol.profile_url,
            }
        structured["review_config"] = {
            "kol_profile_id": selected_kol["kol_profile_id"] if selected_kol else None,
            "kol_display_name": selected_kol["kol_display_name"] if selected_kol else None,
            "selected_at": now.isoformat(),
            "selected_kol": selected_kol,
        }
        creation.structured_content = structured
        creation.review_batch_id = review_batch_id
        await db.flush()

        overrides = {
            "review_batch_id": str(review_batch_id),
            "selected_kol": selected_kol,
            "oransim_prediction": structured.get("oransim_prediction"),
        }
        if mode == "compat":
            job = await svc.create_compatibility_approved_job(
                workspace_id=workspace_id,
                creation=creation,
                snapshot_overrides=overrides,
            )
        else:
            job = await svc.create_real_dam_review_job(
                workspace_id=workspace_id,
                creation=creation,
                requested_by_user_id=actor.id,
                target_type=(
                    "script"
                    if _is_script_content_type(creation.content_type)
                    else "proposal"
                ),
                snapshot_overrides=overrides,
            )
        jobs.append(job)

    await db.commit()
    for job in jobs:
        await db.refresh(job)

    return ReviewListSubmitResponse(
        review_batch_id=review_batch_id,
        created_count=len(jobs),
        jobs=[
            ReviewSubmissionJobResponse(
                publishing_job_id=job.id,
                creation_id=job.creation_id,
                review_channel_id=job.review_channel_id,
                review_status=job.review_status,
                approval_status=job.approval_status,
                dispatch_status=job.dispatch_status,
                created_at=job.created_at,
            )
            for job in jobs
        ],
    )
