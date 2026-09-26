"""DAM request identity dependencies.

The browser identity is owned by Content and reaches DAM only through the
signed service contract. No DAM login, registration, JWT or Workspace
management route exists; direct bearer requests fail closed in
``get_current_user_or_service``.
"""
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models.user import User
from dependencies.service_auth import get_signed_actor

async def get_current_user_or_service(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))],
    db: Annotated[AsyncSession, Depends(get_db)],
    actor: Annotated[User | None, Depends(get_signed_actor)] = None,
) -> User:
    """Return the signed Content Actor; service identity never owns domain work."""
    if actor is None:
        raise HTTPException(status_code=401, detail="DAM_BROWSER_AUTH_DISABLED")
    return actor


CurrentUser = Annotated[User, Depends(get_current_user_or_service)]

