from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from sqlalchemy import select

from app.models.workspace_feishu_config import WorkspaceFeishuConfig
from app.models.publishing_job import PublishingJob

FEISHU_API_BASE = "https://open.feishu.cn/open-apis"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class FeishuApprovalError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        retryable: bool = True,
        raw_response: Any = None,
    ) -> None:
        super().__init__(message)
        self.retryable = retryable
        self.raw_response = raw_response


class FeishuApprovalService:
    _token_cache: dict[tuple[str, str, str], str] = {}
    _token_expires_at: dict[tuple[str, str, str], datetime] = {}
    _token_locks: dict[tuple[str, str, str], asyncio.Lock] = {}
    _shared_client: httpx.AsyncClient | None = None

    def __init__(self, session=None, client: httpx.AsyncClient | None = None) -> None:
        self._session = session
        self._client = client

    @classmethod
    def reset_token_cache(cls) -> None:
        cls._token_cache.clear()
        cls._token_expires_at.clear()
        cls._token_locks.clear()

    @classmethod
    def _get_lock(cls, cache_key: tuple[str, str, str]) -> asyncio.Lock:
        lock = cls._token_locks.get(cache_key)
        if lock is None:
            lock = asyncio.Lock()
            cls._token_locks[cache_key] = lock
        return lock

    @classmethod
    def _get_shared_client(cls) -> httpx.AsyncClient:
        if cls._shared_client is None:
            cls._shared_client = httpx.AsyncClient(timeout=15.0)
        return cls._shared_client

    async def _get_active_config(self, workspace_id) -> WorkspaceFeishuConfig:
        if self._session is None:
            raise FeishuApprovalError(
                "Feishu approval service requires a database session for workspace-scoped credentials",
                retryable=False,
            )
        result = await self._session.execute(
            select(WorkspaceFeishuConfig).where(WorkspaceFeishuConfig.workspace_id == workspace_id)
        )
        config = result.scalar_one_or_none()
        if config is None or not config.is_active:
            raise FeishuApprovalError("Current workspace has not configured a Feishu app", retryable=False)
        if not str(config.app_id or "").strip() or not str(config.app_secret or "").strip():
            raise FeishuApprovalError("Current workspace Feishu app credentials are incomplete", retryable=False)
        return config

    async def _get_tenant_access_token(self, workspace_id) -> str:
        config = await self._get_active_config(workspace_id)
        app_id = str(config.app_id or "").strip()
        app_secret = str(config.app_secret or "").strip()
        cache_key = (str(config.workspace_id), app_id, app_secret)

        now = _utcnow()
        cached = self._token_cache.get(cache_key)
        expires_at = self._token_expires_at.get(cache_key)
        if cached and expires_at and expires_at > now:
            return cached

        async with self._get_lock(cache_key):
            now = _utcnow()
            cached = self._token_cache.get(cache_key)
            expires_at = self._token_expires_at.get(cache_key)
            if cached and expires_at and expires_at > now:
                return cached

            payload = await self._request_json(
                "POST",
                f"{FEISHU_API_BASE}/auth/v3/tenant_access_token/internal",
                headers={"Content-Type": "application/json; charset=utf-8"},
                json_body={
                    "app_id": app_id,
                    "app_secret": app_secret,
                },
            )
            token = str(payload.get("tenant_access_token") or "").strip()
            expire_seconds = int(payload.get("expire") or 0)
            if not token or expire_seconds <= 0:
                raise FeishuApprovalError(
                    "Feishu tenant_access_token response is missing token or expiry",
                    raw_response=payload,
                )

            self.__class__._token_cache[cache_key] = token
            self.__class__._token_expires_at[cache_key] = now + timedelta(
                seconds=max(expire_seconds - 60, 60)
            )
            return token

    async def refresh_tenant_access_token(self, workspace_id) -> str:
        config = await self._get_active_config(workspace_id)
        cache_key = (
            str(config.workspace_id),
            str(config.app_id or "").strip(),
            str(config.app_secret or "").strip(),
        )
        self.__class__._token_cache.pop(cache_key, None)
        self.__class__._token_expires_at.pop(cache_key, None)
        return await self._get_tenant_access_token(workspace_id)

    async def list_approval_definitions(self, *, workspace_id, page_size: int = 50) -> list[dict[str, Any]]:
        token = await self._get_tenant_access_token(workspace_id)
        payload = await self._request_json(
            "GET",
            f"{FEISHU_API_BASE}/approval/v4/approvals",
            headers={"Authorization": f"Bearer {token}"},
            params={"page_size": max(1, min(page_size, 100)), "locale": "zh-CN"},
        )
        data = payload.get("data") or {}
        items = data.get("approval_list") or data.get("items") or []
        results: list[dict[str, Any]] = []
        for item in items if isinstance(items, list) else []:
            code = str(item.get("approval_code") or item.get("code") or "").strip()
            name = _pick_i18n_text(
                item.get("approval_name") or item.get("name"),
                item.get("i18n_resources"),
            ) or code
            if code:
                results.append({"approval_code": code, "approval_name": name, "form_schema": []})
        return results

    async def get_approval_definition(self, *, workspace_id, approval_code: str) -> dict[str, Any]:
        if not str(approval_code or "").strip():
            raise FeishuApprovalError("请选择飞书审批定义", retryable=False)
        token = await self._get_tenant_access_token(workspace_id)
        payload = await self._request_json(
            "GET",
            f"{FEISHU_API_BASE}/approval/v4/approvals/{approval_code}",
            headers={"Authorization": f"Bearer {token}"},
            params={"locale": "zh-CN"},
        )
        data = payload.get("data") or {}
        name = _pick_i18n_text(
            data.get("approval_name") or data.get("name"),
            data.get("i18n_resources"),
        ) or approval_code
        form_schema = _normalize_approval_form_schema(data)
        required_fields = [field for field in form_schema if field.get("required")]
        return {
            "approval_code": str(data.get("approval_code") or approval_code),
            "approval_name": name,
            "form_schema": form_schema,
            "required_field_count": len(required_fields),
            "requires_node_approver": _definition_requires_node_approver(
                {**data, "form_schema": form_schema}
            ),
        }

    async def list_users(self, *, workspace_id, query: str | None = None, page_size: int = 50) -> list[dict[str, Any]]:
        token = await self._get_tenant_access_token(workspace_id)
        payload = await self._request_json(
            "GET",
            f"{FEISHU_API_BASE}/contact/v3/users",
            headers={"Authorization": f"Bearer {token}"},
            params={
                "page_size": max(1, min(page_size, 100)),
                "user_id_type": "open_id",
                "department_id_type": "open_department_id",
            },
        )
        data = payload.get("data") or {}
        items = data.get("items") or []
        users = [_normalize_user(item) for item in items if isinstance(item, dict)]
        text = str(query or "").strip().lower()
        if text:
            users = [
                u for u in users
                if text in (u.get("name") or "").lower()
                or text in (u.get("open_id") or "").lower()
                or text in (u.get("user_id") or "").lower()
            ]
        return users

    async def list_departments(
        self,
        *,
        workspace_id,
        parent_department_id: str = "0",
        page_size: int = 50,
    ) -> list[dict[str, Any]]:
        token = await self._get_tenant_access_token(workspace_id)
        payload = await self._request_json(
            "GET",
            f"{FEISHU_API_BASE}/contact/v3/departments/{parent_department_id}/children",
            headers={"Authorization": f"Bearer {token}"},
            params={
                "page_size": max(1, min(page_size, 100)),
                "department_id_type": "open_department_id",
            },
        )
        data = payload.get("data") or {}
        items = data.get("items") or []
        return [_normalize_department(item) for item in items if isinstance(item, dict)]

    async def check_channel(self, channel) -> dict[str, Any]:
        auth_config = dict(channel.auth_config or {})
        approval_code = str(auth_config.get("approval_code") or "").strip()
        await self.refresh_tenant_access_token(channel.workspace_id)
        definition = await self.get_approval_definition(
            workspace_id=channel.workspace_id,
            approval_code=approval_code,
        )
        required_fields = [
            field for field in (definition.get("form_schema") or [])
            if isinstance(field, dict) and field.get("required")
        ]
        return {
            "ok": True,
            "approval_code": definition["approval_code"],
            "approval_name": definition["approval_name"],
            "form_field_count": len(definition.get("form_schema") or []),
            "required_field_count": len(required_fields),
            "requires_node_approver": bool(definition.get("requires_node_approver")),
        }

    async def search_approval_tasks(
        self,
        *,
        workspace_id,
        approval_code: str,
        instance_code: str,
        user_id: str,
        user_id_type: str = "open_id",
        page_size: int = 20,
    ) -> list[dict[str, Any]]:
        token = await self._get_tenant_access_token(workspace_id)
        payload = await self._request_json(
            "POST",
            f"{FEISHU_API_BASE}/approval/v4/tasks/search",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json; charset=utf-8",
            },
            params={
                "user_id_type": user_id_type,
                "page_size": max(1, min(page_size, 100)),
            },
            json_body={
                "user_id": user_id,
                "approval_code": approval_code,
                "instance_code": instance_code,
            },
        )
        data = payload.get("data") or {}
        items = data.get("tasks") or data.get("items") or []
        return [item for item in items if isinstance(item, dict)]

    async def approve_approval_task(
        self,
        *,
        workspace_id,
        approval_code: str,
        instance_code: str,
        task_id: str,
        user_id: str,
        user_id_type: str = "open_id",
        comment: str = "OK",
    ) -> dict[str, Any]:
        token = await self._get_tenant_access_token(workspace_id)
        return await self._request_json(
            "POST",
            f"{FEISHU_API_BASE}/approval/v4/tasks/approve",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json; charset=utf-8",
            },
            params={"user_id_type": user_id_type},
            json_body={
                "approval_code": approval_code,
                "instance_code": instance_code,
                "task_id": task_id,
                "user_id": user_id,
                "comment": comment,
            },
        )

    async def create_approval_instance(
        self,
        *,
        workspace_id,
        approval_code: str,
        form: list[dict[str, Any]],
        open_id: str | None = None,
        user_id: str | None = None,
        department_id: str | None = None,
        node_approver_open_id_list: list[dict[str, Any]] | None = None,
        node_approver_user_id_list: list[dict[str, Any]] | None = None,
        title: str | None = None,
        title_display_method: int = 1,
        uuid_value: str | None = None,
    ) -> dict[str, Any]:
        if not approval_code:
            raise FeishuApprovalError("Feishu approval requires auth_config.approval_code", retryable=False)
        if not open_id and not user_id:
            raise FeishuApprovalError(
                "Feishu approval requires auth_config.open_id or auth_config.user_id",
                retryable=False,
            )
        if not form:
            raise FeishuApprovalError("Feishu approval form payload cannot be empty", retryable=False)

        body: dict[str, Any] = {
            "approval_code": approval_code,
            "form": json.dumps(form, ensure_ascii=False, separators=(",", ":")),
        }
        if user_id:
            body["user_id"] = user_id
        if open_id:
            body["open_id"] = open_id
        if department_id:
            body["department_id"] = department_id
        if node_approver_open_id_list:
            body["node_approver_open_id_list"] = node_approver_open_id_list
        if node_approver_user_id_list:
            body["node_approver_user_id_list"] = node_approver_user_id_list
        if uuid_value:
            body["uuid"] = uuid_value
        if title:
            body["title"] = "@i18n@1"
            body["title_display_method"] = title_display_method
            body["i18n_resources"] = [
                {
                    "locale": "zh-CN",
                    "is_default": True,
                    "texts": [{"key": "@i18n@1", "value": title}],
                }
            ]

        token = await self._get_tenant_access_token(workspace_id)
        payload = await self._request_json(
            "POST",
            f"{FEISHU_API_BASE}/approval/v4/instances",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json; charset=utf-8",
            },
            json_body=body,
        )
        data = payload.get("data") or {}
        instance_code = str(data.get("instance_code") or "").strip()
        if not instance_code:
            raise FeishuApprovalError(
                "Feishu approval create response is missing instance_code",
                raw_response=payload,
            )
        return {
            "instance_code": instance_code,
            "raw_response": payload,
        }

    async def poll_approval_status(self, *, workspace_id, instance_code: str) -> str:
        if not instance_code:
            raise FeishuApprovalError("instance_code is required", retryable=False)
        token = await self._get_tenant_access_token(workspace_id)
        payload = await self._request_json(
            "GET",
            f"{FEISHU_API_BASE}/approval/v4/instances/{instance_code}",
            headers={"Authorization": f"Bearer {token}"},
            params={"locale": "zh-CN"},
        )
        data = payload.get("data") or {}
        status = str(data.get("status") or "").strip().upper()
        if not status:
            raise FeishuApprovalError(
                "Feishu approval detail response is missing status",
                raw_response=payload,
            )
        return status

    async def _request_json(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        response = await self._request(
            method,
            url,
            headers=headers,
            json_body=json_body,
            params=params,
        )
        raw_text = response.text
        try:
            payload = response.json()
        except Exception as exc:
            raise FeishuApprovalError(
                f"Feishu API returned non-JSON response for {url}",
                retryable=response.status_code >= 500,
                raw_response=raw_text,
            ) from exc

        if response.status_code < 200 or response.status_code >= 300:
            code = int(payload.get("code") or 0)
            message = str(payload.get("msg") or response.status_code)
            if code:
                raise FeishuApprovalError(
                    _humanize_feishu_error(code, message),
                    retryable=response.status_code >= 500,
                    raw_response=payload,
                )
            raise FeishuApprovalError(
                f"Feishu API {response.status_code}: {raw_text[:300]}",
                retryable=response.status_code >= 500,
                raw_response=payload,
            )

        if int(payload.get("code") or 0) != 0:
            code = int(payload.get("code") or 0)
            message = str(payload.get("msg") or code)
            raise FeishuApprovalError(
                _humanize_feishu_error(code, message),
                retryable=code in {1395001},
                raw_response=payload,
            )
        return payload

    async def _request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> httpx.Response:
        if self._client is not None:
            return await self._client.request(
                method,
                url,
                headers=headers,
                json=json_body,
                params=params,
            )
        return await self._get_shared_client().request(
            method,
            url,
            headers=headers,
            json=json_body,
            params=params,
        )


async def sync_pending_feishu_approvals(session) -> int:
    result = await session.execute(
        select(PublishingJob).where(
            PublishingJob.approval_status == "pending",
            PublishingJob.feishu_approval_instance_code.isnot(None),
        )
    )
    jobs = list(result.scalars().all())
    if not jobs:
        return 0

    poller = FeishuApprovalService(session=session)
    for job in jobs:
        status = await poller.poll_approval_status(
            workspace_id=job.workspace_id,
            instance_code=job.feishu_approval_instance_code or "",
        )
        await apply_polled_status(session, job, status)
    return len(jobs)


async def apply_polled_status(session, job: PublishingJob, status: str) -> None:
    normalized = str(status or "").strip().upper()
    refs = dict(job.remote_refs or {})
    approval_ref = dict(refs.get("approval") or {})
    approval_ref.update(
        {
            "instance_code": job.feishu_approval_instance_code,
            "status": normalized,
            "polled_at": _utcnow().isoformat(),
        }
    )
    refs["approval"] = approval_ref
    job.remote_refs = refs

    if normalized == "APPROVED" and job.approval_status != "confirmed":
        job.approval_status = "confirmed"
        job.confirmed_at = job.confirmed_at or _utcnow()
        if job.dispatch_channel_id and job.dispatch_status == "not_requested":
            job.dispatch_status = "queued"
            from app.application.task_service import enqueue_publish_dispatch_delivery

            await enqueue_publish_dispatch_delivery(session, job.id)
    elif normalized == "REJECTED" and job.approval_status != "rejected":
        job.approval_status = "rejected"

    from app.application.publishing_service import PublishingService

    await PublishingService(session)._refresh_compat_fields(job)
    await session.flush()


def _humanize_feishu_error(code: int, message: str) -> str:
    text = str(message or "").strip()
    lower = text.lower()
    if code in {99991663, 99991664, 99991665} or "token" in lower:
        return f"飞书凭据无效或已过期，请检查应用 App ID / Secret 并重新发布应用（{code}: {text}）"
    if code in {99991668, 99991672} or "permission" in lower or "scope" in lower:
        return f"飞书应用权限不足，请在飞书开放平台开通审批、通讯录或消息权限后重新发布（{code}: {text}）"
    if code in {1390001, 1390002, 1390003} or "approval" in lower:
        return f"飞书审批配置不可用，请确认审批定义已发布且审批编码正确（{code}: {text}）"
    if code in {1395006} or "validate form" in lower:
        return f"飞书审批表单校验失败，请重新选择审批定义并保存通道，确认必填字段已自动映射（{code}: {text}）"
    return f"飞书接口返回错误 {code}: {text}"


def _pick_i18n_text(value: Any, resources: Any = None) -> str:
    if isinstance(value, str):
        text = value.strip()
        if text.startswith("@i18n@"):
            return _lookup_i18n_resource(text, resources) or text
        return text
    if isinstance(value, dict):
        for key in ("zh_cn", "zh-CN", "zh_cn_value", "default", "en_us", "en-US"):
            text = _pick_i18n_text(value.get(key), resources)
            if text:
                return text
    if isinstance(value, list):
        for item in value:
            text = _pick_i18n_text(item, resources)
            if text:
                return text
    return ""


def _lookup_i18n_resource(key: str, resources: Any) -> str:
    for resource in resources if isinstance(resources, list) else []:
        if not isinstance(resource, dict):
            continue
        texts = resource.get("texts") or []
        for item in texts if isinstance(texts, list) else []:
            if not isinstance(item, dict):
                continue
            if str(item.get("key") or "").strip() == key:
                text = str(item.get("value") or "").strip()
                if text:
                    return text
    return ""


def _normalize_approval_form_schema(data: dict[str, Any]) -> list[dict[str, Any]]:
    raw = data.get("form") or data.get("form_definition") or data.get("widgets") or []
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            raw = []
    if isinstance(raw, dict):
        raw = raw.get("widget_list") or raw.get("widgets") or raw.get("items") or []
    fields: list[dict[str, Any]] = []
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict):
            continue
        field_id = str(
            item.get("id")
            or item.get("field_id")
            or item.get("custom_id")
            or item.get("widget_id")
            or ""
        ).strip()
        if not field_id:
            continue
        fields.append(
            {
                "id": field_id,
                "custom_id": str(item.get("custom_id") or "").strip() or None,
                "name": _pick_i18n_text(item.get("name") or item.get("title") or item.get("label")),
                "type": str(item.get("type") or item.get("component_type") or "input").strip() or "input",
                "required": bool(item.get("required") or item.get("is_required")),
            }
        )
    return fields


