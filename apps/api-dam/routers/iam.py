"""Read-only view of the Content-owned IAM capability projection."""
from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from dependencies.service_auth import require_content_hmac_actor, verify_content_hmac
from models.user import User, WorkspaceMember
from schemas.iam import CreateActorRequest, UpdateActorRequest, ActorInfoResponse

router = APIRouter(prefix="/iam", tags=["iam"])


def _content_owns_iam() -> None:
    raise HTTPException(status_code=409, detail="CONTENT_IAM_AUTHORITY")

@router.post("/actors", response_model=None, include_in_schema=False)
async def create_actor(data: CreateActorRequest, _: str = Depends(verify_content_hmac)):
    _content_owns_iam()


@router.patch("/actors/{target_actor_id}", response_model=None, include_in_schema=False)
async def update_actor(target_actor_id: uuid.UUID, data: UpdateActorRequest, _: str = Depends(verify_content_hmac)):
    _content_owns_iam()


@router.delete("/actors/{target_actor_id}", response_model=None, include_in_schema=False)
async def delete_actor(target_actor_id: uuid.UUID, _: str = Depends(verify_content_hmac)):
    _content_owns_iam()


@router.get("/actors/{target_actor_id}", response_model=ActorInfoResponse, dependencies=[Depends(require_content_hmac_actor("dam_downloader"))])
async def get_actor(target_actor_id: uuid.UUID, workspace_id: uuid.UUID, db: Annotated[AsyncSession, Depends(get_db)]):
    user = await db.get(User, target_actor_id)
    member = (await db.execute(select(WorkspaceMember).where(WorkspaceMember.user_id == target_actor_id, WorkspaceMember.workspace_id == workspace_id))).scalar_one_or_none()
    if user is None or user.status != "active" or member is None:
        raise HTTPException(404, "ACTOR_NOT_FOUND")
    return {"data": {"actor_id": user.id, "email": user.email, "display_name": user.display_name, "workspace_id": workspace_id, "dam_role": member.dam_role, "enabled": True, "created_at": user.created_at, "updated_at": user.updated_at}, "meta": {"contract_version": "dam-content.v1"}}
