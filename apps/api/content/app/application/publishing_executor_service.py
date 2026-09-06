from __future__ import annotations

import asyncio
import hashlib
import json
import mimetypes
import re
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.application.platform_automation import raise_platform_automation_disabled
from app.application.platform_account_runtime import (
    acquire_account_task_lock,
    account_profile_ref,
    ensure_browser_session,
    opencli_environment,
)
from app.exceptions import ConflictError, NotFoundError
from app.models.platform_account import PlatformAccount
from app.models.task_run import TaskRun
from app.schemas.publishing_executor import (
    ContentPerformanceMetrics,
    PublishDraftConfirmationTaskParams,
    ExternalExecutionRef,
    PublishExecutionTaskParams,
    PublishExternalPollTaskParams,
    PublishLastError,
    PublishMetricsPullTaskParams,
    PublicContentCandidateEvidence,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class ExecutorResult:
    ok: bool
    status: str
    remote_id: str | None = None
    remote_url: str | None = None
    task_id: str | None = None
    status_summary: str | None = None
    evidence_refs: list[str] = field(default_factory=list)
    debug_refs: list[str] = field(default_factory=list)
    error_code: str | None = None
    message: str | None = None
    retryable: bool = True
    platform_confirmed: bool = False
    platform_timestamp: datetime | None = None
    window_started_at: datetime | None = None
    window_ended_at: datetime | None = None
    confirmed_at: datetime | None = None
    metrics: ContentPerformanceMetrics | None = None
    confirmation_scope: str | None = None
    local_draft_id: str | None = None
    availability: str = "unknown"
    availability_reason: str | None = None
    public_observation_status: str = "not_started"
    public_candidates: list[PublicContentCandidateEvidence] = field(default_factory=list)


def _wechat_payload_business_gate(params: PublishExecutionTaskParams) -> ExecutorResult | None:
    if params.platform != "wechat_official_account" or params.platform_payload is None:
        return None
    payload = params.platform_payload
    if payload.creation_kind == "plain_text":
        return ExecutorResult(
            ok=True,
            status="manual_required",
            error_code="WECHAT_PLAIN_TEXT_DRAFT_UNSUPPORTED",
            status_summary="公众号当前没有独立纯文本草稿能力，请人工处理且不要转成图文草稿。",
            retryable=False,
        )
    if payload.creation_kind != "article":
        return _failure(
            "WECHAT_CREATION_TYPE_UNSUPPORTED",
            f"公众号草稿不支持 Content 类型 {payload.creation_type or 'unknown'}，未调用平台命令。",
            retryable=False,
        )
    cover_path = str(payload.cover.local_path or "").strip() if payload.cover else ""
    if not cover_path or not Path(cover_path).is_file():
        return _failure(
            "WECHAT_ARTICLE_COVER_REQUIRED",
            "公众号图文草稿需要可上传的本地封面，未创建平台草稿。",
            retryable=False,
        )
    return None


@dataclass
class CommandResult:
    returncode: int
    stdout: str
    stderr: str
    args: list[str]


class PublishingExecutorRunner:
    async def confirm_draft(self, params: PublishDraftConfirmationTaskParams, account: PlatformAccount, task: TaskRun) -> ExecutorResult:
        raise NotImplementedError

    async def execute(
        self,
        params: PublishExecutionTaskParams,
        account: PlatformAccount,
        task: TaskRun,
    ) -> ExecutorResult:
        raise NotImplementedError

    async def poll_publish(
        self,
        params: PublishExternalPollTaskParams,
        account: PlatformAccount,
        task: TaskRun,
    ) -> ExecutorResult:
        raise NotImplementedError

    async def pull_metrics(
        self,
        params: PublishMetricsPullTaskParams,
        account: PlatformAccount,
        task: TaskRun,
    ) -> ExecutorResult:
        raise NotImplementedError


class DisabledPublishingExecutorRunner(PublishingExecutorRunner):
    async def confirm_draft(self, params, account, task):
        return ExecutorResult(ok=False, status="failed", error_code="EXECUTOR_NOT_CONFIGURED", message="平台草稿确认服务尚未配置", retryable=False)

    async def execute(
        self,
        params: PublishExecutionTaskParams,
        account: PlatformAccount,
        task: TaskRun,
    ) -> ExecutorResult:
        return ExecutorResult(
            ok=False,
            status="failed",
            error_code="EXECUTOR_NOT_CONFIGURED",
            message="平台草稿执行服务尚未配置",
            retryable=False,
        )

    async def poll_publish(
        self,
        params: PublishExternalPollTaskParams,
        account: PlatformAccount,
        task: TaskRun,
    ) -> ExecutorResult:
        raise_platform_automation_disabled()

    async def pull_metrics(
        self,
        params: PublishMetricsPullTaskParams,
        account: PlatformAccount,
        task: TaskRun,
    ) -> ExecutorResult:
        raise_platform_automation_disabled()


class RealPublishingExecutorRunner(PublishingExecutorRunner):
    async def confirm_draft(self, params: PublishDraftConfirmationTaskParams, account: PlatformAccount, task: TaskRun) -> ExecutorResult:
        previous_account = getattr(self, "_active_account", None)
        self._active_account = account
        try:
            if params.platform == "wechat_official_account":
                command = [settings.OPENCLI_BIN, "weixin", "drafts", "--limit", "50", "-f", "json", "--site-session", "persistent"]
                id_keys = ("appMsgId", "appmsgId", "draftId", "id")
            elif params.platform == "xiaohongshu":
                command = [settings.OPENCLI_BIN, "xiaohongshu", "drafts", "--limit", "50", "-f", "json", "--site-session", "persistent"]
                id_keys = ("draftId", "noteId", "id")
            else:
                result, raw = _failure("PLATFORM_NOT_SUPPORTED", "该平台不支持只读草稿重验。", retryable=False), {}
                return _attach_artifact_manifest(task, "confirm_draft", params, account, result, raw)
            if params.platform == "xiaohongshu":
                result, raw = await self._poll_new_xiaohongshu_local_draft(
                    drafts_command=command,
                    before_ids=set(params.baseline_ids),
                    expected_title=params.expected_title,
                    expected_image_count=0,
                    create_raw=CommandResult(0, "", "", ["read-only-confirmation"]),
                    created_after=params.window_started_at,
                    max_attempts=1,
                )
            else:
                result, raw = await self._poll_new_draft(
                drafts_command=command,
                before_ids=set(params.baseline_ids),
                id_keys=id_keys,
                expected_title=params.expected_title,
                platform=params.platform,
                create_raw=CommandResult(0, "", "", ["read-only-confirmation"]),
                created_after=params.window_started_at,
                created_before=params.window_ended_at,
                max_attempts=1,
                )
        finally:
            self._active_account = previous_account
        return _attach_artifact_manifest(task, "confirm_draft", params, account, result, raw)

    async def execute(
        self,
        params: PublishExecutionTaskParams,
        account: PlatformAccount,
        task: TaskRun,
    ) -> ExecutorResult:
        previous_account = getattr(self, "_active_account", None)
        self._active_account = account
        try:
            if params.platform_payload is None:
                return _failure(
                    "PLATFORM_PAYLOAD_MISSING",
                    "External execution task is missing the platform payload snapshot.",
                    stage_ref="payload",
                )
            if params.platform == "xiaohongshu":
                result, raw = await self._execute_xiaohongshu(params, account)
            elif params.platform == "wechat_official_account":
                result, raw = await self._execute_wechat_official_account(params, account)
            else:
                result, raw = _failure(
                    "PLATFORM_NOT_SUPPORTED",
                    f"Real executor does not support platform {params.platform}.",
                    retryable=False,
                ), {}
        finally:
            self._active_account = previous_account
        return _attach_artifact_manifest(task, "execute", params, account, result, raw)

    async def poll_publish(
        self,
        params: PublishExternalPollTaskParams,
        account: PlatformAccount,
        task: TaskRun,
    ) -> ExecutorResult:
        raise_platform_automation_disabled()

    async def pull_metrics(
        self,
        params: PublishMetricsPullTaskParams,
        account: PlatformAccount,
        task: TaskRun,
    ) -> ExecutorResult:
        raise_platform_automation_disabled()

    async def _pull_xiaohongshu_metrics(
        self,
        params: PublishMetricsPullTaskParams,
    ) -> tuple[ExecutorResult, dict[str, Any]]:
        raise_platform_automation_disabled()
        command = [
            settings.OPENCLI_BIN,
            "xiaohongshu",
            "creator-notes",
            "--limit",
            "20",
            "-f",
            "json",
            "--site-session",
            "persistent",
        ]
        raw = await self._run_json_command(command)
        if raw.returncode != 0:
            result = _command_failure("OPENCLI_CREATOR_NOTES_FAILED", raw)
            return result, _command_raw(raw)

        payload = _parse_command_payload(raw.stdout)
        row = _find_xiaohongshu_public_note(payload, remote_id=params.remote_id, title=None)
        if not row:
            result = _failure(
                "METRICS_NOT_FOUND",
                f"Xiaohongshu creator-notes did not contain remote id {params.remote_id}.",
            )
            return result, _command_raw(raw, payload)

        now = _utcnow()
        metric_values = {
            "views": _int_or_none(row, "views", "view", "read_count"),
            "clicks": _int_or_none(row, "clicks", "click_count"),
            "likes": _int_or_none(row, "likes", "like_count"),
            "comments": _int_or_none(row, "comments", "comment_count"),
            "shares": _int_or_none(row, "shares", "share_count"),
            "saves": _int_or_none(row, "saves", "collects", "collections", "collect_count"),
            "collects": _int_or_none(row, "collects", "collections", "collect_count"),
        }
        if all(value is None for value in metric_values.values()):
            result = _failure(
                "METRICS_NOT_FOUND",
                f"Xiaohongshu creator-notes did not expose content performance metrics for {params.remote_id}.",
            )
            return result, _command_raw(raw, payload)
        metrics = ContentPerformanceMetrics(
            **metric_values,
            snapshot_at=now,
            source=params.source,
            recorded_at=now,
        )
        result = ExecutorResult(
            ok=True,
            status="completed",
            metrics=metrics,
            status_summary="OpenCLI creator-notes metrics captured for Xiaohongshu note.",
            evidence_refs=[f"opencli://xiaohongshu/creator-notes/{params.remote_id}"],
        )
        return result, _command_raw(raw, payload)

    async def _pull_wechat_official_account_metrics(
        self,
        params: PublishMetricsPullTaskParams,
    ) -> tuple[ExecutorResult, dict[str, Any]]:
        raise_platform_automation_disabled()
        sent_command = [
            settings.OPENCLI_BIN,
            "weixin",
            "sent",
            "--limit",
            "50",
            "-f",
            "json",
            "--site-session",
            "persistent",
        ]
        sent_raw = await self._run_json_command(sent_command)
        sent_payload = _parse_command_payload(sent_raw.stdout)
        if sent_raw.returncode != 0:
            return _command_failure("OPENCLI_WEIXIN_SENT_FAILED", sent_raw), {"sent": _command_raw(sent_raw, sent_payload)}
        sent_result = map_opencli_weixin_sent_result(sent_payload, remote_id=params.remote_id)
        if not sent_result.ok:
            return sent_result, {"sent": _command_raw(sent_raw, sent_payload)}

        stats_command = [
            settings.OPENCLI_BIN,
            "weixin",
            "stats",
            "--id",
            params.remote_id,
            "-f",
            "json",
            "--site-session",
            "persistent",
        ]
        stats_raw = await self._run_json_command(stats_command)
        stats_payload = _parse_command_payload(stats_raw.stdout)
        raw = {
            "sent": _command_raw(sent_raw, sent_payload),
            "stats": _command_raw(stats_raw, stats_payload),
        }
        if stats_raw.returncode != 0:
            return _command_failure("OPENCLI_WEIXIN_STATS_FAILED", stats_raw), raw
        stats_row = _find_row_by_remote_id(stats_payload, params.remote_id)
        if not stats_row:
            return _failure(
                "METRICS_REMOTE_ID_MISMATCH",
                "公众号统计结果未返回已确认的同一平台内容标识。",
                retryable=True,
            ), raw
        values = {
            "views": _int_or_none(stats_row, "views", "read_count", "int_page_read_count"),
            "clicks": _int_or_none(stats_row, "clicks", "click_count"),
            "likes": _int_or_none(stats_row, "likes", "like_count", "old_like_num"),
            "comments": _int_or_none(stats_row, "comments", "comment_count"),
            "shares": _int_or_none(stats_row, "shares", "share_count"),
            "saves": _int_or_none(stats_row, "saves", "save_count", "add_to_fav_count"),
            "collects": _int_or_none(stats_row, "collects", "collect_count", "add_to_fav_count"),
            "follows": _int_or_none(stats_row, "follows", "follow_count", "add_to_int_page_read_user"),
        }
        if all(value is None for value in values.values()):
            return _failure(
                "METRICS_NOT_FOUND",
                "公众号统计页尚未返回可识别的内容表现计数。",
                retryable=True,
            ), raw
        observed_at = _draft_row_timestamp(stats_row) or _utcnow()
        return ExecutorResult(
            ok=True,
            status="completed",
            metrics=ContentPerformanceMetrics(
                **values,
                snapshot_at=observed_at,
                source=params.source,
                recorded_at=_utcnow(),
            ),
            status_summary="公众号已发送内容统计读取完成",
            evidence_refs=[f"opencli://weixin/stats/{params.remote_id}"],
            platform_confirmed=True,
        ), raw

    async def _execute_xiaohongshu(
        self,
        params: PublishExecutionTaskParams,
        account: PlatformAccount,
    ) -> tuple[ExecutorResult, dict[str, Any]]:
        payload = params.platform_payload
        assert payload is not None
        images = [item.local_path or item.url for item in payload.images if item.local_path or item.url]
        command = [
            settings.OPENCLI_BIN,
            "xiaohongshu",
            "publish",
            "--title",
            payload.title or "Untitled",
        ]
        if images:
            command.extend(["--images", ",".join(images)])
        if payload.tags:
            command.extend(["--topics", ",".join(payload.tags)])
        if params.mode == "draft":
            command.append("--draft")
        command.extend(["-f", "json", "--site-session", "persistent", "--keep-tab", "true"])
        command.append(payload.description or payload.body_text or "")

        drafts_command = [
            settings.OPENCLI_BIN,
            "xiaohongshu",
            "drafts",
            "-f",
            "json",
            "--site-session",
            "persistent",
        ]
        draft_window_start = _utcnow()
        before_raw = await self._run_json_command(drafts_command)
        before_payload = _parse_command_payload(before_raw.stdout)
        if before_raw.returncode != 0:
            return _command_failure("OPENCLI_XIAOHONGSHU_DRAFTS_FAILED", before_raw), _command_raw(before_raw, before_payload)
        before_ids = _row_ids(before_payload, ("id", "draft_id", "draftId"))
        if len(_rows(before_payload)) >= 100:
            return _failure(
                "OPENCLI_XIAOHONGSHU_DRAFT_CAPACITY_FULL",
                "小红书当前 Profile 草稿箱已达到 100 条，请人工清理后再创建。",
                retryable=False,
            ), {"baseline_ids": sorted(before_ids), "baseline_count": len(_rows(before_payload))}

        publish_raw = await self._run_json_command(command)
        if publish_raw.returncode != 0:
            return _command_failure("OPENCLI_XIAOHONGSHU_PUBLISH_FAILED", publish_raw), _command_raw(publish_raw)

        if params.mode == "direct":
            notes_raw = await self._run_json_command(
                [
                    settings.OPENCLI_BIN,
                    "xiaohongshu",
                    "creator-notes",
                    "--limit",
                    "20",
                    "-f",
                    "json",
                    "--site-session",
                    "persistent",
                ]
            )
            notes_payload = _parse_command_payload(notes_raw.stdout)
            if notes_raw.returncode != 0:
                return _command_failure("OPENCLI_CREATOR_NOTES_FAILED", notes_raw), _command_raw(notes_raw, notes_payload)
            return (
                map_opencli_xiaohongshu_public_note_result(notes_payload, expected_title=payload.title),
                {"publish": _command_raw(publish_raw), "creator_notes": _command_raw(notes_raw, notes_payload)},
            )

        return await self._poll_new_xiaohongshu_local_draft(
            drafts_command=drafts_command,
            before_ids=before_ids,
            expected_title=payload.title,
            expected_image_count=len(images),
            create_raw=publish_raw,
            created_after=draft_window_start,
        )

    async def _poll_new_xiaohongshu_local_draft(
        self, *, drafts_command: list[str], before_ids: set[str], expected_title: str | None,
        expected_image_count: int, create_raw: CommandResult, created_after: datetime,
        max_attempts: int = 21,
    ) -> tuple[ExecutorResult, dict[str, Any]]:
        last_payload: Any = {}
        for attempt in range(max_attempts):
            if attempt:
                await asyncio.sleep(3)
            drafts_raw = await self._run_json_command(drafts_command)
            last_payload = _parse_command_payload(drafts_raw.stdout)
            if drafts_raw.returncode != 0:
                return _command_failure("OPENCLI_XIAOHONGSHU_DRAFT_CONFIRM_FAILED", drafts_raw), _command_raw(drafts_raw, last_payload)
            candidates: list[dict[str, Any]] = []
            expected = (expected_title or "").strip()
            for row in _rows(last_payload):
                local_id = _find_text(row, "id", "draft_id", "draftId")
                if not local_id or local_id in before_ids or not local_id.startswith("s:"):
                    continue
                title = _find_text(row, "title", "Title", "name", "desc")
                if expected and title and title.strip() != expected:
                    continue
                images = _find_value(row, {"images", "imageList", "image_list", "imageCount", "image_count"})
                image_count = len(images) if isinstance(images, list) else (int(images) if isinstance(images, (int, float)) else None)
                if expected_image_count and image_count is not None and image_count != expected_image_count:
                    continue
                candidates.append(row)
            if len(candidates) == 1:
                row = candidates[0]
                local_id = _find_text(row, "id", "draft_id", "draftId")
                observed_at = _utcnow()
                return ExecutorResult(
                    ok=True, status="local_draft_saved", local_draft_id=local_id,
                    confirmation_scope="same_profile_local", availability="available",
                    status_summary="小红书草稿已保存到当前浏览器 Profile，可由人工打开继续处理。",
                    task_id=f"opencli-xhs-local-{local_id}", evidence_refs=["opencli://xiaohongshu/drafts/local"],
                    platform_timestamp=None, window_started_at=_as_utc(created_after),
                    window_ended_at=observed_at, confirmed_at=observed_at,
                ), {"create": _command_raw(create_raw), "baseline_ids": sorted(before_ids),
                    "list": _command_raw(drafts_raw, last_payload), "local_draft_id": local_id,
                    "observed_at": observed_at.isoformat(), "image_count": expected_image_count,
                    "poll_attempt": attempt}
            if len(candidates) > 1:
                return ExecutorResult(ok=True, status="manual_required", error_code="LOCAL_DRAFT_ATTRIBUTION_AMBIGUOUS",
                    status_summary="当前 Profile 出现多条符合条件的新增小红书本地草稿，无法安全归因。", retryable=False), {
                    "baseline_ids": sorted(before_ids), "local_candidates": candidates}
        return _failure("LOCAL_DRAFT_CONFIRMATION_TIMEOUT", "当前 Profile 未在限定窗口发现唯一新增本地草稿。", retryable=True), {
            "baseline_ids": sorted(before_ids), "last_platform_response": last_payload}

    async def _execute_wechat_official_account(
        self,
        params: PublishExecutionTaskParams,
        account: PlatformAccount,
    ) -> tuple[ExecutorResult, dict[str, Any]]:
        payload = params.platform_payload
        assert payload is not None
        business_gate = _wechat_payload_business_gate(params)
        if business_gate is not None:
            return business_gate, {}
        if params.mode == "direct":
            if account.auth_type != "api_token":
                return _failure(
                    "WECHAT_DIRECT_AUTH_TYPE_UNSUPPORTED",
                    "WeChat Official Account direct publish requires api_token auth_type.",
                    retryable=False,
                ), {}
            return await self._execute_wechat_api_direct(params, account)

        if account.auth_type == "api_token":
            return await self._execute_wechat_api_draft(params, account)

        return await self._execute_opencli_wechat_draft_fallback(params, account)

    async def _execute_wechatsync_wechat_draft(
        self,
        params: PublishExecutionTaskParams,
        account: PlatformAccount,
    ) -> tuple[ExecutorResult, dict[str, Any]]:
        payload = params.platform_payload
        assert payload is not None
        bridge_payload = {
            "platform": "weixin",
            "mode": "draft",
            "browser_profile": _browser_profile_ref(account),
            "article": {
                "title": payload.title,
                "html": payload.body_html,
                "markdown": params.creation_snapshot.content,
                "summary": payload.digest,
                "author": payload.author,
                "cover": payload.cover.model_dump(mode="json") if payload.cover else None,
                "images": [item.model_dump(mode="json") for item in payload.images],
            },
        }
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json", delete=False) as handle:
            json.dump(bridge_payload, handle, ensure_ascii=False)
            payload_path = handle.name
        try:
            raw = await self._run_json_command([settings.WECHATSYNC_BRIDGE_BIN, "weixin", "draft", "--payload", payload_path])
        finally:
            Path(payload_path).unlink(missing_ok=True)
        parsed = _parse_command_payload(raw.stdout)
        if raw.returncode != 0:
            return _command_failure("WECHATSYNC_WEIXIN_DRAFT_FAILED", raw), _command_raw(raw, parsed)
        return map_wechatsync_weixin_draft_result(parsed), _command_raw(raw, parsed)

    async def _execute_opencli_wechat_draft_fallback(
        self,
        params: PublishExecutionTaskParams,
        account: PlatformAccount,
    ) -> tuple[ExecutorResult, dict[str, Any]]:
        payload = params.platform_payload
        assert payload is not None
        command = [
            settings.OPENCLI_BIN,
            "weixin",
            "create-draft",
            "--title",
            payload.title or "Untitled",
        ]
        if payload.author:
            command.extend(["--author", payload.author])
        if payload.digest:
            command.extend(["--summary", payload.digest])
        if payload.cover and payload.cover.local_path:
            command.extend(["--cover-image", payload.cover.local_path])
        command.extend(["-f", "json", "--site-session", "persistent", "--keep-tab", "true"])
        command.append(payload.body_text or params.creation_snapshot.content or "")
        drafts_command = [
            settings.OPENCLI_BIN, "weixin", "drafts", "--limit", "50", "-f", "json", "--site-session", "persistent"
        ]
        draft_window_start = _utcnow()
        before_raw = await self._run_json_command(drafts_command)
        before_payload = _parse_command_payload(before_raw.stdout)
        if before_raw.returncode != 0:
            return _command_failure("OPENCLI_WEIXIN_DRAFTS_FAILED", before_raw), _command_raw(before_raw, before_payload)
        before_ids = _row_ids(before_payload, ("appMsgId", "appmsgId", "draftId", "id"))

        create_raw = await self._run_json_command(command)
        create_payload = _parse_command_payload(create_raw.stdout)
        if create_raw.returncode != 0:
            return _command_failure("OPENCLI_WEIXIN_CREATE_DRAFT_FAILED", create_raw), _command_raw(create_raw, create_payload)

        create_status = _opencli_weixin_create_status(create_payload)
        if create_status != "draft saved":
            return ExecutorResult(
                ok=True,
                status="manual_required",
                error_code="OPENCLI_WEIXIN_SAVE_UNCONFIRMED",
                status_summary="公众号页面仅尝试保存草稿，需在当前账号会话中人工确认。",
                retryable=False,
            ), {
                "create": _command_raw(create_raw, create_payload),
                "baseline_ids": sorted(before_ids),
            }

        return await self._poll_new_draft(
            drafts_command=drafts_command,
            before_ids=before_ids,
            id_keys=("appMsgId", "appmsgId", "draftId", "id"),
            expected_title=payload.title,
            platform="wechat_official_account",
            create_raw=create_raw,
            created_after=draft_window_start,
        )

    async def _poll_new_draft(
        self,
        *,
        drafts_command: list[str],
        before_ids: set[str],
        id_keys: tuple[str, ...],
        expected_title: str | None,
        platform: str,
        create_raw: CommandResult,
        created_after: datetime,
        created_before: datetime | None = None,
        max_attempts: int = 21,
    ) -> tuple[ExecutorResult, dict[str, Any]]:
        last_payload: Any = {}
        for attempt in range(max_attempts):
            if attempt:
                await asyncio.sleep(3)
            drafts_raw = await self._run_json_command(drafts_command)
            last_payload = _parse_command_payload(drafts_raw.stdout)
            if drafts_raw.returncode != 0:
                return _command_failure("OPENCLI_DRAFT_CONFIRM_FAILED", drafts_raw), _command_raw(drafts_raw, last_payload)
            candidates = _new_draft_rows(
                last_payload,
                before_ids=before_ids,
                id_keys=id_keys,
                expected_title=expected_title,
                platform=platform,
                created_after=created_after,
                created_before=created_before or _utcnow(),
                require_draft_state=platform != "wechat_official_account",
            )
            if len(candidates) == 1:
                row = candidates[0]
                remote_id = _find_text(row, *id_keys)
                detail_raw: CommandResult | None = None
                detail_payload: Any = None
                if platform == "wechat_official_account":
                    detail_command = [
                        settings.OPENCLI_BIN,
                        "weixin",
                        "draft-detail",
                        "--id",
                        str(remote_id),
                        "-f",
                        "json",
                        "--site-session",
                        "persistent",
                    ]
                    detail_raw = await self._run_json_command(detail_command)
                    detail_payload = _parse_command_payload(detail_raw.stdout)
                    if detail_raw.returncode != 0:
                        return _command_failure("OPENCLI_WEIXIN_DRAFT_DETAIL_FAILED", detail_raw), {
                            "create": _command_raw(create_raw),
                            "baseline_ids": sorted(before_ids),
                            "list": _command_raw(drafts_raw, last_payload),
                            "detail": _command_raw(detail_raw, detail_payload),
                            "poll_attempt": attempt,
                        }
                    detail_row = _find_row_by_remote_id(detail_payload, str(remote_id))
                    confirmed = {**row, "detail": detail_row or detail_payload}
                    if not detail_row or not _is_platform_draft_state(confirmed, platform):
                        return _failure(
                            "DRAFT_DETAIL_UNCONFIRMED",
                            "公众号草稿详情未确认同一平台标识处于草稿状态。",
                            retryable=False,
                        ), {
                            "create": _command_raw(create_raw),
                            "baseline_ids": sorted(before_ids),
                            "list": _command_raw(drafts_raw, last_payload),
                            "detail": _command_raw(detail_raw, detail_payload),
                            "poll_attempt": attempt,
                        }
                return ExecutorResult(
                    ok=True,
                    status="draft_saved",
                    remote_id=remote_id,
                    remote_url=_find_text(row, "url", "draft_url", "draftUrl"),
                    task_id=f"opencli-draft-{remote_id}",
                    status_summary="平台已确认草稿创建成功",
                    evidence_refs=[],
                    platform_confirmed=True,
                    platform_timestamp=_draft_row_timestamp(row),
                    window_started_at=_as_utc(created_after),
                    window_ended_at=_as_utc(created_before) if created_before else _utcnow(),
                    confirmed_at=_utcnow(),
                ), {
                    "create": _command_raw(create_raw),
                    "baseline_ids": sorted(before_ids),
                    "list": _command_raw(drafts_raw, last_payload),
                    "platform_confirmation": row,
                    "detail": _command_raw(detail_raw, detail_payload) if detail_raw else None,
                    "poll_attempt": attempt,
                }
            if len(candidates) > 1:
                return ExecutorResult(
                    ok=True,
                    status="manual_required",
                    error_code="DRAFT_ATTRIBUTION_AMBIGUOUS",
                    status_summary="平台同时出现多条新草稿，无法安全确认本次任务结果。",
                    evidence_refs=[],
                    retryable=False,
                ), {"baseline_ids": sorted(before_ids), "platform_candidates": candidates}
        return _failure(
            "DRAFT_CONFIRMATION_TIMEOUT",
            "平台未在限定时间内返回本次新建草稿，请稍后重试。",
            retryable=True,
        ), {"baseline_ids": sorted(before_ids), "last_platform_response": last_payload}

    async def _execute_wechat_api_direct(
        self,
        params: PublishExecutionTaskParams,
        account: PlatformAccount,
    ) -> tuple[ExecutorResult, dict[str, Any]]:
        try:
            result = await asyncio.to_thread(_wechat_api_direct_publish, params, account)
        except RuntimeError as exc:
            return _failure("WECHAT_API_DIRECT_FAILED", str(exc), retryable=True), {}
        remote_id = str(result.get("publish_id") or result.get("article_id") or result.get("media_id") or "").strip()
        remote_url = str(result.get("article_url") or result.get("url") or "").strip() or None
        if not remote_id:
            return _failure(
                "REMOTE_ID_NOT_FOUND",
                "WeChat Official Account API direct publish did not return publish_id/article id.",
            ), result
        return ExecutorResult(
            ok=True,
            status="completed",
            remote_id=remote_id,
            remote_url=remote_url,
            task_id=f"wechat-freepublish-{remote_id}",
            status_summary="WeChat Official Account official API direct publish submitted.",
            evidence_refs=[f"wechat-api://official-account/freepublish/{remote_id}"],
        ), result

    async def _execute_wechat_api_draft(
        self,
        params: PublishExecutionTaskParams,
        account: PlatformAccount,
    ) -> tuple[ExecutorResult, dict[str, Any]]:
        try:
            result = await asyncio.to_thread(_wechat_api_create_draft, params, account)
        except RuntimeError as exc:
            return _failure("WECHAT_API_DRAFT_FAILED", str(exc), retryable=True), {}
        remote_id = str(result.get("media_id") or "").strip()
        if not remote_id:
            return _failure(
                "REMOTE_ID_NOT_FOUND",
                "WeChat Official Account API draft did not return media_id.",
            ), result
        try:
            detail = await asyncio.to_thread(_wechat_api_get_draft, remote_id, account)
        except RuntimeError as exc:
            return _failure("WECHAT_API_DRAFT_CONFIRM_FAILED", str(exc), retryable=True), result
        return ExecutorResult(
            ok=True,
            status="draft_saved",
            remote_id=remote_id,
            remote_url="https://mp.weixin.qq.com/cgi-bin/appmsg?action=list_draft",
            task_id=f"wechat-draft-{remote_id}",
            status_summary="WeChat Official Account official API draft saved.",
            evidence_refs=[f"wechat-api://official-account/drafts/{remote_id}"],
            platform_confirmed=True,
        ), {**result, "detail": detail}

    async def _poll_xiaohongshu_public_note(
        self,
        params: PublishExternalPollTaskParams,
    ) -> tuple[ExecutorResult, dict[str, Any]]:
        raise_platform_automation_disabled()
        raw = await self._run_json_command(
            [settings.OPENCLI_BIN, "xiaohongshu", "creator-notes", "--limit", "20", "-f", "json", "--site-session", "persistent"]
        )
        payload = _parse_command_payload(raw.stdout)
        if raw.returncode != 0:
            return _command_failure("OPENCLI_CREATOR_NOTES_FAILED", raw), _command_raw(raw, payload)
        result = map_opencli_xiaohongshu_public_note_result(
            payload,
            expected_title=params.expected_title,
            observation_started_at=params.observation_started_at,
            observation_ended_at=params.deadline_at,
        )
        if not result.ok and result.error_code == "REMOTE_ID_NOT_FOUND":
            return ExecutorResult(
                ok=True,
                status="running",
                task_id=f"xhs-poll-{params.poll_attempt}",
                status_summary="Xiaohongshu draft is not observed as public yet.",
                evidence_refs=["opencli://xiaohongshu/creator-notes"],
            ), _command_raw(raw, payload)
        return result, _command_raw(raw, payload)

    async def _poll_wechat_official_account_public_article(
        self,
        params: PublishExternalPollTaskParams,
    ) -> tuple[ExecutorResult, dict[str, Any]]:
        raise_platform_automation_disabled()
        raw = await self._run_json_command(
            [
                settings.OPENCLI_BIN,
                "weixin",
                "sent",
                "--limit",
                "50",
                "-f",
                "json",
                "--site-session",
                "persistent",
            ]
        )
        payload = _parse_command_payload(raw.stdout)
        if raw.returncode != 0:
            return ExecutorResult(
                ok=True,
                status="running",
                task_id=f"wechat-poll-{params.poll_attempt}",
                status_summary="WeChat article is not observed as public yet.",
                evidence_refs=["opencli://weixin/search"],
            ), _command_raw(raw, payload)
        result = map_opencli_weixin_sent_result(payload, remote_id=params.draft_remote_id)
        if not result.ok:
            return ExecutorResult(
                ok=True,
                status="running",
                task_id=f"wechat-poll-{params.poll_attempt}",
                status_summary="WeChat article is not observed as public yet.",
                evidence_refs=["opencli://weixin/sent"],
            ), _command_raw(raw, payload)
        return result, _command_raw(raw, payload)

    async def _run_json_command(self, args: list[str]) -> CommandResult:
        account = getattr(self, "_active_account", None)
        if account is not None and str(getattr(account, "auth_type", "browser_profile")) != "api_token":
            try:
                profile_ref = account_profile_ref(account)
                ensure_browser_session(profile_ref)
                command_env = opencli_environment(profile_ref)
            except Exception as exc:
                return CommandResult(returncode=125, stdout="", stderr=str(exc), args=args)
        else:
            command_env = None
        return await _run_command(
            args,
            timeout=settings.CONTENT_EXECUTOR_COMMAND_TIMEOUT_SECONDS,
            env=command_env,
        )


def _confirmed_platform_evidence(payload: Any) -> list[str]:
    confirmed = _find_value(payload, {"platform_confirmed", "platformConfirmed"})
    if not (confirmed is True or (isinstance(confirmed, str) and confirmed.strip().lower() in {"true", "1", "yes"})):
        return []
    raw_refs = _find_value(payload, {"platform_evidence_refs", "platformEvidenceRefs", "evidence_refs", "evidenceRefs"})
    if isinstance(raw_refs, str):
        raw_refs = [raw_refs]
    if not isinstance(raw_refs, list):
        return []
    return [item.strip() for item in raw_refs if isinstance(item, str) and item.strip()]


def map_wechatsync_weixin_draft_result(payload: dict[str, Any]) -> ExecutorResult:
    remote_id = _find_text(payload, "appMsgId", "appmsgId", "app_msg_id", "postId", "id")
    remote_url = _find_text(payload, "draftUrl", "postUrl", "url", "remote_url")
    if not remote_id:
        return ExecutorResult(
            ok=False,
            status="failed",
            error_code="REMOTE_ID_NOT_FOUND",
            message="Wechatsync saved a WeChat draft but no stable appMsgId/postId was captured.",
            retryable=True,
            debug_refs=["wechatsync:weixin:draft"],
        )
    evidence_refs = _confirmed_platform_evidence(payload)
    if not evidence_refs:
        return ExecutorResult(
            ok=False,
            status="failed",
            error_code="DRAFT_RESULT_UNCONFIRMED",
            message="平台未返回可核验的草稿确认记录，未写入草稿成功状态。",
            retryable=False,
            debug_refs=["wechatsync:weixin:draft"],
        )
    return ExecutorResult(
        ok=True,
        status="draft_saved",
        remote_id=remote_id,
        remote_url=remote_url,
        task_id=f"wechatsync-weixin-{remote_id}",
        status_summary="平台已确认公众号草稿",
        evidence_refs=evidence_refs,
        platform_confirmed=True,
    )


def map_opencli_weixin_draft_result(payload: dict[str, Any]) -> ExecutorResult:
    remote_id = _find_text(
        payload,
        "appMsgId",
        "appmsgId",
        "app_msg_id",
        "draftId",
        "draft_id",
        "remote_id",
        "id",
    )
    remote_url = _find_text(payload, "draftUrl", "draft_url", "url", "remote_url")
    if not remote_id:
        return ExecutorResult(
            ok=False,
            status="failed",
            error_code="REMOTE_ID_NOT_FOUND",
            message="OpenCLI weixin draft fallback did not return a stable draft id.",
            retryable=True,
            debug_refs=["opencli:weixin:create-draft"],
        )
    evidence_refs = _confirmed_platform_evidence(payload)
    if not evidence_refs:
        return ExecutorResult(
            ok=False,
            status="failed",
            error_code="DRAFT_RESULT_UNCONFIRMED",
            message="平台未返回可核验的草稿确认记录，未写入草稿成功状态。",
            retryable=False,
            debug_refs=["opencli:weixin:create-draft"],
        )
    return ExecutorResult(
        ok=True,
        status="draft_saved",
        remote_id=remote_id,
        remote_url=remote_url,
        task_id=f"opencli-weixin-{remote_id}",
        status_summary="平台已确认公众号草稿",
        evidence_refs=evidence_refs,
        platform_confirmed=True,
    )


def _opencli_weixin_create_status(payload: Any) -> str | None:
    status = _find_text(payload, "status")
    if not status:
        return None
    return re.sub(r"\s+", " ", status).strip().lower()


def map_opencli_xiaohongshu_draft_result(payload: Any, *, expected_title: str | None) -> ExecutorResult:
    rows = _rows(payload)
    matches = _match_rows(rows, expected_title=expected_title, id_keys=("id", "draft_id", "draftId"))
    if len(matches) != 1:
        return ExecutorResult(
            ok=False,
            status="failed",
            error_code="REMOTE_ID_NOT_FOUND",
            message="OpenCLI xiaohongshu drafts did not expose exactly one stable draft id for the submitted title.",
            retryable=True,
            debug_refs=["opencli:xiaohongshu:drafts"],
        )
    row = matches[0]
    evidence_refs = _confirmed_platform_evidence(row)
    if not evidence_refs:
        return ExecutorResult(
            ok=False,
            status="failed",
            error_code="DRAFT_RESULT_UNCONFIRMED",
            message="平台未返回可核验的草稿确认记录，未写入草稿成功状态。",
            retryable=False,
            debug_refs=["opencli:xiaohongshu:drafts"],
        )
    remote_id = _find_text(row, "id", "draft_id", "draftId", "remote_id")
    remote_url = _find_text(row, "url", "draft_url", "draftUrl", "remote_url") or (
        f"https://creator.xiaohongshu.com/drafts/{remote_id}" if remote_id else None
    )
    return ExecutorResult(
        ok=True,
        status="draft_saved",
        remote_id=remote_id,
        remote_url=remote_url,
        task_id=f"opencli-xhs-draft-{remote_id}",
        status_summary="平台已确认小红书草稿",
        evidence_refs=evidence_refs,
        platform_confirmed=True,
    )


def map_opencli_xiaohongshu_public_note_result(
    payload: Any,
    *,
    expected_title: str | None,
    observation_started_at: datetime | None = None,
    observation_ended_at: datetime | None = None,
) -> ExecutorResult:
    candidates = _normalize_xiaohongshu_public_candidates(payload)
    if observation_started_at is not None:
        window_start = _as_utc(observation_started_at) - timedelta(seconds=5)
        window_end = _as_utc(observation_ended_at or _utcnow()) + timedelta(seconds=5)
        candidates = [
            candidate
            for candidate in candidates
            if candidate.published_at is not None
            and window_start <= _as_utc(candidate.published_at) <= window_end
        ]
    expected = _normalized_title(expected_title)
    matches = [
        candidate
        for candidate in candidates
        if expected and _normalized_title(candidate.title) == expected
    ]
    if len(matches) != 1:
        if candidates:
            return ExecutorResult(
                ok=True,
                status="manual_required",
                status_summary="发现公开笔记候选，但标题已编辑或候选冲突，需要原提交人确认公开 URL。",
                evidence_refs=["opencli://xiaohongshu/creator-notes/candidates"],
                public_observation_status="manual_required",
                public_candidates=candidates,
            )
        return ExecutorResult(
            ok=False,
            status="failed",
            error_code="REMOTE_ID_NOT_FOUND",
            message="OpenCLI xiaohongshu creator-notes did not expose exactly one public note id for the submitted title.",
            retryable=True,
            debug_refs=["opencli:xiaohongshu:creator-notes"],
        )
    candidate = matches[0]
    remote_id = candidate.remote_id
    remote_url = candidate.public_url
    return ExecutorResult(
        ok=True,
        status="completed",
        remote_id=remote_id,
        remote_url=remote_url,
        task_id=f"opencli-xhs-note-{remote_id}",
        status_summary="OpenCLI recovered Xiaohongshu public note id.",
        evidence_refs=[candidate.evidence_ref or f"opencli://xiaohongshu/creator-notes/{remote_id}"],
        platform_timestamp=candidate.published_at,
        confirmed_at=_utcnow(),
        public_observation_status="completed",
    )


def map_opencli_weixin_public_search_result(payload: Any, *, expected_title: str | None) -> ExecutorResult:
    rows = _rows(payload)
    matches = _match_rows(rows, expected_title=expected_title, id_keys=("url", "remote_url"))
    if len(matches) != 1:
        return ExecutorResult(
            ok=False,
            status="failed",
            error_code="REMOTE_ID_NOT_FOUND",
            message="OpenCLI weixin search did not expose exactly one public article URL for the expected title.",
            retryable=True,
            debug_refs=["opencli:weixin:search"],
        )
    row = matches[0]
    remote_url = _find_text(row, "url", "remote_url")
    remote_id = _find_text(row, "id", "article_id", "remote_id") or _stable_url_id("wechat-public", remote_url)
    return ExecutorResult(
        ok=True,
        status="completed",
        remote_id=remote_id,
        remote_url=remote_url,
        task_id=f"opencli-weixin-public-{remote_id}",
        status_summary="OpenCLI recovered WeChat public article URL by title search.",
        evidence_refs=[f"opencli://weixin/search/{remote_id}"],
    )


def map_opencli_weixin_sent_result(payload: Any, *, remote_id: str) -> ExecutorResult:
    row = _find_row_by_remote_id(payload, remote_id)
    if not row:
        return ExecutorResult(
            ok=False,
            status="failed",
            error_code="REMOTE_ID_NOT_FOUND",
            message="公众号已发送列表未包含已确认的同一平台内容标识。",
            retryable=True,
            debug_refs=["opencli:weixin:sent"],
        )
    remote_url = _find_text(row, "url", "remote_url")
    return ExecutorResult(
        ok=True,
        status="completed",
        remote_id=remote_id,
        remote_url=remote_url,
        task_id=f"opencli-weixin-sent-{remote_id}",
        status_summary="公众号平台已确认内容完成发送",
        evidence_refs=[f"opencli://weixin/sent/{remote_id}"],
        platform_confirmed=True,
    )


class PublishingExecutorService:
    def __init__(
        self,
        session: AsyncSession,
        runner: PublishingExecutorRunner | None = None,
    ) -> None:
        self.session = session
        self.runner = runner or _default_runner()

    async def execute_task(self, task: TaskRun) -> None:
        params = PublishExecutionTaskParams.model_validate(task.params or {})
        account = await self._get_account(params.platform_account_id)
        await acquire_account_task_lock(self.session, account)
        if params.mode == "direct" and params.platform in {"xiaohongshu", "wechat_official_account"}:
            result = _failure("DIRECT_PUBLISH_UNSUPPORTED", "本变更只允许创建草稿，禁止平台直发。", retryable=False)
            await self._record_failure_and_raise(params.publishing_job_id, result, stage="validate_account")
        business_gate = _wechat_payload_business_gate(params)
        if business_gate is not None:
            business_gate = _attach_artifact_manifest(task, "execute", params, account, business_gate, {})
            if not business_gate.ok:
                await self._record_failure_and_raise(
                    params.publishing_job_id,
                    business_gate,
                    stage="execute",
                )
            await self._record_external_result(
                params.publishing_job_id,
                platform=params.platform,
                mode=params.mode,
                task_run_id=task.id,
                result=business_gate,
            )
            return
        verified_at = _as_utc(account.last_verified_at) if account.last_verified_at else None
        verification_expired = not verified_at or _utcnow() - verified_at > timedelta(hours=24)
        if verification_expired:
            account.last_verified_at = None
            result = _failure(
                "PLATFORM_ACCOUNT_SESSION_EXPIRED",
                "平台账号需要重新验证后才能创建草稿。",
                retryable=False,
            )

            await self._record_failure_and_raise(params.publishing_job_id, result, stage="validate_account")
        preflight = await self._preflight_account(account)
        if preflight is not None:
            account.last_verified_at = None
            await self._record_failure_and_raise(params.publishing_job_id, preflight, stage="validate_account")
        result = await self.runner.execute(params, account, task)
        if not result.ok:
            await self._record_failure_and_raise(
                params.publishing_job_id,
                result,
                stage="execute",
            )

        await self._record_external_result(
            params.publishing_job_id,
            platform=params.platform,
            mode=params.mode,
            task_run_id=task.id,
            result=result,
        )

        # Public observation was superseded by audited user confirmation.  Draft
        # creation remains the terminal automated product action.

    async def confirm_draft_task(self, task: TaskRun) -> None:
        params = PublishDraftConfirmationTaskParams.model_validate(task.params or {})
        account = await self._get_account(params.platform_account_id)
        await acquire_account_task_lock(self.session, account)
        result = await self.runner.confirm_draft(params, account, task)
        if not result.ok:
            await self._record_failure_and_raise(params.publishing_job_id, result, stage="fetch_artifact")
        await self._record_external_result(
            params.publishing_job_id,
            platform=params.platform,
            mode="draft",
            task_run_id=task.id,
            result=result,
        )
        # Do not enqueue browser-backed public observation after draft creation.

    async def _preflight_account(self, account: PlatformAccount) -> ExecutorResult | None:
        commands = _account_preflight_commands(str(account.platform))
        if not commands:
            return _failure("PLATFORM_ACCOUNT_VERIFY_UNSUPPORTED", "该平台暂不支持登录状态验证。", retryable=False)
        try:
            profile_ref = account_profile_ref(account)
            ensure_browser_session(profile_ref)
            env = opencli_environment(profile_ref)
        except Exception:
            return _failure("BROWSER_RUNTIME_NOT_READY", "云端浏览器会话不可用，请重新打开登录并验证。")
        for command in commands:
            raw = await _run_command(
                command,
                timeout=settings.CONTENT_EXECUTOR_COMMAND_TIMEOUT_SECONDS,
                env=env,
            )
            if raw.returncode != 0:
                return _failure("PLATFORM_ACCOUNT_SESSION_EXPIRED", "平台登录状态已失效，请重新扫码登录。")
        return None

    async def poll_publish_task(self, task: TaskRun) -> None:
        raise_platform_automation_disabled()

    async def pull_metrics_task(self, task: TaskRun) -> None:
        raise_platform_automation_disabled()

    async def _enqueue_next_poll(self, params: PublishExternalPollTaskParams, task: TaskRun) -> None:
        raise_platform_automation_disabled()

    async def _record_external_result(
        self,
        job_id,
        *,
        platform: str,
        mode: str,
        task_run_id,
        result: ExecutorResult,
    ) -> None:
        if result.status == "draft_saved" and (
            not result.remote_id or not result.evidence_refs or not result.platform_confirmed
        ):
            missing = []
            if not result.remote_id:
                missing.append("remote_id")
            if not result.evidence_refs:
                missing.append("evidence")
            if not result.platform_confirmed:
                missing.append("platform_confirmation")
            await self._record_failure_and_raise(
                job_id,
                _failure(
                    "DRAFT_RESULT_INCOMPLETE",
                    f"草稿结果缺少真实{'、'.join(missing)}，未写入草稿成功状态。",
                    retryable=False,
                    stage_ref="validate_draft_result",
                ),
                stage="validate_result",
            )
        if result.status == "local_draft_saved" and (
            not result.local_draft_id or result.confirmation_scope != "same_profile_local" or result.remote_id
        ):
            await self._record_failure_and_raise(
                job_id,
                _failure("LOCAL_DRAFT_RESULT_INCOMPLETE", "本地草稿证据不完整或错误携带平台 remote_id。", retryable=False, stage_ref="validate_local_draft_result"),
                stage="validate_result",
            )
        from app.application.publishing_service import PublishingService

        publishing_service = PublishingService(self.session)
        await publishing_service.record_external_execution_success(
            job_id,
            ExternalExecutionRef(
                platform=platform,
                mode=mode,
                remote_id=result.remote_id,
                remote_url=result.remote_url,
                task_id=result.task_id,
                task_run_id=task_run_id,
                status=result.status,
                status_summary=result.status_summary,
                evidence_refs=result.evidence_refs,
                platform_timestamp=result.platform_timestamp,
                window_started_at=result.window_started_at,
                window_ended_at=result.window_ended_at,
                confirmed_at=result.confirmed_at,
                confirmation_scope=result.confirmation_scope,
                local_draft_id=result.local_draft_id,
                availability=result.availability,
                availability_reason=result.availability_reason,
                availability_observed_at=result.confirmed_at,
                public_observation_status=result.public_observation_status,
                executed_at=_utcnow(),
            ),
        )
        # Historical completed results remain readable, but automatic metrics
        # TaskRuns are never scheduled after the manual-feedback rollout.

    async def _record_failure_and_raise(
        self,
        job_id,
        result: ExecutorResult,
        *,
        stage: str,
    ) -> None:
        from app.application.publishing_service import PublishingService

        error = PublishLastError(
            error_code=result.error_code or "EXTERNAL_EXECUTION_FAILED",
            stage=stage,
            message=result.message or "External executor failed.",
            debug_refs=result.debug_refs,
            retryable=result.retryable,
            failed_at=_utcnow(),
        )
        await PublishingService(self.session).record_external_execution_failure(job_id, error)
        raise RuntimeError(error.message)

    async def _get_account(self, account_id) -> PlatformAccount:
        account = await self.session.get(PlatformAccount, account_id)
        if account is None:
            raise NotFoundError("PlatformAccount", str(account_id))
        if not account.is_active:
            raise ConflictError("platform account is inactive")
        return account


def _default_runner() -> PublishingExecutorRunner:
    if settings.CONTENT_EXECUTOR_ENABLED:
        return RealPublishingExecutorRunner()
    return DisabledPublishingExecutorRunner()


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _find_text(payload: Any, *keys: str) -> str | None:
    value = _find_value(payload, set(keys))
    text = str(value or "").strip()
    return text or None


def _find_value(payload: Any, keys: set[str]) -> Any:
    if isinstance(payload, dict):
        for key in keys:
            if key in payload:
                return payload[key]
        for value in payload.values():
            found = _find_value(value, keys)
            if found not in (None, ""):
                return found
    elif isinstance(payload, list):
        for item in payload:
            found = _find_value(item, keys)
            if found not in (None, ""):
                return found
    return None


async def _run_command(
    args: list[str],
    *,
    timeout: int,
    env: dict[str, str] | None = None,
) -> CommandResult:
    process = None
    try:
        process = await asyncio.create_subprocess_exec(
            *args,
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout_bytes, stderr_bytes = await asyncio.wait_for(process.communicate(), timeout=max(1, timeout))
        return CommandResult(
            returncode=int(process.returncode or 0),
            stdout=stdout_bytes.decode("utf-8", errors="replace"),
            stderr=stderr_bytes.decode("utf-8", errors="replace"),
            args=args,
        )
    except FileNotFoundError as exc:
        return CommandResult(returncode=127, stdout="", stderr=str(exc), args=args)
    except TimeoutError:
        if process is not None and process.returncode is None:
            process.kill()
            await process.wait()
        return CommandResult(returncode=124, stdout="", stderr=f"command timed out after {timeout}s", args=args)


def _failure(
    error_code: str,
    message: str,
    *,
    retryable: bool = True,
    stage_ref: str | None = None,
) -> ExecutorResult:
    return ExecutorResult(
        ok=False,
        status="failed",
        error_code=error_code,
        message=message,
        retryable=retryable,
        debug_refs=[stage_ref] if stage_ref else [],
    )


def _command_failure(error_code: str, raw: CommandResult) -> ExecutorResult:
    return _failure(
        error_code,
        "平台执行未完成，请检查账号登录状态后重试。",
        retryable=raw.returncode not in {2, 127},
        stage_ref="command:" + " ".join(raw.args[:3]),
    )


def _parse_command_payload(stdout: str) -> Any:
    text = (stdout or "").strip()
    if not text:
        return {}
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) <= 1:
        return {"raw": text}
    return [{"raw": line} for line in lines]


def _command_raw(raw: CommandResult, payload: Any | None = None) -> dict[str, Any]:
    return {
        "args": raw.args,
        "returncode": raw.returncode,
        "stdout": raw.stdout[-4000:],
        "stderr": raw.stderr[-4000:],
        "payload": payload if payload is not None else _parse_command_payload(raw.stdout),
    }


def _attach_artifact_manifest(
    task: TaskRun,
    stage: str,
    params: Any,
    account: PlatformAccount,
    result: ExecutorResult,
    raw: Any,
) -> ExecutorResult:
    manifest_ref = _write_artifact_manifest(task, stage, params, account, result, raw)
    if result.ok:
        refs = [*result.evidence_refs, manifest_ref]
        candidates = [
            candidate.model_copy(update={"evidence_ref": manifest_ref})
            for candidate in result.public_candidates
        ]
        return result.__class__(
            **{
                **result.__dict__,
                "evidence_refs": _dedupe_strings(refs),
                "public_candidates": candidates,
            }
        )
    refs = [*result.debug_refs, manifest_ref]
    return result.__class__(**{**result.__dict__, "debug_refs": _dedupe_strings(refs)})


def _write_artifact_manifest(
    task: TaskRun,
    stage: str,
    params: Any,
    account: PlatformAccount,
    result: ExecutorResult,
    raw: Any,
) -> str:
    root = Path(settings.CONTENT_EXECUTOR_ARTIFACT_DIR)
    task_dir = root / str(task.id)
    task_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = task_dir / "manifest.json"
    params_payload = params.model_dump(mode="json") if hasattr(params, "model_dump") else params
    result_payload = {
        "ok": result.ok,
        "status": result.status,
        "remote_id": result.remote_id,
        "remote_url": result.remote_url,
        "local_draft_id": result.local_draft_id,
        "confirmation_scope": result.confirmation_scope,
        "task_id": result.task_id,
        "status_summary": result.status_summary,
        "error_code": result.error_code,
        "message": result.message,
        "retryable": result.retryable,
        "platform_timestamp": result.platform_timestamp.isoformat() if result.platform_timestamp else None,
        "window_started_at": result.window_started_at.isoformat() if result.window_started_at else None,
        "window_ended_at": result.window_ended_at.isoformat() if result.window_ended_at else None,
        "confirmed_at": result.confirmed_at.isoformat() if result.confirmed_at else None,
        "evidence_refs": result.evidence_refs,
        "debug_refs": result.debug_refs,
        "public_candidates": [candidate.model_dump(mode="json") for candidate in result.public_candidates],
    }
    manifest = {
        "schema_version": "content.executor.artifact.v1",
        "task_run_id": str(task.id),
        "stage": stage,
        "created_at": _utcnow().isoformat(),
        "platform_account": {
            "id": str(account.id),
            "platform": account.platform,
        },
        "adapter": {
            "runtime": "wechat-official-api" if str(getattr(account, "auth_type", "")) == "api_token" else "opencli",
            "binary": settings.OPENCLI_BIN if str(getattr(account, "auth_type", "")) != "api_token" else None,
            "local_override": bool(
                str(getattr(account, "platform", "")) == "wechat_official_account"
                and str(getattr(account, "auth_type", "")) != "api_token"
            ),
            "version": None,
        },
        "params": params_payload,
        "result": result_payload,
        "raw": raw,
    }
    manifest_path.write_text(json.dumps(_sanitize_manifest(manifest), ensure_ascii=False, indent=2), encoding="utf-8")
    return f"artifact://publishing-executors/{task.id}/manifest.json"


def _sanitize_manifest(value: Any) -> Any:
    secret_markers = ("secret", "token", "cookie", "password", "credential", "appsecret", "app_secret", "access_token")
    if isinstance(value, dict):
        cleaned: dict[str, Any] = {}
        for key, item in value.items():
            if any(marker in str(key).lower() for marker in secret_markers):
                cleaned[key] = "[REDACTED]"
            else:
                cleaned[key] = _sanitize_manifest(item)
        return cleaned
    if isinstance(value, list):
        return [_sanitize_manifest(item) for item in value]
    if isinstance(value, str):
        cleaned = re.sub(
            r"(?i)(authorization\s*[:=]\s*(?:bearer\s+)?|access[_-]?token\s*[:=]\s*|cookie\s*[:=]\s*|secret\s*[:=]\s*|password\s*[:=]\s*)[^\s&;,]+",
            r"\1[REDACTED]",
            value,
        )
        cleaned = re.sub(
            r"(?i)([?&](?:access_token|token|secret|cookie|password)=)[^&#\s]+",
            r"\1[REDACTED]",
            cleaned,
        )
        return cleaned
    return value


def _rows(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        for key in ("rows", "items", "data", "results", "drafts", "notes"):
            value = payload.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
        return [payload]
    return []


def _normalized_title(value: str | None) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip().casefold()


def _nonnegative_counter(row: dict[str, Any], *keys: str) -> int | None:
    value = _find_value(row, set(keys))
    if isinstance(value, bool):
        return None
    try:
        parsed = int(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None
    return parsed if parsed >= 0 else None


def _normalize_xiaohongshu_public_candidates(payload: Any) -> list[PublicContentCandidateEvidence]:
    candidates: list[PublicContentCandidateEvidence] = []
    seen_urls: set[str] = set()
    counter_keys = {
        "views": ("views", "view_count", "viewCount"),
        "likes": ("likes", "like_count", "likeCount"),
        "comments": ("comments", "comment_count", "commentCount"),
        "collects": ("collects", "collect_count", "collectCount", "saves"),
        "shares": ("shares", "share_count", "shareCount"),
    }
    for row in _rows(payload):
        remote_id = _find_text(row, "id", "note_id", "noteId", "remote_id")
        if not remote_id or remote_id.startswith("s:"):
            continue
        # Use a canonical public URL so adapter query tokens never reach the public DTO.
        public_url = f"https://www.xiaohongshu.com/explore/{remote_id}"
        if public_url in seen_urls:
            continue
        counters = {
            name: value
            for name, keys in counter_keys.items()
            if (value := _nonnegative_counter(row, *keys)) is not None
        }
        candidates.append(
            PublicContentCandidateEvidence(
                remote_id=remote_id,
                public_url=public_url,
                title=_find_text(row, "title", "Title", "name", "desc"),
                published_at=_draft_row_timestamp(row),
                counters=counters,
                evidence_ref=f"opencli://xiaohongshu/creator-notes/{remote_id}",
            )
        )
        seen_urls.add(public_url)
    return candidates


def _row_ids(payload: Any, id_keys: tuple[str, ...]) -> set[str]:
    return {
        value
        for row in _rows(payload)
        if (value := _find_text(row, *id_keys))
    }


def _new_draft_rows(
    payload: Any,
    *,
    before_ids: set[str],
    id_keys: tuple[str, ...],
    expected_title: str | None,
    platform: str,
    created_after: datetime,
    created_before: datetime,
    require_draft_state: bool = True,
) -> list[dict[str, Any]]:
    expected = (expected_title or "").strip()
    window_start = _as_utc(created_after) - timedelta(seconds=5)
    window_end = _as_utc(created_before) + timedelta(seconds=5)
    result: list[dict[str, Any]] = []
    for row in _rows(payload):
        remote_id = _find_text(row, *id_keys)
        if not remote_id or remote_id in before_ids:
            continue
        title = _find_text(row, "title", "Title", "name", "desc")
        if expected and (not title or title.strip() != expected):
            continue
        row_timestamp = _draft_row_timestamp(row)
        if row_timestamp is None or not window_start <= row_timestamp <= window_end:
            continue
        if require_draft_state and not _is_platform_draft_state(row, platform):
            continue
        result.append(row)
    return result


def _draft_row_timestamp(row: dict[str, Any]) -> datetime | None:
    value = _find_value(
        row,
        {
            "created_at",
            "createdAt",
            "create_time",
            "createTime",
            "updated_at",
            "updatedAt",
            "update_time",
            "updateTime",
            "modified_at",
            "modifiedAt",
            "observed_at",
            "observedAt",
            "snapshot_at",
            "snapshotAt",
            "published_at",
            "publishedAt",
            "publish_time",
            "publishTime",
            "time",
            "Time",
        },
    )
    if isinstance(value, datetime):
        return _as_utc(value)
    if isinstance(value, (int, float)):
        timestamp = float(value)
        if timestamp > 10_000_000_000:
            timestamp /= 1000
        try:
            return datetime.fromtimestamp(timestamp, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.isdigit():
        return _draft_row_timestamp({"created_at": int(text)})
    try:
        return _as_utc(datetime.fromisoformat(text.replace("Z", "+00:00")))
    except ValueError:
        return None


def _is_platform_draft_state(row: dict[str, Any], platform: str) -> bool:
    explicit_draft = _find_value(row, {"draft_only", "draftOnly"})
    if isinstance(explicit_draft, bool) and explicit_draft:
        return True
    if isinstance(explicit_draft, str) and explicit_draft.strip().lower() in {"true", "1", "yes"}:
        return True

    status = _find_text(
        row,
        "status",
        "state",
        "draft_status",
        "draftStatus",
        "content_status",
        "contentStatus",
        "publication_status",
        "publicationStatus",
    )
    if not status:
        return False
    normalized = re.sub(r"[\s_-]+", "", status.casefold())
    allowed = {
        "draft",
        "drafted",
        "saved",
        "editing",
        "unpublished",
        "notpublished",
        "草稿",
        "未发布",
        "编辑中",
    }
    if normalized in allowed:
        return True
    return platform == "wechat_official_account" and normalized in {"draftonly", "仅草稿"}


def _account_preflight_commands(platform: str) -> list[list[str]]:
    if platform == "xiaohongshu":
        return [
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
    return []


def _match_rows(
    rows: list[dict[str, Any]],
    *,
    expected_title: str | None,
    id_keys: tuple[str, ...],
) -> list[dict[str, Any]]:
    titled = []
    expected = (expected_title or "").strip()
    for row in rows:
        if not _find_text(row, *id_keys):
            continue
        if expected:
            title = _find_text(row, "title", "Title", "name", "desc")
            if not title or title.strip() != expected:
                continue
        titled.append(row)
    if titled or expected:
        return titled
    return [row for row in rows if _find_text(row, *id_keys)]


def _find_xiaohongshu_public_note(
    payload: Any,
    *,
    remote_id: str | None,
    title: str | None,
) -> dict[str, Any] | None:
    rows = _rows(payload)
    if remote_id:
        for row in rows:
            if _find_text(row, "id", "note_id", "noteId", "remote_id") == remote_id:
                return row
    matches = _match_rows(rows, expected_title=title, id_keys=("id", "note_id", "noteId"))
    return matches[0] if len(matches) == 1 else None


def _find_wechat_draft_candidate(payload: Any, expected_title: str | None) -> dict[str, Any]:
    rows = _rows(payload)
    matches = _match_rows(rows, expected_title=expected_title, id_keys=("appMsgId", "appmsgId", "draftId", "id"))
    return matches[0] if len(matches) == 1 else {}


def _find_row_by_remote_id(payload: Any, remote_id: str) -> dict[str, Any] | None:
    expected = str(remote_id or "").strip()
    if not expected:
        return None
    for row in _rows(payload):
        value = _find_text(
            row,
            "id",
            "remote_id",
            "appmsgid",
            "appMsgId",
            "appmsgId",
            "app_msg_id",
            "draft_id",
            "draftId",
            "media_id",
            "msgid",
            "msgId",
        )
        if value == expected:
            return row
    return None


def _stable_url_id(prefix: str, url: str | None) -> str | None:
    if not url:
        return None
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
    return f"{prefix}-{digest}"


def _int_or_none(row: dict[str, Any], *keys: str) -> int | None:
    value = _find_value(row, set(keys))
    if value in (None, ""):
        return None
    try:
        return max(0, int(float(str(value).replace(",", "").strip())))
    except ValueError:
        return None


def _dedupe_strings(values: list[str]) -> list[str]:
    result: list[str] = []
    for value in values:
        if value and value not in result:
            result.append(value)
    return result


def _browser_profile_ref(account: PlatformAccount) -> str:
    return account_profile_ref(account)


def _wechat_api_credentials(account: PlatformAccount) -> tuple[str, str, dict[str, Any]]:
    credentials = account.credentials if isinstance(account.credentials, dict) else {}
    appid = str(credentials.get("appid") or credentials.get("app_id") or "").strip()
    appsecret = str(credentials.get("appsecret") or credentials.get("app_secret") or "").strip()
    if not appid or not appsecret:
        raise RuntimeError("WeChat api_token credentials require appid/appsecret")
    return appid, appsecret, credentials


def _wechat_api_access_token(account: PlatformAccount) -> tuple[str, dict[str, Any]]:
    appid, appsecret, _credentials = _wechat_api_credentials(account)
    token_payload = _wechat_api_get(
        "/token",
        {
            "grant_type": "client_credential",
            "appid": appid,
            "secret": appsecret,
        },
    )
    access_token = str(token_payload.get("access_token") or "").strip()
    if not access_token:
        raise RuntimeError(f"WeChat access token error: {token_payload}")
    return access_token, token_payload


def _wechat_api_create_draft(params: PublishExecutionTaskParams, account: PlatformAccount) -> dict[str, Any]:
    payload = params.platform_payload
    if payload is None:
        raise RuntimeError("platform payload is required")
    access_token, token_payload = _wechat_api_access_token(account)
    _appid, _appsecret, credentials = _wechat_api_credentials(account)

    thumb_media_id = _wechat_thumb_media_id(access_token, account, payload, credentials)
    body_html = _wechat_prepare_body_html(access_token, payload.body_html or payload.body_text or "")

    draft_payload = {
        "articles": [
            {
                "title": payload.title or "Untitled",
                "author": payload.author or "",
                "digest": payload.digest or "",
                "content": body_html,
                "content_source_url": "",
                "thumb_media_id": thumb_media_id,
                "need_open_comment": 0,
                "only_fans_can_comment": 0,
            }
        ]
    }
    draft_result = _wechat_api_post("/draft/add", {"access_token": access_token}, draft_payload)
    media_id = str(draft_result.get("media_id") or "").strip()
    if not media_id:
        raise RuntimeError(f"WeChat draft/add did not return media_id: {draft_result}")
    return {
        "media_id": media_id,
        "draft": draft_result,
        "token": {"expires_in": token_payload.get("expires_in")},
        "thumb_media_id": thumb_media_id,
    }


def _wechat_api_get_draft(media_id: str, account: PlatformAccount) -> dict[str, Any]:
    access_token, _token_payload = _wechat_api_access_token(account)
    result = _wechat_api_post(
        "/draft/get",
        {"access_token": access_token},
        {"media_id": media_id},
    )
    articles = result.get("news_item") or result.get("articles")
    if not isinstance(articles, list) or not articles:
        raise RuntimeError(f"WeChat draft/get did not return draft articles: {result}")
    return {
        **result,
        "media_id": media_id,
        "status": "draft",
        "platform_confirmed": True,
    }


def _wechat_api_direct_publish(params: PublishExecutionTaskParams, account: PlatformAccount) -> dict[str, Any]:
    draft = _wechat_api_create_draft(params, account)
    access_token, _token_payload = _wechat_api_access_token(account)
    media_id = str(draft.get("media_id") or "").strip()
    submit_result = _wechat_api_post("/freepublish/submit", {"access_token": access_token}, {"media_id": media_id})
    publish_id = str(submit_result.get("publish_id") or "").strip()
    if not publish_id:
        raise RuntimeError(f"WeChat freepublish/submit did not return publish_id: {submit_result}")
    status_result = _wechat_api_post("/freepublish/get", {"access_token": access_token}, {"publish_id": publish_id})
    article_url = _find_text(status_result, "article_url", "url")
    return {
        "media_id": media_id,
        "publish_id": publish_id,
        "article_url": article_url,
        "draft": draft.get("draft"),
        "submit": submit_result,
        "status": status_result,
    }


def _wechat_thumb_media_id(
    access_token: str,
    account: PlatformAccount,
    payload: Any,
    credentials: dict[str, Any],
) -> str:
    existing = str(
        credentials.get("thumb_media_id")
        or (account.credential_meta or {}).get("thumb_media_id")
        or ""
    ).strip()
    if existing:
        return existing
    asset = payload.cover or (payload.images[0] if payload.images else None)
    local_path = _local_asset_path(asset)
    if not local_path:
        raise RuntimeError("WeChat draft requires a local cover image to upload as thumb media")
    result = _wechat_api_upload_file(
        "/material/add_material",
        {"access_token": access_token, "type": "thumb"},
        local_path,
        field_name="media",
    )
    media_id = str(result.get("media_id") or "").strip()
    if not media_id:
        raise RuntimeError(f"WeChat thumb upload did not return media_id: {result}")
    return media_id


def _wechat_prepare_body_html(access_token: str, html: str) -> str:
    if not html:
        return html

    def replace_src(match: re.Match[str]) -> str:
        src = match.group(1)
        if src.startswith(("http://mmbiz.qpic.cn", "https://mmbiz.qpic.cn")):
            return match.group(0)
        if src.startswith(("http://", "https://")):
            return match.group(0)
        path = Path(src)
        if not path.exists():
            return match.group(0)
        result = _wechat_api_upload_file(
            "/media/uploadimg",
            {"access_token": access_token},
            path,
            field_name="media",
        )
        url = str(result.get("url") or "").strip()
        if not url:
            raise RuntimeError(f"WeChat body image upload did not return url: {result}")
        return match.group(0).replace(src, url)

    return re.sub(r'<img[^>]+src=["\']([^"\']+)["\']', replace_src, html)


def _local_asset_path(asset: Any) -> Path | None:
    raw = str(getattr(asset, "local_path", "") or "").strip() if asset is not None else ""
    if not raw:
        return None
    path = Path(raw)
    return path if path.exists() else None


def _wechat_api_get(path: str, params: dict[str, str]) -> dict[str, Any]:
    query = urllib.parse.urlencode(params)
    url = f"{settings.WECHAT_OFFICIAL_API_BASE.rstrip('/')}{path}?{query}"
    with urllib.request.urlopen(url, timeout=settings.CONTENT_EXECUTOR_COMMAND_TIMEOUT_SECONDS) as response:
        return json.loads(response.read().decode("utf-8"))


def _wechat_api_post(path: str, params: dict[str, str], payload: dict[str, Any]) -> dict[str, Any]:
    query = urllib.parse.urlencode(params)
    url = f"{settings.WECHAT_OFFICIAL_API_BASE.rstrip('/')}{path}?{query}"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=settings.CONTENT_EXECUTOR_COMMAND_TIMEOUT_SECONDS) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"WeChat API HTTP {exc.code}: {exc.read().decode('utf-8', errors='replace')}") from exc
    errcode = data.get("errcode")
    if errcode not in (None, 0):
        raise RuntimeError(f"WeChat API error {errcode}: {data.get('errmsg')}")
    return data


def _wechat_api_upload_file(
    path: str,
    params: dict[str, str],
    file_path: Path,
    *,
    field_name: str,
) -> dict[str, Any]:
    boundary = f"----content-platform-{uuid.uuid4().hex}"
    content_type = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
    file_bytes = file_path.read_bytes()
    body = b"".join(
        [
            f"--{boundary}\r\n".encode("utf-8"),
            (
                f'Content-Disposition: form-data; name="{field_name}"; '
                f'filename="{file_path.name}"\r\n'
            ).encode("utf-8"),
            f"Content-Type: {content_type}\r\n\r\n".encode("utf-8"),
            file_bytes,
            b"\r\n",
            f"--{boundary}--\r\n".encode("utf-8"),
        ]
    )
    query = urllib.parse.urlencode(params)
    url = f"{settings.WECHAT_OFFICIAL_API_BASE.rstrip('/')}{path}?{query}"
    request = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=settings.CONTENT_EXECUTOR_COMMAND_TIMEOUT_SECONDS) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"WeChat API HTTP {exc.code}: {exc.read().decode('utf-8', errors='replace')}") from exc
    errcode = data.get("errcode")
    if errcode not in (None, 0):
        raise RuntimeError(f"WeChat API error {errcode}: {data.get('errmsg')}")
    return data
