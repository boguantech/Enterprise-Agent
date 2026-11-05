import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import PaginationDep
from app.api.review_list import router as review_list_router
from app.application.account_context_service import (
    enforce_request_workspace_id,
    ensure_creation_access,
    ensure_offer_access,
    require_account_workspace_id,
)
from app.application.creation_service import CreationService
from app.database import get_db
from app.models.creation import Creation
from app.models.offer import Offer
from app.models.task_run import TaskRun
from app.schemas.common import PaginatedResponse
from app.schemas.creation import (
    CreationCreate,
    CreationRatingUpdate,
    CreationResponse,
    CreationUpdate,
    RefineSectionsRequest,
    UpdateSectionRequest,
)
from app.schemas.review_list import (
    ReviewBatchCreateRequest,
    ReviewBatchCreateResponse,
    ReviewBatchItemResponse,
)

router = APIRouter(prefix="/creations", tags=["creations"])
router.include_router(review_list_router)


def _structured_dict(value: Any) -> dict[str, Any]:
    """Project historical JSON array/scalar values as an absent structure."""
    return dict(value) if isinstance(value, dict) else {}


def _prediction_status_from(creation: Creation, task: TaskRun | None) -> tuple[str, str | None]:
    structured = _structured_dict(creation.structured_content)
    prediction = structured.get("oransim_prediction")
    if isinstance(prediction, dict) and prediction:
        status = str(prediction.get("status") or "").lower()
        if status in {"failed", "error"}:
            message = prediction.get("error") or prediction.get("message") or structured.get("prediction_error")
            return "failed", str(message) if message else None
        if status in {"pending", "queued"}:
            return "pending", None
        if status in {"running", "processing"}:
            return "running", None
        if status in {"done", "completed"}:
            return "completed", None
        # Legacy/provider-specific projection values must remain observable
        # without breaking collection serialization. Treat them as a failed
        # projection and preserve the value only in a safe error message.
        if status:
            return "failed", f"prediction_status:{status}"
        return "failed", "prediction_status:unknown"
    if task is None:
        # The single-script studio stream persists a Creation but deliberately
        # does not enqueue the optional Oransim slow-chain task. Report that
        # contract explicitly instead of presenting a permanent queue state.
        if getattr(creation, "source_app", None) in {"manual", "content_studio", "script_writer"}:
            return "not_started", None
        return "pending", None
    if task.status == "failed":
        return "failed", task.error_message
    if task.status == "completed":
        return "completed", None
    if task.status == "running":
        return "running", None
    return "pending", None


def _serialize_creation(
    creation: Creation,
    *,
    video_summary: dict[str, Any] | None = None,
    task: TaskRun | None = None,
) -> CreationResponse:
    structured = _structured_dict(creation.structured_content)
    prediction_status, prediction_error = _prediction_status_from(creation, task)
    prediction_projection = structured.get("oransim_prediction")
    if isinstance(prediction_projection, dict) and prediction_projection:
        prediction_projection = dict(prediction_projection)
        raw_status = str(prediction_projection.get("status") or "").lower()
        if raw_status and raw_status not in {"done", "completed", "failed", "error"}:
            prediction_projection["status"] = "failed"
            prediction_projection.setdefault("failure_source", "legacy_projection")
            prediction_projection.setdefault("persona_failure_reason", f"prediction_status:{raw_status}")
    return CreationResponse.model_validate(
        {
            "id": creation.id,
            "workspace_id": creation.workspace_id,
            "offer_id": creation.offer_id,
            "title": creation.title,
            "content": creation.content,
            "content_type": creation.content_type,
            "tags": creation.tags,
            "source_note": creation.source_note,
            "source_app": creation.source_app,
            "user_rating": creation.user_rating,
            "created_at": creation.created_at,
            "updated_at": creation.updated_at,
            "video_count": (video_summary or {}).get("count", 0),
            "latest_video": (video_summary or {}).get("latest"),
            "structured_content": structured or None,
            "cover_image_url": creation.cover_image_url,
            "batch_id": structured.get("batch_id"),
            "review_batch_id": creation.review_batch_id,
            "creative_direction": structured.get("creative_direction"),
            "oransim_prediction": prediction_projection,
            "prediction_status": prediction_status,
            "prediction_error": prediction_error,
        }
    )


