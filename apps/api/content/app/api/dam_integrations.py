from __future__ import annotations

import json
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import noload

from app.adapters.dam_contract import DamHmacSigner, DamInboundReceiptService
from app.adapters.storage import LocalStorageAdapter
from app.application.asset_service import AssetService
from app.database import get_db
from app.models.publishing_job import PublishingJob
from app.models.workspace import Workspace
from app.schemas.dam_integration import (
    DamLifecycleEventData,
    DamLifecycleEventRequest,
    DamLifecycleEventResponse,
    DamResponseMeta,
)


router = APIRouter(prefix="/integrations/dam", tags=["dam-integrations"])


async def _resolve_dam_workspace(
    db: AsyncSession,
    dam_workspace_id: uuid.UUID,
) -> Workspace:
    workspace = (
        await db.execute(
            select(Workspace)
            .options(noload(Workspace.offers))
            .where(Workspace.dam_workspace_id == dam_workspace_id)
        )
    ).scalar_one_or_none()
    if (
        workspace is None
        or not workspace.is_active
        or not workspace.dam_binding_enabled
        or workspace.dam_binding_verified_at is None
    ):
        raise HTTPException(status_code=403, detail="DAM Workspace binding is unavailable")
    return workspace


async def _apply_video_lifecycle(
    db: AsyncSession,
    *,
    local_workspace_id: uuid.UUID,
    event: DamLifecycleEventRequest,
) -> str:
    jobs = (
        await db.execute(
            select(PublishingJob).where(PublishingJob.workspace_id == local_workspace_id)
        )
    ).scalars().all()
    applied = False
    for job in jobs:
        refs = dict(job.remote_refs or {})
        video = refs.get("dam_finished_video")
        if not isinstance(video, dict) or str(video.get("id")) != str(event.aggregate_id):
            continue
        current_version = int(video.get("resource_version") or 0)
        if event.resource_version <= current_version:
            continue
        current_availability = str(video.get("availability") or "unavailable")
        next_availability = event.data.availability or current_availability
        if current_availability == "deleted" and next_availability != "deleted":
            raise HTTPException(status_code=409, detail="Deleted video cannot become available again")
        video.update(
            {
                "resource_version": event.resource_version,
                "availability": next_availability,
                "source_deleted": next_availability == "deleted",
                "updated_at": event.occurred_at.isoformat(),
            }
        )
        if event.data.review_status is not None:
            video["review_status"] = event.data.review_status
        if event.data.review_task_id is not None:
            video["review_task_id"] = str(event.data.review_task_id)
        refs["dam_finished_video"] = video
        job.remote_refs = refs
        applied = True
    await db.flush()
    return "applied" if applied else "stale"


@router.post("/events", response_model=DamLifecycleEventResponse)
async def receive_dam_lifecycle_event(
    data: DamLifecycleEventRequest,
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
    workspace = await _resolve_dam_workspace(db, data.workspace_id)
    receipt, duplicate = await receipts.reserve_event(
        db,
        verified=verified,
        event_id=data.event_id,
        dam_workspace_id=data.workspace_id,
    )
    if duplicate:
        if not isinstance(receipt.safe_response_json, dict):
            raise HTTPException(status_code=409, detail="Lifecycle event is still being processed")
        response = DamLifecycleEventResponse.model_validate_json(
            json.dumps(receipt.safe_response_json),
            strict=True,
        )
        await db.commit()
        return response.model_copy(
            update={"data": response.data.model_copy(update={"duplicate": True})}
        )

    if data.aggregate_type == "media_file":
        lifecycle_data = data.data.model_dump(mode="json", exclude_none=True)
        lifecycle_data["occurred_at"] = data.occurred_at.isoformat()
        _, result = await AssetService(
            db,
            LocalStorageAdapter(),
        ).apply_dam_media_lifecycle(
            local_workspace_id=workspace.id,
            media_id=data.aggregate_id,
            resource_version=data.resource_version,
            data=lifecycle_data,
        )
    else:
        result = await _apply_video_lifecycle(
            db,
            local_workspace_id=workspace.id,
            event=data,
        )
    response = DamLifecycleEventResponse(
        data=DamLifecycleEventData(
            status=result,
            event_id=data.event_id,
            aggregate_id=data.aggregate_id,
            duplicate=False,
        ),
        meta=DamResponseMeta(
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
