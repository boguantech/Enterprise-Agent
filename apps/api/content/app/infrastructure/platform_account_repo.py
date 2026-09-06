from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform_account import PlatformAccount


class PlatformAccountRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, **kwargs) -> PlatformAccount:
        account = PlatformAccount(**kwargs)
        self.session.add(account)
        await self.session.flush()
        return account

    async def get_by_id(self, account_id: uuid.UUID) -> PlatformAccount | None:
        return await self.session.get(PlatformAccount, account_id)

    async def get_by_workspace_platform_name(
        self,
        workspace_id: uuid.UUID,
        platform: str,
        account_name: str,
    ) -> PlatformAccount | None:
        stmt = select(PlatformAccount).where(
            PlatformAccount.workspace_id == workspace_id,
            PlatformAccount.platform == platform,
            PlatformAccount.account_name == account_name,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_workspace(
        self,
        workspace_id: uuid.UUID | None,
        *,
        platform: str | None = None,
        is_active: bool | None = None,
    ) -> list[PlatformAccount]:
        stmt = select(PlatformAccount)
        if workspace_id is not None:
            stmt = stmt.where(PlatformAccount.workspace_id == workspace_id)
        if platform:
            stmt = stmt.where(PlatformAccount.platform == platform)
        if is_active is not None:
            stmt = stmt.where(PlatformAccount.is_active == is_active)
        stmt = stmt.order_by(PlatformAccount.platform.asc(), PlatformAccount.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update(self, account: PlatformAccount, **kwargs) -> PlatformAccount:
        for key, value in kwargs.items():
            if hasattr(account, key):
                setattr(account, key, value)
        await self.session.flush()
        return account

    async def delete(self, account: PlatformAccount) -> None:
        await self.session.delete(account)
        await self.session.flush()
