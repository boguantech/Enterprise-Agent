from __future__ import annotations

import asyncio
import json
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.account_context_service import (
    enforce_request_workspace_id,
    get_request_user,
    is_global_admin_account,
)
from app.application.platform_account_service import PlatformAccountService
from app.application.platform_account_handoff_service import BrowserHandoffError, BrowserHandoffService
from app.application.platform_account_runtime import (
    BrowserRuntimeError,
    account_profile_ref,
    browser_account_runtime_status,
    browser_session_info,
    clear_browser_session_interactive,
    mark_browser_session_interactive,
    session_vnc_password,
    stop_browser_session,
)
from app.config import settings
from app.database import async_session_factory, get_db
from app.models.platform_account import PlatformAccount
from app.models.task_run import TaskRun
from app.models.user import User
from app.libs.jwt_utils import decode_token
from app.schemas.platform_account import (
    PlatformAccountCreate,
    PlatformAccountLifecycleResponse,
    PlatformAccountResponse,
    PlatformAccountTaskAction,
    PlatformAccountTaskParams,
    PlatformAccountTaskResponse,
    PlatformAccountUpdate,
)
from app.schemas.publishing_executor import PublishPlatform

router = APIRouter(prefix="/platform-accounts", tags=["platform-accounts"])


@router.get("/browser-gateway/probe")
async def probe_browser_gateway(request: Request, db: AsyncSession = Depends(get_db)):
    user = await get_request_user(db, request)
    if not user:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    return {
        "ready": bool(settings.CONTENT_BROWSER_GATEWAY_ENABLED and BrowserHandoffService().is_configured),
    }


async def _resolve_workspace_scope(
    db: AsyncSession,
    request: Request,
    workspace_id: uuid.UUID | None,
) -> uuid.UUID | None:
    user = await get_request_user(db, request)
    if not user:
        raise HTTPException(status_code=401, detail="Authenticated account required")
    if is_global_admin_account(user) and workspace_id is None:
        return None
    return await enforce_request_workspace_id(db, request, workspace_id)


async def _ensure_account_access(
    db: AsyncSession,
    request: Request,
    account: PlatformAccount,
) -> None:
    scoped = await _resolve_workspace_scope(db, request, account.workspace_id)
    if scoped is not None and scoped != account.workspace_id:
        raise HTTPException(status_code=403, detail="Resource not accessible for this account")


def _account_response(account: PlatformAccount) -> PlatformAccountResponse:
    meta = account.credential_meta if isinstance(account.credential_meta, dict) else {}
    identity = meta.get("platform_identity")
    if isinstance(identity, dict):
        identity = identity.get("nickname") or identity.get("name") or identity.get("subject")
    verified_at = account.last_verified_at
    expired = bool(verified_at and datetime.now(timezone.utc) - verified_at > timedelta(hours=24))
    verification_status = "expired" if expired else ("verified" if verified_at else "unverified")
    legacy_read_only = meta.get("schema_version") != "content.platform-account.opencli.v1"
    return PlatformAccountResponse(
        id=account.id,
        workspace_id=account.workspace_id,
        platform=account.platform,
        account_name=account.account_name,
        platform_identity=str(identity).strip() if identity else None,
        is_active=account.is_active,
        verification_status=verification_status,
        last_verified_at=account.last_verified_at,
        status_message=("账号需要重新验证" if expired else ("账号暂不可用，请重新登录并验证" if account.last_error else None)),
        legacy_read_only=legacy_read_only,
        created_at=account.created_at,
        updated_at=account.updated_at,
    )


