from __future__ import annotations

import uuid
import secrets

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.application.account_context_service import require_request_user
from app.application.assistant_roles import list_assistant_roles
from app.application.assistant_service import AssistantService
from app.models.assistant_thread import AssistantThread
from app.models.assistant_message import AssistantMessage
from app.models.memory_entry import MemoryEntry
from app.models.workspace import Workspace
from app.security_roles import can_manage_content_accounts, is_super_admin
from app.observability import normalize_traceparent
from app.schemas.assistant import (
    AssistantChatRequest,
    AssistantActionResponse,
    AssistantMemoryAcceptRequest,
    AssistantMemoryResponse,
    AssistantMemoryUpdateRequest,
    AssistantMessageResponse,
    AssistantRoleResponse,
    AssistantThreadCreate,
    AssistantThreadResponse,
    AssistantThreadUpdate,
)

router = APIRouter(prefix="/assistant", tags=["assistant"])


async def _workspace_and_user(
    db: AsyncSession,
    request: Request,
    requested_workspace_id: uuid.UUID | None = None,
) -> tuple[uuid.UUID, uuid.UUID | None]:
    user = await require_request_user(db, request)
    if not can_manage_content_accounts(user):
        raise HTTPException(status_code=403, detail="Assistant is restricted to Content administrators")
    if is_super_admin(user):
        workspace_id = requested_workspace_id or user.workspace_id
        if workspace_id is None:
            raise HTTPException(status_code=400, detail="workspace_id is required for unbound admin accounts")
        if await db.get(Workspace, workspace_id) is None:
            raise HTTPException(status_code=404, detail="Workspace not found")
        return workspace_id, user.id
    if user.workspace_id is None:
        raise HTTPException(status_code=403, detail="This account is not bound to a workspace")
    if requested_workspace_id and requested_workspace_id != user.workspace_id:
        raise HTTPException(status_code=403, detail="Resource not accessible for this account")
    return user.workspace_id, user.id


async def _thread_workspace_and_user(
    db: AsyncSession,
    request: Request,
    thread_id: uuid.UUID,
    requested_workspace_id: uuid.UUID | None = None,
) -> tuple[uuid.UUID, uuid.UUID | None]:
    user = await require_request_user(db, request)
    if not can_manage_content_accounts(user):
        raise HTTPException(status_code=403, detail="Assistant is restricted to Content administrators")
    thread = await db.get(AssistantThread, thread_id)
    if thread is None:
        raise HTTPException(status_code=404, detail="AssistantThread not found")
    if is_super_admin(user):
        if requested_workspace_id and requested_workspace_id != thread.workspace_id:
            raise HTTPException(status_code=403, detail="Resource not accessible for this account")
        return thread.workspace_id, user.id
    if user.workspace_id is None or thread.workspace_id != user.workspace_id:
        raise HTTPException(status_code=403, detail="Resource not accessible for this account")
    return thread.workspace_id, user.id


@router.get("/roles", response_model=list[AssistantRoleResponse])
async def list_roles(request: Request, db: AsyncSession = Depends(get_db)):
    await _workspace_and_user(db, request)
    return [
        AssistantRoleResponse(
            id=role.id,
            name_zh=role.name_zh,
            name_en=role.name_en,
            emoji=role.emoji,
            description_zh=role.description_zh,
            description_en=role.description_en,
        )
        for role in list_assistant_roles()
    ]


