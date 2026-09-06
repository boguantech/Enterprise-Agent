import uuid

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import PaginationDep
from app.application.account_context_service import (
    ensure_knowledge_access,
    ensure_scope_access,
    require_account_workspace_id,
)
from app.application.knowledge_service import KnowledgeService
from app.database import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.knowledge import (
    KnowledgeBatchImport,
    KnowledgeBatchResult,
    KnowledgeBatchUpsertResult,
    KnowledgeItemCreate,
    KnowledgeItemResponse,
    KnowledgeItemUpdate,
)

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.post("", response_model=KnowledgeItemResponse, status_code=201)
async def create_knowledge(
    data: KnowledgeItemCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await ensure_scope_access(db, request, scope_type=data.scope_type.value, scope_id=data.scope_id)
    svc = KnowledgeService(db)
    return await svc.create(data)


@router.post("/batch", response_model=KnowledgeBatchResult, status_code=201)
async def batch_import_knowledge(
    data: KnowledgeBatchImport,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await ensure_scope_access(db, request, scope_type=data.scope_type.value, scope_id=data.scope_id)
    svc = KnowledgeService(db)
    # Override scope on each item to match batch-level scope
    items = []
    for item in data.items:
        item.scope_type = data.scope_type
        item.scope_id = data.scope_id
        items.append(item)
    created = await svc.batch_create(items)
    return KnowledgeBatchResult(created=len(created), items=created)


@router.post("/batch-upsert", response_model=KnowledgeBatchUpsertResult, status_code=200)
async def batch_upsert_knowledge(
    data: KnowledgeBatchImport,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await ensure_scope_access(db, request, scope_type=data.scope_type.value, scope_id=data.scope_id)
    svc = KnowledgeService(db)
    items = []
    for item in data.items:
        item.scope_type = data.scope_type
        item.scope_id = data.scope_id
        items.append(item)
    return await svc.batch_upsert(items)


@router.get("", response_model=PaginatedResponse[KnowledgeItemResponse])
async def list_knowledge(
    pagination: PaginationDep,
    request: Request,
    scope_type: str | None = Query(None),
    scope_id: uuid.UUID | None = Query(None),
    q: str | None = Query(None, description="Search in title and content"),
    knowledge_type: list[str] | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    if scope_type and scope_id:
        await ensure_scope_access(db, request, scope_type=scope_type, scope_id=scope_id)
    elif not scope_type and not scope_id:
        scope_type = "workspace"
        scope_id = await require_account_workspace_id(db, request)
    svc = KnowledgeService(db)
    items, total = await svc.list(
        scope_type=scope_type,
        scope_id=scope_id,
        knowledge_type=knowledge_type,
        q=q,
        **pagination,
    )
    return PaginatedResponse(items=items, total=total, **pagination)


@router.get("/{knowledge_id}", response_model=KnowledgeItemResponse)
async def get_knowledge(
    knowledge_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await ensure_knowledge_access(db, request, knowledge_id)
    svc = KnowledgeService(db)
    return await svc.get(knowledge_id)


@router.patch("/{knowledge_id}", response_model=KnowledgeItemResponse)
async def update_knowledge(
    knowledge_id: uuid.UUID,
    data: KnowledgeItemUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await ensure_knowledge_access(db, request, knowledge_id)
    svc = KnowledgeService(db)
    return await svc.update(knowledge_id, data)


@router.delete("/{knowledge_id}", status_code=204)
async def delete_knowledge(
    knowledge_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    await ensure_knowledge_access(db, request, knowledge_id)
    svc = KnowledgeService(db)
    await svc.delete(knowledge_id)
