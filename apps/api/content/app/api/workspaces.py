import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import PaginationDep, is_global_admin_user, require_global_admin_user
from app.application.account_context_service import get_request_user, resolve_request_workspace_scope
from app.application.workspace_service import WorkspaceService
from app.database import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.workspace import WorkspaceCreate, WorkspaceResponse, WorkspaceUpdate

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.post("", response_model=WorkspaceResponse, status_code=201)
async def create_workspace(
    data: WorkspaceCreate,
    db: AsyncSession = Depends(get_db),
    _owner=Depends(require_global_admin_user),
):
    svc = WorkspaceService(db)
    workspace = await svc.create(data)
    return workspace


@router.get("", response_model=PaginatedResponse[WorkspaceResponse])
async def list_workspaces(
    pagination: PaginationDep,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    svc = WorkspaceService(db)
    user = await get_request_user(db, request)
    workspace_scope = await resolve_request_workspace_scope(db, request, allow_admin_all=True)
    if user and not is_global_admin_user(user):
        workspace = await svc.get(workspace_scope)
        return PaginatedResponse(items=[workspace], total=1, **pagination)
    items, total = await svc.list(**pagination)
    return PaginatedResponse(items=items, total=total, **pagination)


@router.get("/{workspace_id}", response_model=WorkspaceResponse)
async def get_workspace(
    workspace_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    svc = WorkspaceService(db)
    user = await get_request_user(db, request)
    workspace_scope = await resolve_request_workspace_scope(db, request, allow_admin_all=True)
    if user and not is_global_admin_user(user) and workspace_scope != workspace_id:
        raise HTTPException(status_code=403, detail="This account can access only its own workspace")
    return await svc.get(workspace_id)


@router.patch("/{workspace_id}", response_model=WorkspaceResponse)
async def update_workspace(
    workspace_id: uuid.UUID,
    data: WorkspaceUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _owner=Depends(require_global_admin_user),
):
    svc = WorkspaceService(db)
    return await svc.update(workspace_id, data)


@router.delete("/{workspace_id}", response_model=WorkspaceResponse)
async def deactivate_workspace(
    workspace_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _owner=Depends(require_global_admin_user),
):
    return await WorkspaceService(db).deactivate(workspace_id)