@router.get("/threads", response_model=list[AssistantThreadResponse])
async def list_threads(
    request: Request,
    status: str = Query("active", pattern="^(active|archived|all)$"),
    workspace_id: uuid.UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _user_id = await _workspace_and_user(db, request, workspace_id)
    return await AssistantService(db).list_threads(workspace_id=workspace_id, status=status)


@router.post("/threads", response_model=AssistantThreadResponse, status_code=201)
async def create_thread(
    data: AssistantThreadCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    workspace_id, user_id = await _workspace_and_user(db, request, data.workspace_id)
    try:
        return await AssistantService(db).create_thread(
            workspace_id=workspace_id,
            title=data.title,
            focus_offer_id=data.focus_offer_id,
            created_by_user_id=user_id,
            role_id=data.role_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/threads/{thread_id}", response_model=AssistantThreadResponse)
async def get_thread(
    thread_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _user_id = await _thread_workspace_and_user(db, request, thread_id)
    return await AssistantService(db).get_thread(thread_id=thread_id, workspace_id=workspace_id)


@router.patch("/threads/{thread_id}", response_model=AssistantThreadResponse)
async def update_thread(
    thread_id: uuid.UUID,
    data: AssistantThreadUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _user_id = await _thread_workspace_and_user(db, request, thread_id)
    try:
        return await AssistantService(db).update_thread(
            thread_id=thread_id,
            workspace_id=workspace_id,
            title=data.title,
            focus_offer_id=data.focus_offer_id,
            focus_offer_id_provided="focus_offer_id" in data.model_fields_set,
            role_id=data.role_id,
            status=data.status,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/threads/{thread_id}", status_code=204)
async def delete_thread(
    thread_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _user_id = await _thread_workspace_and_user(db, request, thread_id)
    await AssistantService(db).delete_thread(thread_id=thread_id, workspace_id=workspace_id)


@router.get("/threads/{thread_id}/messages", response_model=list[AssistantMessageResponse])
async def list_messages(
    thread_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _user_id = await _thread_workspace_and_user(db, request, thread_id)
    return await AssistantService(db).list_messages(
        thread_id=thread_id,
        workspace_id=workspace_id,
    )


@router.post("/threads/{thread_id}/messages/stream")
async def stream_message(
    thread_id: uuid.UUID,
    data: AssistantChatRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    workspace_id, user_id = await _thread_workspace_and_user(db, request, thread_id, data.workspace_id)
    svc = AssistantService(db)
    thread = await svc.get_thread(thread_id=thread_id, workspace_id=workspace_id)
    if thread.status == "archived":
        raise HTTPException(status_code=400, detail="Archived threads cannot receive new messages")
    traceparent = normalize_traceparent(request.headers.get("traceparent")) or f"00-{secrets.token_hex(16)}-{secrets.token_hex(8)}-01"
    return StreamingResponse(
        svc.stream_reply(
            thread_id=thread_id,
            workspace_id=workspace_id,
            user_id=user_id,
            message=data.message,
            focus_offer_id=data.focus_offer_id,
            role_id=data.role_id,
            config_id=data.config_id,
            model_override=data.model_override,
            traceparent=traceparent,
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "traceparent": traceparent},
    )


@router.get("/memories", response_model=list[AssistantMemoryResponse])
async def list_memories(
    request: Request,
    status: str = Query("accepted", pattern="^(candidate|accepted|rejected|all)$"),
    workspace_id: uuid.UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _user_id = await _workspace_and_user(db, request, workspace_id)
    return await AssistantService(db).list_memories(workspace_id=workspace_id, status=status)


@router.post("/memories/{memory_id}/accept", response_model=AssistantMemoryResponse)
async def accept_memory(
    memory_id: uuid.UUID,
    data: AssistantMemoryAcceptRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    workspace_id, user_id = await _workspace_and_user(db, request)
    return await AssistantService(db).accept_memory(
        memory_id=memory_id,
        workspace_id=workspace_id,
        user_id=user_id,
        content=data.content,
        override_memory_id=data.override_memory_id,
    )


@router.post("/memories/{memory_id}/reject", response_model=AssistantMemoryResponse)
async def reject_memory(
    memory_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    workspace_id, user_id = await _workspace_and_user(db, request)
    return await AssistantService(db).reject_memory(
        memory_id=memory_id,
        workspace_id=workspace_id,
        user_id=user_id,
    )


@router.patch("/memories/{memory_id}", response_model=AssistantMemoryResponse)
async def update_memory(
    memory_id: uuid.UUID,
    data: AssistantMemoryUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    workspace_id, user_id = await _workspace_and_user(db, request)
    svc = AssistantService(db)
    try:
        return await svc.update_memory(
            memory_id=memory_id,
            workspace_id=workspace_id,
            user_id=user_id,
            content=data.content,
            status=data.status,
            surface=data.surface,
            is_active=data.is_active,
            override_memory_id=data.override_memory_id,
            )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/memories/{memory_id}", status_code=204)
async def delete_memory(
    memory_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _user_id = await _workspace_and_user(db, request)
    from app.application.memory_service import delete_memory as delete_memory_entry

    entry = await db.get(MemoryEntry, memory_id)
    if entry is None or entry.workspace_id != workspace_id:
        raise HTTPException(status_code=404, detail="MemoryEntry not found")
    await delete_memory_entry(db, memory_id)


def _action_projection(message: AssistantMessage, action_id: str) -> AssistantActionResponse:
    action = next((item for item in (message.metadata_json or {}).get("pending_actions", []) if str(item.get("id")) == action_id), None)
    if action is None:
        raise HTTPException(status_code=404, detail="Assistant action not found")
    return AssistantActionResponse(
        message_id=message.id,
        action_id=action_id,
        status=action.get("status", "pending"),
        result=action.get("result") if isinstance(action.get("result"), dict) else None,
        error=action.get("error"),
    )


@router.post("/threads/{thread_id}/messages/{message_id}/actions/{action_id}/confirm", response_model=AssistantActionResponse)
async def confirm_action(
    thread_id: uuid.UUID,
    message_id: uuid.UUID,
    action_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    workspace_id, user_id = await _thread_workspace_and_user(db, request, thread_id)
    svc = AssistantService(db)
    message = await svc._get_message(message_id, workspace_id)
    if message.thread_id != thread_id:
        raise HTTPException(status_code=404, detail="AssistantMessage not found")
    try:
        message = await svc.confirm_action(message_id=message_id, action_id=action_id, workspace_id=workspace_id, user_id=user_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _action_projection(message, action_id)


@router.post("/threads/{thread_id}/messages/{message_id}/actions/{action_id}/cancel", response_model=AssistantActionResponse)
async def cancel_action(
    thread_id: uuid.UUID,
    message_id: uuid.UUID,
    action_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    workspace_id, _user_id = await _thread_workspace_and_user(db, request, thread_id)
    svc = AssistantService(db)
    message = await svc._get_message(message_id, workspace_id)
    if message.thread_id != thread_id:
        raise HTTPException(status_code=404, detail="AssistantMessage not found")
    try:
        message = await svc.cancel_action(message_id=message_id, action_id=action_id, workspace_id=workspace_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _action_projection(message, action_id)
