from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import shutil
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.application.platform_account_handoff_service import BrowserHandoffError, BrowserHandoffService
from app.application.platform_account_handoff_service import target_url_for_platform
from app.application.platform_account_runtime import (
    BrowserRuntimeError,
    acquire_account_task_lock,
    account_profile_ref,
    ensure_browser_session,
    opencli_environment,
    stop_browser_session,
)
from app.application.platform_account_service import PlatformAccountService
from app.config import settings
from app.models.platform_account import PlatformAccount
from app.models.task_run import TaskRun
from app.schemas.platform_account import PlatformAccountTaskAction, PlatformAccountTaskParams
from app.schemas.publishing_executor import PublishLastError


@dataclass
class PlatformAccountTaskResult:
    ok: bool
    status_summary: str
    credential_meta: dict[str, Any] | None = None
    error_code: str | None = None
    retryable: bool = False


class PlatformAccountTaskRunner:
    async def run(
        self,
        *,
        action: PlatformAccountTaskAction,
        account: PlatformAccount,
        task_run: TaskRun,
    ) -> PlatformAccountTaskResult:
        raise NotImplementedError


class DisabledPlatformAccountTaskRunner(PlatformAccountTaskRunner):
    async def run(
        self,
        *,
        action: PlatformAccountTaskAction,
        account: PlatformAccount,
        task_run: TaskRun,
    ) -> PlatformAccountTaskResult:
        return PlatformAccountTaskResult(
            ok=False,
            status_summary="平台账号浏览器执行服务尚未配置",
            error_code="PLATFORM_ACCOUNT_TASK_NOT_CONFIGURED",
            retryable=False,
        )


class RealPlatformAccountTaskRunner(PlatformAccountTaskRunner):
    async def run(
        self,
        *,
        action: PlatformAccountTaskAction,
        account: PlatformAccount,
        task_run: TaskRun,
    ) -> PlatformAccountTaskResult:
        if account.auth_type == "api_token":
            return await self._run_api_token_task(action=action, account=account, task_run=task_run)
        return await self._run_browser_profile_task(action=action, account=account, task_run=task_run)

    async def _run_browser_profile_task(
        self,
        *,
        action: PlatformAccountTaskAction,
        account: PlatformAccount,
        task_run: TaskRun,
    ) -> PlatformAccountTaskResult:
        now = datetime.now(timezone.utc).isoformat()
        profile_ref = _browser_profile_ref(account)
        if action == "login":
            try:
                ensure_browser_session(profile_ref, target_url=target_url_for_platform(str(account.platform)))
                handoff = BrowserHandoffService().build_handoff(
                    account=account,
                    task_run=task_run,
                    browser_profile=profile_ref,
                )
            except (BrowserHandoffError, BrowserRuntimeError) as exc:
                return PlatformAccountTaskResult(
                    ok=False,
                    status_summary=str(exc),
                    error_code="BROWSER_RUNTIME_NOT_READY",
                    retryable=True,
                )
            return PlatformAccountTaskResult(
                ok=True,
                status_summary="安全登录会话已准备，请完成扫码登录后验证账号",
                credential_meta={
                    "browser_profile": profile_ref,
                    "login_status": "handoff_ready",
                    "browser_profile_status": "login_required",
                    "browser_handoff": handoff,
                    "last_task_run_id": str(task_run.id),
                    "last_task_action": action,
                    "last_task_at": now,
                },
            )

        from app.application.publishing_executor_service import _parse_command_payload, _run_command

        commands = _verify_commands_for_platform(account.platform)
        if not commands:
            return PlatformAccountTaskResult(
                ok=False,
                status_summary=f"browser profile verification is not supported for {account.platform}",
                error_code="PLATFORM_ACCOUNT_VERIFY_UNSUPPORTED",
                retryable=False,
            )
        try:
            ensure_browser_session(profile_ref)
            command_env = opencli_environment(profile_ref)
        except BrowserRuntimeError as exc:
            return PlatformAccountTaskResult(
                ok=False,
                status_summary=str(exc),
                error_code="BROWSER_RUNTIME_NOT_READY",
                retryable=True,
            )
        platform_identity: str | None = None
        for command in commands:
            raw = await _run_command(
                command,
                timeout=settings.CONTENT_EXECUTOR_COMMAND_TIMEOUT_SECONDS,
                env=command_env,
            )
            if raw.returncode != 0:
                return PlatformAccountTaskResult(
                    ok=False,
                    status_summary="平台登录状态验证失败，请重新打开登录会话后扫码",
                    error_code="PLATFORM_ACCOUNT_VERIFY_FAILED",
                    retryable=True,
                )
            platform_identity = platform_identity or _extract_platform_identity(_parse_command_payload(raw.stdout))
        return PlatformAccountTaskResult(
            ok=True,
            status_summary="平台账号验证通过",
                credential_meta={
                    "browser_profile": profile_ref,
                    "login_status": "verified",
                    "browser_profile_status": "verified",
                    "platform_identity": platform_identity,
                    "last_task_run_id": str(task_run.id),
                "last_task_action": action,
                "last_task_at": now,
            },
        )

    async def _run_api_token_task(
        self,
        *,
        action: PlatformAccountTaskAction,
        account: PlatformAccount,
        task_run: TaskRun,
    ) -> PlatformAccountTaskResult:
        now = datetime.now(timezone.utc).isoformat()
        if account.platform != "wechat_official_account":
            return PlatformAccountTaskResult(
                ok=False,
                status_summary=f"api_token verification is not supported for {account.platform}",
                error_code="PLATFORM_ACCOUNT_API_TOKEN_UNSUPPORTED",
                retryable=False,
            )
        credentials = account.credentials if isinstance(account.credentials, dict) else {}
        appid = str(credentials.get("appid") or credentials.get("app_id") or "").strip()
        appsecret = str(credentials.get("appsecret") or credentials.get("app_secret") or "").strip()
        if not appid or not appsecret:
            return PlatformAccountTaskResult(
                ok=False,
                status_summary="WeChat api_token credentials require appid/appsecret",
                error_code="PLATFORM_ACCOUNT_CREDENTIALS_INCOMPLETE",
                retryable=False,
            )
        if action == "login":
            return PlatformAccountTaskResult(
                ok=True,
                status_summary="api_token account does not require browser login; use verify to validate the token",
                credential_meta={
                    "api_token_status": "pending_verify",
                    "last_task_run_id": str(task_run.id),
                    "last_task_action": action,
                    "last_task_at": now,
                },
            )
        try:
            from app.application.publishing_executor_service import _wechat_api_get

            payload = await _to_thread_compat(
                _wechat_api_get,
                "/token",
                {
                    "grant_type": "client_credential",
                    "appid": appid,
                    "secret": appsecret,
                },
            )
        except Exception as exc:
            return PlatformAccountTaskResult(
                ok=False,
                status_summary=str(exc),
                error_code="PLATFORM_ACCOUNT_VERIFY_FAILED",
                retryable=True,
            )
        if not str(payload.get("access_token") or "").strip():
            return PlatformAccountTaskResult(
                ok=False,
                status_summary=f"WeChat token response did not include access_token: {payload}",
                error_code="PLATFORM_ACCOUNT_VERIFY_FAILED",
                retryable=True,
            )
        return PlatformAccountTaskResult(
            ok=True,
            status_summary="WeChat api_token verified",
            credential_meta={
                "api_token_status": "verified",
                "last_task_run_id": str(task_run.id),
                "last_task_action": action,
                "last_task_at": now,
            },
        )


