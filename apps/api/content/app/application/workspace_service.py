import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import NotFoundError
from app.infrastructure.workspace_repo import WorkspaceRepository
from app.models.workspace import Workspace
from app.schemas.workspace import WorkspaceCreate, WorkspaceUpdate


class WorkspaceService:
    def __init__(self, session: AsyncSession):
        self.repo = WorkspaceRepository(session)

    async def create(self, data: WorkspaceCreate) -> Workspace:
        return await self.repo.create(**data.model_dump())

    async def get(self, workspace_id: uuid.UUID) -> Workspace:
        workspace = await self.repo.get_by_id(workspace_id)
        if not workspace:
            raise NotFoundError("Workspace", str(workspace_id))
        return workspace

    async def list(self, page: int = 1, page_size: int = 20) -> tuple[list[Workspace], int]:
        offset = (page - 1) * page_size
        return await self.repo.list(offset=offset, limit=page_size)

    async def update(self, workspace_id: uuid.UUID, data: WorkspaceUpdate) -> Workspace:
        workspace = await self.get(workspace_id)
        update_data = data.model_dump(exclude_unset=True)
        if not update_data:
            return workspace
        return await self.repo.update(workspace, **update_data)

    async def delete(self, workspace_id: uuid.UUID) -> None:
        await self.deactivate(workspace_id)

    async def deactivate(self, workspace_id: uuid.UUID) -> Workspace:
        workspace = await self.get(workspace_id)
        return await self.repo.update(workspace, is_active=False)