def _definition_requires_node_approver(definition: dict[str, Any]) -> bool:
    # Feishu only requires node approver lists for approval definitions that
    # contain launch-time approver selection nodes. The public v4 definition
    # response shape varies between tenants, so keep this as a conservative
    # marker parser and let normal fixed/auto-pass flows stay simple.
    node_sources = []
    raw = definition.get("node_list") or definition.get("approval_node_list")
    if isinstance(raw, list):
        node_sources.extend(raw)
    for field in definition.get("form_schema") or []:
        if isinstance(field, dict):
            node_sources.append(field)
    for node in node_sources:
        if not isinstance(node, dict):
            continue
        haystack = json.dumps(node, ensure_ascii=False).lower()
        if any(token in haystack for token in (
            "node_approver",
            "approver_select",
            "choose_approver",
            "发起人自选",
            "自选审批人",
        )):
            return True
    return False


def _normalize_user(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "open_id": str(item.get("open_id") or "").strip() or None,
        "user_id": str(item.get("user_id") or item.get("employee_id") or "").strip() or None,
        "name": str(item.get("name") or item.get("en_name") or item.get("nickname") or "").strip(),
        "department_ids": [
            str(v) for v in (item.get("department_ids") or []) if str(v or "").strip()
        ],
    }


def _normalize_department(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "department_id": str(
            item.get("open_department_id")
            or item.get("department_id")
            or item.get("id")
            or ""
        ).strip(),
        "name": str(item.get("name") or item.get("i18n_name") or "").strip(),
    }
