import httpx
import logging

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_global_admin_user
from app.config import VERSION
from app.database import get_db

logger = logging.getLogger(__name__)

health_router = APIRouter(tags=["health"])


@health_router.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    try:
        await db.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception:
        db_status = "disconnected"

    return {
        "status": "ok",
        "version": VERSION,
        "database": db_status,
    }


ORANSIM_INTERNAL_URL = "http://oransim:8001"


@health_router.get("/health/oransim")
async def oransim_health(_user=Depends(require_global_admin_user)):
    """Super-admin operational diagnostic for the Oransim runtime."""
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            r = await client.get(f"{ORANSIM_INTERNAL_URL}/api/health")
            if r.is_success:
                return {"status": "ok", "runtime": r.json()}
            return {"status": "error", "detail": f"oransim returned {r.status_code}"}
    except httpx.RequestError as e:
        logger.warning("Oransim health check failed: %s", e)
        return {"status": "unreachable", "detail": str(e)}