def _task_response(task: TaskRun, account: PlatformAccount) -> PlatformAccountTaskResponse:
    params = PlatformAccountTaskParams.model_validate(task.params or {})
    meta = account.credential_meta if isinstance(account.credential_meta, dict) else {}
    handoff = meta.get("browser_handoff") if isinstance(meta.get("browser_handoff"), dict) else {}
    handoff_expires_at = handoff.get("expires_at")
    try:
        parsed_handoff_expiry = datetime.fromisoformat(str(handoff_expires_at).replace("Z", "+00:00"))
        if parsed_handoff_expiry.tzinfo is None:
            parsed_handoff_expiry = parsed_handoff_expiry.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        parsed_handoff_expiry = None
    handoff_is_current = (
        str(meta.get("last_task_run_id") or "") == str(task.id)
        and not (task.params or {}).get("handoff_consumed_at")
        and parsed_handoff_expiry is not None
        and parsed_handoff_expiry > datetime.now(timezone.utc)
    )
    return PlatformAccountTaskResponse(
        task_run_id=task.id,
        platform_account_id=params.platform_account_id,
        task_type=task.task_type,
        task_status=task.status,
        action=params.action,
        status_message=("任务执行失败，请重试" if account.last_error else meta.get(f"last_{params.action}_summary")),
        last_verified_at=account.last_verified_at,
        handoff_url=(str(handoff.get("url") or "") or None) if handoff_is_current else None,
        handoff_expires_at=handoff_expires_at if handoff_is_current else None,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


@router.get("", response_model=list[PlatformAccountResponse])
async def list_platform_accounts(
    request: Request,
    workspace_id: uuid.UUID | None = Query(None),
    platform: PublishPlatform | None = Query(None),
    is_active: bool | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    scoped_workspace_id = await _resolve_workspace_scope(db, request, workspace_id)
    accounts = await PlatformAccountService(db).list_accounts(
        scoped_workspace_id,
        platform=platform,
        is_active=is_active,
    )
    return [_account_response(account) for account in accounts]


@router.post("", response_model=PlatformAccountResponse, status_code=201)
async def create_platform_account(
    data: PlatformAccountCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    runtime_ready, runtime_reason = browser_account_runtime_status()
    if not runtime_ready:
        raise HTTPException(status_code=503, detail=runtime_reason or "云端登录环境尚未就绪")
    scoped_workspace_id = await enforce_request_workspace_id(db, request, None)
    if scoped_workspace_id is None:
        raise HTTPException(status_code=400, detail="workspace_id is required")
    account = await PlatformAccountService(db).create_account(data, workspace_id=scoped_workspace_id)
    await db.commit()
    await db.refresh(account)
    return _account_response(account)


@router.get("/tasks/{task_run_id}", response_model=PlatformAccountTaskResponse)
async def get_platform_account_task(
    task_run_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    svc = PlatformAccountService(db)
    task = await svc.get_account_task(task_run_id)
    try:
        params = PlatformAccountTaskParams.model_validate(task.params or {})
    except ValidationError as exc:
        raise HTTPException(status_code=409, detail=f"TaskRun params do not match platform account task params: {exc}") from exc
    account = await svc.get_account(params.platform_account_id)
    await _ensure_account_access(db, request, account)
    return _task_response(task, account)


@router.get("/browser-handoff/open")
async def open_browser_handoff(
    request: Request,
    token: str = Query(..., min_length=1),
    db: AsyncSession = Depends(get_db),
):
    handoff = BrowserHandoffService()
    try:
        payload, account, task = await _resolve_browser_handoff(token, db, request=request, consume=True)
        runtime = browser_session_info(account_profile_ref(account))
        ticket = handoff.build_session_ticket(payload, session_id=str(runtime["session_id"]))
        params = dict(task.params or {})
        params["browser_session_id"] = str(runtime["session_id"])
        params["browser_session_expires_at"] = datetime.fromtimestamp(
            int(handoff.validate_session_ticket(ticket)["exp"]), timezone.utc
        ).isoformat()
        params.pop("browser_session_revoked_at", None)
        task.params = params
        mark_browser_session_interactive(
            account_profile_ref(account),
            task_run_id=str(task.id),
            expires_at=float(handoff.validate_session_ticket(ticket)["exp"]),
        )
        await db.commit()
    except (BrowserHandoffError, BrowserRuntimeError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    response = RedirectResponse(f"/api/v1/platform-accounts/browser-session/{task.id}", status_code=302)
    response.set_cookie(
        "content_browser_session",
        ticket,
        max_age=int(settings.CONTENT_BROWSER_SESSION_ABSOLUTE_SECONDS),
        httponly=True,
        secure=(settings.ENVIRONMENT or "").lower() in {"prod", "production", "staging"},
        samesite="strict",
        path=f"/api/v1/platform-accounts/browser-session/{task.id}",
    )
    return response


async def _resolve_browser_handoff(
    token: str,
    db: AsyncSession,
    *,
    request: Request,
    consume: bool,
) -> tuple[dict[str, object], PlatformAccount, TaskRun]:
    try:
        payload = BrowserHandoffService().validate(token)
    except BrowserHandoffError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    account_id = uuid.UUID(str(payload["platform_account_id"]))
    account = await PlatformAccountService(db).get_account(account_id)
    user = await get_request_user(db, request)
    if user is None or str(user.id) != str(payload["user_id"]):
        raise HTTPException(status_code=401, detail="登录入口不属于当前用户")
    if str(account.workspace_id) != str(payload["workspace_id"]) or str(account.platform) != str(payload["platform"]):
        raise HTTPException(status_code=401, detail="browser handoff token account mismatch")
    if not account.is_active:
        raise HTTPException(status_code=409, detail="platform account is inactive")
    stmt = select(TaskRun).where(TaskRun.id == uuid.UUID(str(payload["task_run_id"]))).with_for_update()
    task = (await db.execute(stmt)).scalar_one_or_none()
    if task is None or task.entity_id != account.id or task.task_type != "platform.account.login":
        raise HTTPException(status_code=401, detail="登录任务不匹配")
    params = dict(task.params or {})
    if str(params.get("requested_by_user_id") or "") != str(user.id):
        raise HTTPException(status_code=401, detail="登录任务不属于当前用户")
    if consume:
        if params.get("handoff_consumed_at"):
            raise HTTPException(status_code=409, detail="登录入口已使用，请重新准备")
        params["handoff_consumed_at"] = datetime.now(timezone.utc).isoformat()
        task.params = params
        await db.flush()
    return payload, account, task


async def _resolve_browser_session(
    task_run_id: uuid.UUID,
    *,
    ticket: str,
    user_id: uuid.UUID,
    db: AsyncSession,
) -> tuple[dict[str, object], PlatformAccount, dict[str, object]]:
    try:
        payload = BrowserHandoffService().validate_session_ticket(ticket)
    except BrowserHandoffError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    if str(payload["user_id"]) != str(user_id) or str(payload["task_run_id"]) != str(task_run_id):
        raise HTTPException(status_code=401, detail="浏览器会话不属于当前用户")
    task = await db.get(TaskRun, task_run_id)
    account = await PlatformAccountService(db).get_account(uuid.UUID(str(payload["platform_account_id"])))
    if task is None or task.entity_id != account.id or not account.is_active:
        raise HTTPException(status_code=401, detail="浏览器会话已失效")
    params = dict(task.params or {})
    if params.get("browser_session_revoked_at"):
        raise HTTPException(status_code=401, detail="浏览器会话已撤销")
    if str(params.get("browser_session_id") or "") != str(payload["session_id"]):
        raise HTTPException(status_code=401, detail="浏览器会话绑定已失效")
    runtime = browser_session_info(account_profile_ref(account))
    if str(runtime.get("session_id")) != str(payload["session_id"]):
        raise HTTPException(status_code=401, detail="浏览器会话已被更新，请重新打开")
    return payload, account, runtime


@router.get("/browser-session/assets/{asset_path:path}", include_in_schema=False)
async def browser_session_asset(asset_path: str):
    if ".." in asset_path.split("/"):
        raise HTTPException(status_code=400, detail="invalid asset path")
    url = f"{settings.CONTENT_BROWSER_NOVNC_ASSET_URL.rstrip('/')}/{asset_path}"
    try:
        with urllib.request.urlopen(url, timeout=5) as upstream:
            body = upstream.read()
            content_type = upstream.headers.get_content_type()
    except (urllib.error.URLError, TimeoutError) as exc:
        raise HTTPException(status_code=503, detail="云端登录界面资源暂不可用") from exc
    return Response(body, media_type=content_type, headers={"Cache-Control": "private, max-age=3600"})


@router.get("/browser-session/{task_run_id}", response_class=HTMLResponse, include_in_schema=False)
async def browser_session_page(
    task_run_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    user = await get_request_user(db, request)
    ticket = request.cookies.get("content_browser_session") or ""
    if not user or not ticket:
        raise HTTPException(status_code=401, detail="请重新登录后打开账号会话")
    payload, _account, runtime = await _resolve_browser_session(
        task_run_id, ticket=ticket, user_id=user.id, db=db
    )
    password = session_vnc_password(str(payload["session_id"]))
    html = f"""<!doctype html><html><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>平台账号登录</title><style>html,body,#screen{{width:100%;height:100%;margin:0;background:#111;overflow:hidden}}#status{{position:fixed;top:12px;left:12px;z-index:2;padding:8px 12px;background:#fff;border-radius:6px;font:14px sans-serif}}</style></head><body><div id=\"status\">正在连接安全登录会话...</div><div id=\"screen\"></div><script type=\"module\">import RFB from '/api/v1/platform-accounts/browser-session/assets/core/rfb.js';const status=document.getElementById('status');const scheme=location.protocol==='https:'?'wss':'ws';const rfb=new RFB(document.getElementById('screen'),`${{scheme}}://${{location.host}}/api/v1/platform-accounts/browser-session/{task_run_id}/ws`,{{credentials:{{password:{json.dumps(password)}}}}});rfb.scaleViewport=true;rfb.resizeSession=false;rfb.qualityLevel=5;rfb.compressionLevel=2;rfb.addEventListener('connect',()=>status.remove());rfb.addEventListener('disconnect',e=>{{status.textContent=e.detail.clean?'登录会话已结束':'登录会话连接中断，请刷新重试';}});</script></body></html>"""
    return HTMLResponse(html, headers={"Cache-Control": "no-store", "X-Frame-Options": "DENY"})


@router.websocket("/browser-session/{task_run_id}/ws")
async def browser_session_websocket(websocket: WebSocket, task_run_id: uuid.UUID):
    token = websocket.cookies.get("od_access_token") or ""
    ticket = websocket.cookies.get("content_browser_session") or ""
    try:
        auth = decode_token(token)
        user_id = uuid.UUID(str(auth["user_id"]))
        async with async_session_factory() as db:
            user = await db.get(User, user_id)
            if not user or not user.is_active:
                raise ValueError("inactive user")
            payload, _account, runtime = await _resolve_browser_session(
                task_run_id, ticket=ticket, user_id=user_id, db=db
            )
    except Exception:
        await websocket.close(code=4401)
        return
    try:
        reader, writer = await asyncio.open_connection(
            settings.CONTENT_BROWSER_WORKER_HOST,
            int(runtime["vnc_port"]),
        )
    except OSError:
        await websocket.close(code=1013)
        return
    try:
        mark_browser_session_interactive(
            account_profile_ref(_account),
            task_run_id=str(task_run_id),
            expires_at=float(payload["exp"]),
        )
    except BrowserRuntimeError:
        writer.close()
        await writer.wait_closed()
        await websocket.close(code=4409)
        return
    await websocket.accept()
    absolute_deadline = float(payload["exp"])
    idle_seconds = max(60, int(settings.CONTENT_BROWSER_SESSION_IDLE_SECONDS))
    last_activity = time.time()
    last_binding_check = time.monotonic()
    try:
        while time.time() < absolute_deadline and time.time() - last_activity < idle_seconds:
            ws_task = asyncio.create_task(websocket.receive())
            tcp_task = asyncio.create_task(reader.read(65536))
            done, pending = await asyncio.wait(
                {ws_task, tcp_task}, timeout=15, return_when=asyncio.FIRST_COMPLETED
            )
            for item in pending:
                item.cancel()
            if time.monotonic() - last_binding_check >= 15:
                try:
                    async with async_session_factory() as db:
                        user = await db.get(User, user_id)
                        if not user or not user.is_active:
                            break
                        _payload, _account, refreshed_runtime = await _resolve_browser_session(
                            task_run_id, ticket=ticket, user_id=user_id, db=db
                        )
                        if str(refreshed_runtime.get("session_id")) != str(runtime.get("session_id")):
                            break
                except Exception:
                    break
                last_binding_check = time.monotonic()
            if not done:
                continue
            completed = done.pop()
            value = completed.result()
            last_activity = time.time()
            if completed is ws_task:
                if value.get("type") == "websocket.disconnect":
                    break
                data = value.get("bytes")
                if data is None and value.get("text") is not None:
                    data = value["text"].encode("utf-8")
                if data:
                    writer.write(data)
                    await writer.drain()
            else:
                if not value:
                    break
                await websocket.send_bytes(value)
    except (WebSocketDisconnect, ConnectionError, asyncio.CancelledError):
        pass
    finally:
        writer.close()
        await writer.wait_closed()
        try:
            await websocket.close()
        except RuntimeError:
            pass
        try:
            clear_browser_session_interactive(
                account_profile_ref(_account),
                task_run_id=str(task_run_id),
            )
        except Exception:
            pass


@router.get("/{account_id}", response_model=PlatformAccountResponse)
async def get_platform_account(
    account_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    svc = PlatformAccountService(db)
    account = await svc.get_account(account_id)
    await _ensure_account_access(db, request, account)
    return _account_response(account)


@router.patch("/{account_id}", response_model=PlatformAccountResponse)
async def update_platform_account(
    account_id: uuid.UUID,
    data: PlatformAccountUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    svc = PlatformAccountService(db)
    account = await svc.get_account(account_id)
    await _ensure_account_access(db, request, account)
    account = await svc.update_account(account_id, data)
    await db.commit()
    await db.refresh(account)
    return _account_response(account)


@router.post("/{account_id}/enable", response_model=PlatformAccountLifecycleResponse)
async def enable_platform_account(account_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db)):
    svc = PlatformAccountService(db)
    account = await svc.get_account(account_id)
    await _ensure_account_access(db, request, account)
    account = await svc.set_account_active(account_id, active=True)
    await db.commit()
    return PlatformAccountLifecycleResponse(id=account.id, is_active=True)


@router.post("/{account_id}/disable", response_model=PlatformAccountLifecycleResponse)
async def disable_platform_account(account_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db)):
    svc = PlatformAccountService(db)
    account = await svc.get_account(account_id)
    await _ensure_account_access(db, request, account)
    account = await svc.set_account_active(account_id, active=False)
    stop_browser_session(account_profile_ref(account))
    await db.commit()
    return PlatformAccountLifecycleResponse(id=account.id, is_active=False)


@router.post("/{account_id}/login", response_model=PlatformAccountTaskResponse, status_code=201)
async def login_platform_account(
    account_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    return await _submit_account_task(account_id, "login", request, db)


@router.post("/{account_id}/verify", response_model=PlatformAccountTaskResponse, status_code=201)
async def verify_platform_account(
    account_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    return await _submit_account_task(account_id, "verify", request, db)


@router.delete("/{account_id}", response_model=PlatformAccountTaskResponse, status_code=202)
async def delete_platform_account(
    account_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    svc = PlatformAccountService(db)
    account = await svc.get_account(account_id)
    await _ensure_account_access(db, request, account)
    await svc.set_account_active(account_id, active=False)
    task = await svc.submit_account_task(account, action="cleanup")
    await db.commit()
    await db.refresh(task)
    return _task_response(task, account)


async def _submit_account_task(
    account_id: uuid.UUID,
    action: PlatformAccountTaskAction,
    request: Request,
    db: AsyncSession,
) -> PlatformAccountTaskResponse:
    svc = PlatformAccountService(db)
    account = await svc.get_account(account_id)
    await _ensure_account_access(db, request, account)
    user = await get_request_user(db, request)
    task = await svc.submit_account_task(
        account,
        action=action,
        requested_by_user_id=user.id if user else None,
    )
    await db.commit()
    await db.refresh(task)
    await db.refresh(account)
    return _task_response(task, account)
