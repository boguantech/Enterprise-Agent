from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.exceptions import ConflictError, NotFoundError
from app.infrastructure.platform_account_repo import PlatformAccountRepository
from app.models.platform_account import PlatformAccount
from app.models.task_run import TaskRun
from app.models.publishing_job import PublishingJob
from app.schemas.platform_account import (
    PlatformAccountCreate,
    PlatformAccountPermissions,
    PlatformAccountTaskAction,
    PlatformAccountTaskParams,
    PlatformAccountUpdate,
)
from app.schemas.publishing_executor import PublishLastError


class PlatformAccountService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = PlatformAccountRepository(session)

    async def create_account(
        self,
        data: PlatformAccountCreate,
        *,
        workspace_id: uuid.UUID,
    ) -> PlatformAccount:
        payload = {
            "workspace_id": workspace_id,
            "platform": str(data.platform),
            "account_name": data.account_name.strip(),
            "remote_account_id": None,
            "auth_type": "browser_profile",
            "credentials": None,
            "credential_meta": {
                "schema_version": "content.platform-account.opencli.v1",
                "login_status": "not_started",
            },
            "permissions_json": PlatformAccountPermissions(
                allowed_modes=["draft"],
                can_read_metrics=False,
                remote_id_required=True,
            ).model_dump(mode="json"),
            "is_active": True,
        }
        if not payload["account_name"]:
            raise ConflictError("platform account name is required")
        await self._ensure_unique_account_name(
            workspace_id=workspace_id,
            platform=payload["platform"],
            account_name=payload["account_name"],
        )
        return await self.repo.create(**payload)

    async def list_accounts(
        self,
        workspace_id: uuid.UUID | None,
        *,
        platform: str | None = None,
        is_active: bool | None = None,
    ) -> list[PlatformAccount]:
        return await self.repo.list_by_workspace(
            workspace_id,
            platform=platform,
            is_active=is_active,
        )

    async def get_account(self, account_id: uuid.UUID) -> PlatformAccount:
        account = await self.repo.get_by_id(account_id)
        if account is None:
            raise NotFoundError("PlatformAccount", str(account_id))
        return account

    async def update_account(
        self,
        account_id: uuid.UUID,
        data: PlatformAccountUpdate,
    ) -> PlatformAccount:
        account = await self.get_account(account_id)
        payload = {"account_name": data.account_name.strip()}
        if "account_name" in payload and payload["account_name"] is not None:
            payload["account_name"] = str(payload["account_name"]).strip()
            if not payload["account_name"]:
                raise ConflictError("platform account name is required")
            await self._ensure_unique_account_name(
                workspace_id=account.workspace_id,
                platform=str(account.platform),
                account_name=payload["account_name"],
                exclude_account_id=account.id,
            )
        return await self.repo.update(account, **payload)

    async def set_account_active(self, account_id: uuid.UUID, *, active: bool) -> PlatformAccount:
        account = await self.get_account(account_id)
        account.is_active = active
        if not active:
            account.last_verified_at = None
        await self.session.flush()
        return account

    async def _ensure_unique_account_name(
        self,
        *,
        workspace_id: uuid.UUID,
        platform: str,
        account_name: str,
        exclude_account_id: uuid.UUID | None = None,
    ) -> None:
        existing = await self.repo.get_by_workspace_platform_name(workspace_id, platform, account_name)
        if existing is not None and existing.id != exclude_account_id:
            raise ConflictError("同一平台已存在同名账号")

    async def delete_account(self, account_id: uuid.UUID) -> None:
        account = await self.get_account(account_id)
        jobs = (await self.session.execute(select(PublishingJob).where(PublishingJob.workspace_id == account.workspace_id))).scalars().all()
        for job in jobs:
            refs = dict(job.remote_refs or {})
            external = refs.get("external_execution")
            if not isinstance(external, dict) or str(external.get("platform_account_id") or "") != str(account.id):
                continue
            external = dict(external)
            external["availability"] = "unavailable"
            external["availability_reason"] = "platform_account_deleted"
            external["availability_observed_at"] = datetime.now(timezone.utc).isoformat()
            refs["external_execution"] = external
            job.remote_refs = refs
        await self.repo.delete(account)

    async def submit_account_task(
        self,
        account: PlatformAccount,
        *,
        action: PlatformAccountTaskAction,
        requested_by_user_id: uuid.UUID | None = None,
    ) -> TaskRun:
        if not account.is_active and action != "cleanup":
            raise ConflictError("platform account is inactive")

        params = PlatformAccountTaskParams(
            workspace_id=account.workspace_id,
            platform_account_id=account.id,
            platform=account.platform,
            action=action,
            requested_by_user_id=requested_by_user_id,
        )
        from app.application.task_service import enqueue_task

        return await enqueue_task(
            self.session,
            task_type=f"platform.account.{action}",
            entity_type="platform_account",
            entity_id=account.id,
            params=params.model_dump(mode="json"),
            unique_key=f"platform.account.{action}:{account.id}",
            max_attempts=1,
        )

    async def get_account_task(self, task_run_id: uuid.UUID) -> TaskRun:
        task = await self.session.get(TaskRun, task_run_id)
        if task is None:
            raise NotFoundError("TaskRun", str(task_run_id))
        return task

    async def record_account_task_success(
        self,
        account_id: uuid.UUID,
        *,
        action: PlatformAccountTaskAction,
        task_run_id: uuid.UUID,
        credential_meta: dict[str, Any] | None = None,
        status_summary: str | None = None,
    ) -> PlatformAccount:
        account = await self.get_account(account_id)
        now = datetime.now(timezone.utc)
        meta = dict(account.credential_meta or {})
        if credential_meta:
            meta.update(credential_meta)
        meta[f"last_{action}_task_id"] = str(task_run_id)
        meta[f"last_{action}_at"] = now.isoformat()
        if status_summary:
            meta[f"last_{action}_summary"] = status_summary
        account.credential_meta = meta
        if action == "verify":
            account.last_verified_at = now
        account.last_error = None
        await self.session.flush()
        return account

    async def record_account_task_failure(
        self,
        account_id: uuid.UUID,
        error: PublishLastError | dict[str, Any],
    ) -> PlatformAccount:
        account = await self.get_account(account_id)
        parsed = error if isinstance(error, PublishLastError) else PublishLastError.model_validate(error)
        account.last_error = parsed.model_dump(mode="json")
        if parsed.error_code in {"PLATFORM_ACCOUNT_VERIFY_FAILED", "PLATFORM_ACCOUNT_SESSION_EXPIRED"}:
            account.last_verified_at = None
        await self.session.flush()
        return account