async def _load_prediction_task_map(
    db: AsyncSession,
    creation_ids: list[uuid.UUID],
) -> dict[uuid.UUID, TaskRun]:
    if not creation_ids:
        return {}
    rows = (
        await db.execute(
            select(TaskRun)
            .where(
                TaskRun.task_type == "predict.oransim",
                TaskRun.entity_type == "creation",
                TaskRun.entity_id.in_(creation_ids),
            )
            .order_by(TaskRun.created_at.desc())
        )
    ).scalars().all()
    task_map: dict[uuid.UUID, TaskRun] = {}
    for task in rows:
        if task.entity_id and task.entity_id not in task_map:
            task_map[task.entity_id] = task
    return task_map


@router.get("/offer-counts")
async def get_offer_counts(
    request: Request,
    workspace_id: uuid.UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Aggregate creation counts per offer, joined with offer names so
    the creations.html offer-filter dropdown can render
    ``<offer name> (<count>)`` directly.

    Returns ``[{offer_id, name, count}]`` sorted by count descending.
    Same self-pruning pattern as /source-counts: offers with zero
    creations don't appear.
    """
    workspace_id = await enforce_request_workspace_id(db, request, workspace_id)
    stmt = (
        select(Creation.offer_id, Offer.name, func.count(Creation.id).label("c"))
        .join(Offer, Offer.id == Creation.offer_id)
    )
    if workspace_id:
        stmt = stmt.where(Creation.workspace_id == workspace_id)
    stmt = stmt.group_by(Creation.offer_id, Offer.name).order_by(func.count(Creation.id).desc())
    rows = (await db.execute(stmt)).all()
    return [
        {"offer_id": str(oid), "name": name, "count": int(c)}
        for oid, name, c in rows
    ]


@router.get("/source-counts", response_model=dict[str, int])
async def get_source_counts(
    request: Request,
    workspace_id: uuid.UUID | None = Query(None),
    offer_id: uuid.UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Aggregate creation counts by ``source_app``.

    Used by creations.html to prune the source-filter dropdown — without
    this, the dropdown padded every theoretically-possible source (incl.
    apps that the user has never used), most of them silent dead options
    that returned 0 results when picked.

    Filters mirror the listing endpoint's optional scope so a per-offer
    or per-workspace view returns counts for only that subset.
    """
    workspace_id = await enforce_request_workspace_id(db, request, workspace_id)
    if offer_id:
        offer = await ensure_offer_access(db, request, offer_id)
        workspace_id = offer.workspace_id
    stmt = select(Creation.source_app, func.count(Creation.id))
    if workspace_id:
        stmt = stmt.where(Creation.workspace_id == workspace_id)
    if offer_id:
        stmt = stmt.where(Creation.offer_id == offer_id)
    stmt = stmt.group_by(Creation.source_app)

    rows = (await db.execute(stmt)).all()
    return {sa: int(c) for sa, c in rows if sa}


@router.get("", response_model=PaginatedResponse[CreationResponse])
async def list_creations(
    pagination: PaginationDep,
    request: Request,
    workspace_id: uuid.UUID | None = Query(None),
    offer_id: uuid.UUID | None = Query(None),
    batch_id: str | None = Query(None),
    review_batch_id: uuid.UUID | None = Query(None),
    content_type: str | None = Query(None),
    source_app: str | None = Query(None),
    q: str | None = Query(None, description="Search in title and content"),
    db: AsyncSession = Depends(get_db),
):
    workspace_id = await enforce_request_workspace_id(db, request, workspace_id)
    if offer_id:
        offer = await ensure_offer_access(db, request, offer_id)
        workspace_id = offer.workspace_id
    if batch_id or review_batch_id:
        stmt = select(Creation)
        count_stmt = select(func.count()).select_from(Creation)
        if workspace_id:
            stmt = stmt.where(Creation.workspace_id == workspace_id)
            count_stmt = count_stmt.where(Creation.workspace_id == workspace_id)
        if batch_id:
            batch_clause = Creation.structured_content.contains({"batch_id": batch_id})
            stmt = stmt.where(batch_clause)
            count_stmt = count_stmt.where(batch_clause)
        if review_batch_id:
            review_clause = Creation.review_batch_id == review_batch_id
            stmt = stmt.where(review_clause)
            count_stmt = count_stmt.where(review_clause)
        # ``created_at`` ties for creations written in the same batch, which made
        # OFFSET/LIMIT paging non-deterministic; ``id`` is the tiebreaker.
        stmt = stmt.order_by(Creation.created_at.asc(), Creation.id.asc())
        total = (await db.execute(count_stmt)).scalar_one()
        offset = (pagination["page"] - 1) * pagination["page_size"]
        items = (
            await db.execute(stmt.offset(offset).limit(pagination["page_size"]))
        ).scalars().all()
        svc = CreationService(db)
        summaries = await svc.get_video_summaries([c.id for c in items])
        task_map = await _load_prediction_task_map(db, [c.id for c in items])
        response_items = [
            _serialize_creation(
                creation,
                video_summary=summaries.get(creation.id),
                task=task_map.get(creation.id),
            )
            for creation in items
        ]
        return PaginatedResponse(items=response_items, total=total, **pagination)
    svc = CreationService(db)
    items, total = await svc.list(
        workspace_id=workspace_id,
        offer_id=offer_id,
        content_type=content_type,
        source_app=source_app,
        q=q,
        **pagination,
    )
    # Enrich with video summary so the list UI can show video badges inline.
    summaries = await svc.get_video_summaries([c.id for c in items])
    task_map = await _load_prediction_task_map(db, [c.id for c in items])
    response_items = [
        _serialize_creation(
            creation,
            video_summary=summaries.get(creation.id),
            task=task_map.get(creation.id),
        )
        for creation in items
    ]
    return PaginatedResponse(items=response_items, total=total, **pagination)


@router.post("/review-batches", response_model=ReviewBatchCreateResponse, status_code=201)
async def create_review_batch(
    data: ReviewBatchCreateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    workspace_id = await enforce_request_workspace_id(db, request, None)

    creations = (
        await db.execute(
            select(Creation)
            .where(Creation.id.in_(data.creation_ids))
            .order_by(Creation.created_at.asc())
        )
    ).scalars().all()
    if len(creations) != len(set(data.creation_ids)):
        raise HTTPException(status_code=404, detail="One or more creations were not found")
    creation_workspace_ids = {creation.workspace_id for creation in creations}
    if len(creation_workspace_ids) != 1:
        raise HTTPException(status_code=400, detail="Selected creations must belong to the same workspace")
    resolved_workspace_id = next(iter(creation_workspace_ids))
    if workspace_id is not None and resolved_workspace_id != workspace_id:
        raise HTTPException(status_code=403, detail="One or more creations are not accessible for this account")

    review_batch_id = uuid.uuid4()
    items: list[ReviewBatchItemResponse] = []
    for creation in creations:
        creation.review_batch_id = review_batch_id
        structured = _structured_dict(creation.structured_content)
        prediction = structured.get("oransim_prediction") or {}
        items.append(
            ReviewBatchItemResponse(
                creation_id=creation.id,
                title=creation.title,
                roi_p50=prediction.get("roi_p50"),
                platform_id=structured.get("platform_id"),
            )
        )
    await db.commit()
    return ReviewBatchCreateResponse(
        review_batch_id=review_batch_id,
        item_count=len(items),
        items=items,
    )


@router.patch("/{creation_id}/rating", response_model=CreationResponse)
async def rate_creation(
    creation_id: uuid.UUID,
    data: CreationRatingUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await ensure_creation_access(db, request, creation_id)
    creation = await CreationService(db).update_rating(creation_id, data.rating)
    await db.refresh(creation)
    return _serialize_creation(creation)


@router.get("/{creation_id}", response_model=CreationResponse)
async def get_creation(
    creation_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await ensure_creation_access(db, request, creation_id)
    svc = CreationService(db)
    creation = await svc.get(creation_id)
    summaries = await svc.get_video_summaries([creation.id])
    task_map = await _load_prediction_task_map(db, [creation.id])
    return _serialize_creation(
        creation,
        video_summary=summaries.get(creation.id),
        task=task_map.get(creation.id),
    )


@router.post("", response_model=CreationResponse, status_code=201)
async def create_creation(
    data: CreationCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    workspace_id = data.workspace_id
    if data.offer_id:
        offer = await ensure_offer_access(db, request, data.offer_id)
        workspace_id = offer.workspace_id
    else:
        workspace_id = await enforce_request_workspace_id(db, request, workspace_id)
    if workspace_id is None:
        workspace_id = await require_account_workspace_id(db, request)
    data = data.model_copy(update={"workspace_id": workspace_id})
    svc = CreationService(db)
    creation = await svc.create(data)
    await db.commit()
    await db.refresh(creation)
    return _serialize_creation(creation)


@router.patch("/{creation_id}", response_model=CreationResponse)
async def update_creation(
    creation_id: uuid.UUID,
    data: CreationUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await ensure_creation_access(db, request, creation_id)
    svc = CreationService(db)
    creation = await svc.update(creation_id, data)
    await db.commit()
    await db.refresh(creation)
    return creation


@router.delete("/{creation_id}", status_code=204)
async def delete_creation(
    creation_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await ensure_creation_access(db, request, creation_id)
    svc = CreationService(db)
    await svc.delete(creation_id)
    await db.commit()


@router.post("/{creation_id}/regenerate-broll-plan")
async def regenerate_broll_plan(
    creation_id: uuid.UUID,
    request: Request,
    body: dict | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Ask the LLM for a fresh ``broll_plan`` while keeping the script text
    untouched. Persists the new plan onto ``creation.structured_content`` so
    the Generate Video modal (which deep-copies from there) picks it up.

    Optional body: ``{"constraint": "more dynamic" / "fewer cuts" / ...}``
    threaded into the regeneration prompt so the user can steer the plan
    instead of just rerolling.
    """
    await ensure_creation_access(db, request, creation_id)
    constraint = (body or {}).get("constraint") if isinstance(body, dict) else None
    svc = CreationService(db)
    creation = await svc.regenerate_broll_plan(creation_id, constraint=constraint)
    await db.commit()
    await db.refresh(creation)
    return {
        "broll_plan": (creation.structured_content or {}).get("broll_plan", []),
        "structured_content": creation.structured_content,
    }


@router.post("/{creation_id}/broll-suggestions")
async def broll_suggestions(
    creation_id: uuid.UUID,
    request: Request,
    aspect: str = Query(
        ...,
        description="Target video aspect: portrait | landscape | square (or 9:16 / 16:9 / 1:1)",
    ),
    db: AsyncSession = Depends(get_db),
):
    """For each B-roll shot in the creation, look up the user's offer-
    scoped asset library and return the top-1 strict match (or None).

    Strict gates: ≥720p short edge, duration 2-15s for video, aspect
    must equal ``aspect`` exactly (no padding/cropping), and an LLM
    batch rerank must affirm semantic overlap with the shot prompt.

    The suggestion is purely advisory — the client decides whether to
    bind it (``asset_mode``: "direct" / "first_frame" / "reference")
    into the broll_plan payload at video-submit time. Which modes are
    actually selectable depends on the chosen B-roll model's capability
    flags (``supports_first_frame`` / ``supports_style_references``)
    surfaced via ``/settings/media-capabilities``."""
    from app.application.broll_matching_service import match_assets_for_broll

    await ensure_creation_access(db, request, creation_id)

    matches = await match_assets_for_broll(db, creation_id, aspect)
    return {"matches": matches}


@router.post("/{creation_id}/refine-sections", response_model=CreationResponse)
async def refine_sections(
    creation_id: uuid.UUID,
    data: RefineSectionsRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """LLM-driven refinement of selected sections. Sections not listed
    in ``section_ids`` stay byte-identical. Web wrapper around the
    ``CreationService.refine_sections`` trunk — MCP and CLI hit the
    same trunk."""
    await ensure_creation_access(db, request, creation_id)
    svc = CreationService(db)
    creation = await svc.refine_sections(
        creation_id,
        section_ids=data.section_ids,
        constraint=data.constraint,
        config_id=data.config_id,
        model_override=data.model_override,
        language=data.language,
    )
    await db.commit()
    await db.refresh(creation)
    return creation


@router.patch(
    "/{creation_id}/sections/{section_id}",
    response_model=CreationResponse,
)
async def update_section(
    creation_id: uuid.UUID,
    section_id: str,
    data: UpdateSectionRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Manual (no-LLM) edit of a single section's text. Plain ``content``
    mirror is regenerated in the same transaction."""
    await ensure_creation_access(db, request, creation_id)
    svc = CreationService(db)
    creation = await svc.update_section_text(
        creation_id, section_id, data.new_text, data.media_id,
    )
    await db.commit()
    await db.refresh(creation)
    return creation
