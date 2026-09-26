import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import NotFoundError
from app.application.dam_identity_service import revoke_local_dam_binding
from app.application.domain_grant_service import upsert_domain_grant
from app.infrastructure.workspace_repo import WorkspaceRepository
from app.models.workspace import Workspace
from app.models.workspace_domain_grant import WorkspaceDomainGrant
from app.schemas.workspace import WorkspaceCreate, WorkspaceUpdate


class WorkspaceService:
    def __init__(self, session: AsyncSession):
        self.repo = WorkspaceRepository(session)

    async def create(self, data: WorkspaceCreate) -> Workspace:
        workspace = await self.repo.create(**data.model_dump())
        # A Workspace that sells no domain would fail closed for every account in
        # it, so Content is granted by default.  The operator can turn it off or
        # add the DAM domain afterwards.
        await upsert_domain_grant(
            self.repo.session, workspace_id=workspace.id, domain="content", enabled=True
        )
        await self.repo.session.commit()
        await self.repo.session.refresh(workspace)
        return workspace

    async def set_domain_grant(
        self,
        workspace_id: uuid.UUID,
        *,
        domain: str,
        enabled: bool,
        role_overrides: dict | None = None,
    ) -> WorkspaceDomainGrant:
        """Sell or withdraw one domain for this Workspace."""
        workspace = await self.get(workspace_id)
        grant = await upsert_domain_grant(
            self.repo.session,
            workspace_id=workspace.id,
            domain=domain,
            enabled=enabled,
            role_overrides=role_overrides,
        )
        await self.repo.session.commit()
        return grant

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
        updated = await self.repo.update(workspace, **update_data)
        if "is_active" in update_data:
            revoke_local_dam_binding(updated)
            await self.repo.session.commit()
            await self.repo.session.refresh(updated)
        return updated

    async def delete(self, workspace_id: uuid.UUID) -> None:
        await self.deactivate(workspace_id)

    async def deactivate(self, workspace_id: uuid.UUID) -> Workspace:
        workspace = await self.get(workspace_id)
        updated = await self.repo.update(workspace, is_active=False)
        revoke_local_dam_binding(updated)
        await self.repo.session.commit()
        await self.repo.session.refresh(updated)
        return updated
