"""Image-generation API surface.

Two job-creation entry points:

  * POST /api/v1/image-jobs                  — poster mode (full template)
  * POST /api/v1/creations/{cid}/cover       — article cover (light)

Plus uniform read endpoints on /api/v1/image-jobs and a template list.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import PaginationDep, get_db
from app.application.account_context_service import (
    ensure_creation_access,
    ensure_offer_access,
    get_request_user,
    resolve_request_workspace_scope,
)
from app.application.quota_service import (
    create_content_audit_record,
    create_usage_event,
    enforce_quota,
    finalize_usage_event,
    summarize_text_payload,
)
from app.exceptions import AppError
from app.application.image_service import (
    create_article_cover_job,
    enqueue_article_cover_job,
    create_brief_job,
    create_poster_job,
    create_refine_job,
    cleanup_expired_reference_uploads,
    delete_reference_upload,
    delete_image_job,
    derive_article_cover_suggestion,
    get_image_job,
    list_image_jobs,
    list_lineage,
    save_reference_upload,
    suggest_brief_references,
)
from app.models.creation import Creation
from app.models.image_generation_job import ImageGenerationJob
from app.models.offer import Offer
from app.application.image_template import list_templates
from app.schemas.common import PaginatedResponse
from app.schemas.image_generation import (
    ArticleCoverJobCreate,
    BriefJobCreate,
    CoverSuggestionResponse,
    ImageJobResponse,
    PosterJobCreate,
    ReferenceUploadResponse,
    ReferenceSuggestionsResponse,
    RefineJobCreate,
    TemplateOption,
    TemplateOptionsResponse,
    TemplateSlotSpec,
)


# ── Templates ───────────────────────────────────────────────────────


templates_router = APIRouter(prefix="/image-templates", tags=["image-generation"])


@templates_router.get("", response_model=TemplateOptionsResponse)
async def get_templates(lang: str = Query("zh-CN", description="UI language: zh-CN | en-US")):
    """Returns the static list of poster templates with their public slot specs."""
    is_en = (lang or "").lower().startswith("en")
    items = []
    for t in list_templates():
        slot_specs = [
            TemplateSlotSpec(
                key=s.key,
                label=s.label_en if is_en else s.label,
                input_type=s.input_type,
                max_chars=s.max_chars,
                required=s.required,
                placeholder=s.placeholder,
            )
            for s in t.slots
        ]
        items.append(
            TemplateOption(
                id=t.id,
                name=t.name_en if is_en else t.name_zh,
                description=t.description_en if is_en else t.description_zh,
                aspect_ratio=t.aspect_ratio,  # type: ignore[arg-type]
                slots=slot_specs,
            )
        )
    return TemplateOptionsResponse(templates=items)


# ── Jobs (poster + read/list/delete) ────────────────────────────────


jobs_router = APIRouter(prefix="/image-jobs", tags=["image-generation"])


async def _ensure_image_job_access(
    db: AsyncSession,
    request: Request,
    job_id: uuid.UUID,
) -> ImageGenerationJob:
    job = await db.get(ImageGenerationJob, job_id)
    if not job:
        raise AppError("IMAGE_JOB_NOT_FOUND", "Image job not found", 404)
    if job.creation_id:
        await ensure_creation_access(db, request, job.creation_id)
    elif job.offer_id:
        await ensure_offer_access(db, request, job.offer_id)
    return job


@jobs_router.post("", response_model=ImageJobResponse, status_code=201)
async def create_poster(
    data: PosterJobCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Legacy slot-based poster generation. Prefer ``/brief`` for new clients."""
    await ensure_offer_access(db, request, uuid.UUID(str(data.offer_id)))
    user = await get_request_user(db, request)
    await enforce_quota(db, user=user, capability="image_gen", request_units=1)
    usage_event = await create_usage_event(
        db,
        user=user,
        workspace_id=user.workspace_id if user else None,
        capability="image_gen",
        request_units=1,
        object_type="image_generation_job",
        detail_json={"offer_id": str(data.offer_id)},
    )
    try:
        job = await create_poster_job(db, data, workspace_id=user.workspace_id if user else None)
        await finalize_usage_event(db, usage_event, status=job.status, output_units=1)
        await create_content_audit_record(
            db,
            user=user,
            workspace_id=user.workspace_id if user else None,
            capability="image_gen",
            object_type="image_generation_job",
            object_id=uuid.UUID(job.id),
            status=job.status,
            request_summary=summarize_text_payload(str(data.model_dump())),
            output_summary=job.image_url or job.status,
        )
        return job
    except Exception as exc:
        await finalize_usage_event(db, usage_event, status="failed", error_code=getattr(exc, "code", "IMAGE_CREATE_FAILED"), error_message=str(exc))
        await create_content_audit_record(
            db,
            user=user,
            workspace_id=user.workspace_id if user else None,
            capability="image_gen",
            object_type="image_generation_job",
            status="failed",
            request_summary=summarize_text_payload(str(data.model_dump())),
            output_summary=str(exc),
        )
        raise