def _dump_permissions(value: PlatformAccountPermissions | dict[str, Any] | None) -> dict[str, Any]:
    if value is None:
        return PlatformAccountPermissions().model_dump(mode="json")
    if isinstance(value, PlatformAccountPermissions):
        return value.model_dump(mode="json")
    return PlatformAccountPermissions.model_validate(value).model_dump(mode="json")


def _normalize_credentials(
    *,
    platform: str,
    auth_type: str,
    credentials: dict[str, str] | None,
) -> dict[str, str] | None:
    if credentials is None:
        return None
    normalized = dict(credentials)
    if platform == "wechat_official_account" and auth_type == "api_token":
        appid = str(normalized.get("appid") or normalized.get("app_id") or "").strip()
        appsecret = str(normalized.get("appsecret") or normalized.get("app_secret") or "").strip()
        if appid:
            normalized["appid"] = appid
        if appsecret:
            normalized["appsecret"] = appsecret
    return normalized


def _validate_account_credentials(
    *,
    platform: str,
    auth_type: str,
    credentials: dict[str, Any] | None,
) -> None:
    if auth_type != "api_token":
        return
    if platform != "wechat_official_account":
        raise ConflictError("api_token platform accounts are only supported for WeChat Official Account")
    appid = str((credentials or {}).get("appid") or (credentials or {}).get("app_id") or "").strip()
    appsecret = str((credentials or {}).get("appsecret") or (credentials or {}).get("app_secret") or "").strip()
    if not appid or not appsecret:
        raise ConflictError("WeChat api_token credentials require appid/appsecret")