class PlatformAccountTaskService:
    def __init__(
        self,
        session: AsyncSession,
        runner: PlatformAccountTaskRunner | None = None,
    ):
        self.session = session
        self.runner = runner or _default_runner()

    async def handle_task(self, task_run: TaskRun) -> None:
        params = PlatformAccountTaskParams.model_validate(task_run.params or {})
        account_svc = PlatformAccountService(self.session)
        account = await account_svc.get_account(params.platform_account_id)
        await acquire_account_task_lock(self.session, account)
        if params.action == "cleanup":
            profile_ref = account_profile_ref(account)
            stop_browser_session(profile_ref)
            try:
                shutil.rmtree(Path(profile_ref))
            except FileNotFoundError:
                pass
            except OSError as exc:
                raise RuntimeError("账号已停用，但登录数据清理尚未完成") from exc
            await account_svc.delete_account(account.id)
            return
        result = await self.runner.run(action=params.action, account=account, task_run=task_run)
        if result.ok:
            await account_svc.record_account_task_success(
                params.platform_account_id,
                action=params.action,
                task_run_id=task_run.id,
                credential_meta=result.credential_meta,
                status_summary=result.status_summary,
            )
            return

        error = PublishLastError(
            error_code=result.error_code or "PLATFORM_ACCOUNT_TASK_FAILED",
            stage="validate_account",
            message=result.status_summary,
            debug_refs=[],
            retryable=result.retryable,
            failed_at=datetime.now(timezone.utc),
        )
        await account_svc.record_account_task_failure(params.platform_account_id, error)
        raise RuntimeError(result.status_summary)


def _default_runner() -> PlatformAccountTaskRunner:
    if settings.CONTENT_EXECUTOR_ENABLED:
        return RealPlatformAccountTaskRunner()
    return DisabledPlatformAccountTaskRunner()


def _browser_profile_ref(account: PlatformAccount) -> str:
    return account_profile_ref(account)


def _extract_platform_identity(payload: Any) -> str | None:
    if not isinstance(payload, dict):
        return None
    for key in ("nickname", "username", "display_name", "account_name", "subject"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()[:128]
    for key in ("data", "result", "user", "profile", "account", "creator"):
        nested = _extract_platform_identity(payload.get(key))
        if nested:
            return nested
    return None


def _verify_commands_for_platform(platform: str) -> list[list[str]] | None:
    if platform == "xiaohongshu":
        return [
            [
                settings.OPENCLI_BIN,
                "xiaohongshu",
                "login",
                "--timeout",
                "30",
                "-f",
                "json",
                "--site-session",
                "persistent",
                "--keep-tab",
                "true",
            ],
            [settings.OPENCLI_BIN, "xiaohongshu", "whoami", "-f", "json", "--site-session", "persistent"],
            [
                settings.OPENCLI_BIN,
                "xiaohongshu",
                "creator-notes",
                "--limit",
                "1",
                "-f",
                "json",
                "--site-session",
                "persistent",
            ],
        ]
    if platform == "wechat_official_account":
        return [[settings.OPENCLI_BIN, "weixin", "drafts", "--limit", "1", "-f", "json", "--site-session", "persistent"]]
    return None


async def _to_thread_compat(func, *args, **kwargs):
    import asyncio

    return await asyncio.to_thread(func, *args, **kwargs)