@jobs_router.post("/brief", response_model=ImageJobResponse, status_code=201)
async def create_brief(
    data: BriefJobCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Brief-first generation — the primary path.

    User submits a free-form creative brief plus a curated reference
    set; the model receives the brief, references, brand logo, and
    optional QR / extras and composes the final image end-to-end.
    """
    await ensure_offer_access(db, request, uuid.UUID(str(data.offer_id)))
    user = await get_request_user(db, request)
    await enforce_quota(db, user=user, capability="image_gen", request_units=1)
    usage_event = await create_usage_event(
        db,
        user=user,
        workspace_id=user.workspace_id if user else None,
        capability="image_gen",
        request_units=1,
        object_type="image_generation_job",
        detail_json={"offer_id": str(data.offer_id)},
    )
    try:
        job = await create_brief_job(db, data, workspace_id=user.workspace_id if user else None)
        await finalize_usage_event(db, usage_event, status=job.status, output_units=1)
        await create_content_audit_record(
            db,
            user=user,
            workspace_id=user.workspace_id if user else None,
            capability="image_gen",
            object_type="image_generation_job",
            object_id=uuid.UUID(job.id),
            status=job.status,
            request_summary=summarize_text_payload(data.brief),
            output_summary=job.image_url or job.status,
        )
        return job
    except Exception as exc:
        await finalize_usage_event(db, usage_event, status="failed", error_code=getattr(exc, "code", "IMAGE_CREATE_FAILED"), error_message=str(exc))
        await create_content_audit_record(
            db,
            user=user,
            workspace_id=user.workspace_id if user else None,
            capability="image_gen",
            object_type="image_generation_job",
            status="failed",
            request_summary=summarize_text_payload(data.brief),
            output_summary=str(exc),
        )
        raise


_REFERENCE_UPLOAD_MAX_BYTES = 10 * 1024 * 1024  # mirrors image_service constant
_REFERENCE_UPLOAD_CHUNK = 64 * 1024


@jobs_router.post(
    "/reference-upload",
    response_model=ReferenceUploadResponse,
    status_code=201,
)
async def upload_reference(
    request: Request,
    file: UploadFile = File(...),
    offer_id: uuid.UUID = Form(...),
    role: str = Form("supplemental"),
    db: AsyncSession = Depends(get_db),
):
    """Upload a one-off supplemental image for Image Studio.

    Unlike ``/assets/upload``, this does not create an Asset row and does
    not trigger tagging. It is scoped to a single generation request via
    the returned ``upload_id``.

    Body-size hardening (defense in depth):

      1. ``Content-Length`` / ``UploadFile.size`` fast-path — refuse
         oversize requests before reading a single byte.
      2. Chunked read with early abort — even when the size header lies
         (or is missing), we accumulate at most one chunk past the cap
         before raising. Memory ceiling is bounded.

      The HARD limit still belongs at the reverse proxy (nginx
      ``client_max_body_size``, Caddy ``request_body``, etc.) — this
    handler is the last line of defense, not the first.
    """
    await ensure_offer_access(db, request, offer_id)
    await cleanup_expired_reference_uploads()
    declared_size = getattr(file, "size", None)
    if isinstance(declared_size, int) and declared_size > _REFERENCE_UPLOAD_MAX_BYTES:
        raise AppError(
            "REFERENCE_UPLOAD_TOO_LARGE",
            f"Reference upload exceeds the {_REFERENCE_UPLOAD_MAX_BYTES // (1024 * 1024)}MB limit",
            413,
        )

    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(_REFERENCE_UPLOAD_CHUNK)
        if not chunk:
            break
        total += len(chunk)
        if total > _REFERENCE_UPLOAD_MAX_BYTES:
            # Stop reading immediately; memory ceiling = MAX + one chunk.
            raise AppError(
                "REFERENCE_UPLOAD_TOO_LARGE",
                f"Reference upload exceeds the {_REFERENCE_UPLOAD_MAX_BYTES // (1024 * 1024)}MB limit",
                413,
            )
        chunks.append(chunk)
    content = b"".join(chunks)

    return await save_reference_upload(
        file_content=content,
        file_name=file.filename or "reference",
        offer_id=offer_id,
        role=role,
    )


@jobs_router.delete("/reference-upload", status_code=204)
async def remove_reference_upload(
    request: Request,
    offer_id: uuid.UUID = Query(...),
    upload_id: str = Query(..., min_length=1),
    db: AsyncSession = Depends(get_db),
):
    await ensure_offer_access(db, request, offer_id)
    await delete_reference_upload(offer_id=offer_id, upload_id=upload_id)


@jobs_router.post(
    "/suggest-references", response_model=ReferenceSuggestionsResponse
)
async def suggest_references(
    payload: dict,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Suggest reference assets for a brief — keyword-overlap-based.

    Body: ``{"offer_id": str, "brief": str, "limit": int = 3}``
    """
    import uuid as _uuid

    offer_raw = payload.get("offer_id") or ""
    brief = payload.get("brief") or ""
    try:
        limit = int(payload.get("limit") or 3)
    except (TypeError, ValueError):
        limit = 3
    limit = max(1, min(limit, 6))
    try:
        offer_id = _uuid.UUID(offer_raw)
    except (ValueError, TypeError):
        return ReferenceSuggestionsResponse(suggestions=[])
    await ensure_offer_access(db, request, offer_id)

    suggestions = await suggest_brief_references(
        db, offer_id=offer_id, brief=brief, limit=limit
    )
    return ReferenceSuggestionsResponse(suggestions=suggestions)


@jobs_router.get("", response_model=PaginatedResponse[ImageJobResponse])
async def list_jobs(
    pagination: PaginationDep,
    request: Request,
    offer_id: uuid.UUID | None = Query(None),
    creation_id: uuid.UUID | None = Query(None),
    status: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    user = await get_request_user(db, request)
    workspace_scope = await resolve_request_workspace_scope(db, request, allow_admin_all=True)
    if offer_id:
        await ensure_offer_access(db, request, offer_id)
    if creation_id:
        await ensure_creation_access(db, request, creation_id)
    items, total = await list_image_jobs(
        db,
        workspace_id=workspace_scope,
        offer_id=offer_id,
        creation_id=creation_id,
        status=status,
        **pagination,
    )
    return PaginatedResponse(items=items, total=total, **pagination)


@jobs_router.get("/{job_id}", response_model=ImageJobResponse)
async def get_job(
    job_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await _ensure_image_job_access(db, request, job_id)
    return await get_image_job(db, job_id)


@jobs_router.delete("/{job_id}", status_code=204)
async def delete_job(
    job_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await _ensure_image_job_access(db, request, job_id)
    await delete_image_job(db, job_id)


@jobs_router.post(
    "/{job_id}/refine", response_model=ImageJobResponse, status_code=201
)
async def refine_job(
    job_id: uuid.UUID,
    data: RefineJobCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Iterative single-image refinement.

    Takes the parent image bytes + a short instruction and produces a new
    version on the same lineage. Requires an /v1/images/edits-capable
    provider — without image input there's no way to refine.
    """
    await _ensure_image_job_access(db, request, job_id)
    user = await get_request_user(db, request)
    await enforce_quota(db, user=user, capability="image_gen", request_units=1)
    usage_event = await create_usage_event(
        db,
        user=user,
        workspace_id=user.workspace_id if user else None,
        capability="image_gen",
        request_units=1,
        object_type="image_generation_job",
        object_id=job_id,
        detail_json={"mode": "refine"},
    )
    try:
        job = await create_refine_job(db, job_id, data, workspace_id=user.workspace_id if user else None)
        await finalize_usage_event(db, usage_event, status=job.status, output_units=1)
        await create_content_audit_record(
            db,
            user=user,
            workspace_id=user.workspace_id if user else None,
            capability="image_gen",
            object_type="image_generation_job",
            object_id=uuid.UUID(job.id),
            status=job.status,
            request_summary=summarize_text_payload(data.refinement),
            output_summary=job.image_url or job.status,
        )
        return job
    except Exception as exc:
        await finalize_usage_event(db, usage_event, status="failed", error_code=getattr(exc, "code", "IMAGE_REFINE_FAILED"), error_message=str(exc))
        await create_content_audit_record(
            db,
            user=user,
            workspace_id=user.workspace_id if user else None,
            capability="image_gen",
            object_type="image_generation_job",
            status="failed",
            request_summary=summarize_text_payload(data.refinement),
            output_summary=str(exc),
        )
        raise


@jobs_router.get("/{job_id}/lineage", response_model=list[ImageJobResponse])
async def get_lineage(
    job_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Full version history (v1 → v2 → ...) for the lineage containing this job."""
    await _ensure_image_job_access(db, request, job_id)
    return await list_lineage(db, job_id)


# ── Article cover (creation-scoped) ─────────────────────────────────


creations_cover_router = APIRouter(
    prefix="/creations/{creation_id}/cover",
    tags=["image-generation"],
)


@creations_cover_router.post("", response_model=ImageJobResponse, status_code=202)
async def generate_article_cover(
    creation_id: uuid.UUID,
    data: ArticleCoverJobCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Generate a cover image for an article-style creation.

    Writes the resulting URL back to ``creations.cover_image_url`` on
    success — content-studio reads that field directly.
    """
    await ensure_creation_access(db, request, creation_id)
    user = await get_request_user(db, request)
    await enforce_quota(db, user=user, capability="image_gen", request_units=1)
    usage_event = await create_usage_event(
        db,
        user=user,
        workspace_id=user.workspace_id if user else None,
        capability="image_gen",
        request_units=1,
        object_type="image_generation_job",
        detail_json={"creation_id": str(creation_id)},
    )
    try:
        job = await enqueue_article_cover_job(db, creation_id, data)
        await finalize_usage_event(db, usage_event, status=job.status, output_units=0)
        await create_content_audit_record(
            db,
            user=user,
            workspace_id=user.workspace_id if user else None,
            capability="image_gen",
            object_type="image_generation_job",
            object_id=uuid.UUID(job.id),
            status=job.status,
            request_summary=summarize_text_payload(str(data.model_dump())),
            output_summary=job.image_url or job.status,
        )
        return job
    except Exception as exc:
        await finalize_usage_event(db, usage_event, status="failed", error_code=getattr(exc, "code", "IMAGE_COVER_FAILED"), error_message=str(exc))
        await create_content_audit_record(
            db,
            user=user,
            workspace_id=user.workspace_id if user else None,
            capability="image_gen",
            object_type="image_generation_job",
            status="failed",
            request_summary=summarize_text_payload(str(data.model_dump())),
            output_summary=str(exc),
        )
        raise


@creations_cover_router.get("/suggest", response_model=CoverSuggestionResponse)
async def suggest_article_cover(
    creation_id: uuid.UUID,
    request: Request,
    platform_id: str | None = Query(None, max_length=80),
    db: AsyncSession = Depends(get_db),
):
    """LLM-derived cover hints for the cover panel.

    Single round-trip returns brief + visual tags + tag-overlap asset
    suggestions + platform-derived aspect. The panel pre-fills the form
    with these so users can hit "generate" without typing.

    Brief and tags follow the article's language (so tag overlap against
    the user's asset-library tags actually matches). Aspect is decided
    by ``platform_id`` — the caller is the only side that knows which
    platform the article was authored for.
    """
    await ensure_creation_access(db, request, creation_id)
    return await derive_article_cover_suggestion(db, creation_id, platform_id)
