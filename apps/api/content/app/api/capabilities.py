from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.application.account_context_service import get_request_user
from app.application.capability_preset_service import build_public_capability_status
from app.schemas.capability import CapabilityStatusResponse

router = APIRouter(prefix="/capabilities", tags=["capabilities"])


@router.get("", response_model=CapabilityStatusResponse)
async def get_capabilities(request: Request, db: AsyncSession = Depends(get_db)):
    user = await get_request_user(db, request)

    return await build_public_capability_status(
        db,
        workspace_id=user.workspace_id if user else None,
    )
