import uuid

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.workspace import Workspace


class WorkspaceRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, **kwargs) -> Workspace:
        workspace = Workspace(**kwargs)
        self.session.add(workspace)
        await self.session.flush()
        return workspace

    async def get_by_id(self, workspace_id: uuid.UUID) -> Workspace | None:
        return await self.session.get(Workspace, workspace_id)

    async def list(self, offset: int = 0, limit: int = 20) -> tuple[list[Workspace], int]:
        count_stmt = select(func.count()).select_from(Workspace)
        total = (await self.session.execute(count_stmt)).scalar_one()

        stmt = select(Workspace).offset(offset).limit(limit).order_by(Workspace.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all()), total

    async def update(self, workspace: Workspace, **kwargs) -> Workspace:
        # Set every passed kwarg, INCLUDING None — same fix as v1.1.5
        # OfferRepository.update (bug #12). ``WorkspaceUpdate.model_dump
        # (exclude_unset=True)`` upstream guarantees only explicitly-set
        # fields land in kwargs, so a None here is always intentional
        # ("PATCH this field to null to clear it"). Pre-v1.1.7 the None
        # filter silently no-op'd a clear-attempt with HTTP 200.
        for key, value in kwargs.items():
            setattr(workspace, key, value)
        await self.session.flush()
        await self.session.refresh(workspace)
        return workspace

    async def delete(self, workspace: Workspace) -> None:
        await self.session.delete(workspace)
        await self.session.flush()
