from __future__ import annotations

import uuid
import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from sqlalchemy import and_, delete, select

from app.adapters.dam_contract import (
    DamContractError,
    canonical_json_sha256,
    dam_retry_delay_seconds,
    get_dam_contract_client,
    require_real_mode_configuration,
)
from app.adapters.publish import DeliveryPackage, get_publish_adapter
from app.application.channel_secrets import (
    ChannelSecretError,
    decrypt_channel_endpoint,
    encrypt_channel_endpoint,
)
from app.application.dam_identity_service import dam_binding_resolver
from app.config import settings
from app.exceptions import AppError, ConflictError, NotFoundError
from app.infrastructure.publishing_repo import (
    PublishingChannelRepository,
    PublishingJobRepository,
)
from app.application.platform_publish_payload import build_platform_payload_summary
from app.application.platform_automation import raise_platform_automation_disabled
from app.application.platform_metrics_catalog import (
    applicable_metrics,
    default_content_type,
    derive_content_engagement_rate,
    normalize_platform_key,
    normalize_raw_metric_fields,
)
from app.application.safe_projection import safe_business_error
from app.models.asset import Asset
from app.models.content_audit_record import ContentAuditRecord
from app.models.creation import Creation
from app.models.offer import Offer
from app.models.platform_account import PlatformAccount
from app.models.workspace_feishu_config import WorkspaceFeishuConfig
from app.models.workspace_kol_relation import WorkspaceKOLRelation
from app.models.publishing_channel import PublishingChannel
from app.models.publishing_job import PublishingJob
from app.models.task_run import TaskRun
from app.schemas.publish import (
    DamReviewCallbackRequest,
)
from app.schemas.dam_integration import (
    DamActorAssertion,
    DamFinishedVideoProjection,
    DamReviewSnapshot,
    DamReviewSnapshotPayload,
    DamReviewSubmitTaskParams,
    DamReviewTaskCreate,
    DamStableAssetRef,
)
from app.schemas.publishing_executor import (
    ContentPerformanceMetrics,
    ExternalExecutionRef,
    PublishDraftConfirmationTaskParams,
    PublishExecutionAssetRef,
    PublishExecutionCreationSnapshot,
    PublishExecutionTaskParams,
    PublishExternalPollTaskParams,
    PublishLastError,
    PublishMetricsPullTaskParams,
    PublishMode,
    PublicCandidateConfirmationAudit,
    PublicContentCandidateEvidence,
    UserSendConfirmationAudit,
)


_EXECUTOR_KEYS = {
    "xiaohongshu": "opencli.xiaohongshu.publish",
    "wechat_channels": "opencli.wechat-channels.publish",
    "wechat_official_account": "wechatsync.weixin.draft",
}


@dataclass
class StageSendResult:
    remote_id: str | None
    raw_response: Any
    normalized_error: str | None
    retryable: bool


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class PublishingService:
    def __init__(self, session):
        self.session = session
        self.channel_repo = PublishingChannelRepository(session)
        self.job_repo = PublishingJobRepository(session)

    async def _freeze_prediction_for_job(
        self,
        *,
        job: PublishingJob,
        creation: Creation,
    ):
        from app.application.prediction_service import freeze_publishing_prediction_snapshot

        # Detached compatibility/test projections may not carry the optional
        # snapshot column. Treat that as an empty snapshot; real ORM jobs
        # always persist the immutable payload before this hook runs.
        payload = dict(getattr(job, "payload_snapshot", None) or {})
        structured = dict(creation.structured_content or {})
        prediction = structured.get("oransim_prediction")
        prediction = prediction if isinstance(prediction, dict) else {}
        prediction_snapshot_id = prediction.get("prediction_snapshot_id")
        if not prediction_snapshot_id:
            return None
        platform = (
            job.source_platform_id
            or payload.get("source_platform_id")
            or payload.get("platform_id")
            or structured.get("platform_id")
            or structured.get("platform")
        )
        if not str(platform or "").strip():
            return None
        return await freeze_publishing_prediction_snapshot(
            self.session,
            job=job,
            creation=creation,
            platform=str(platform),
            prediction_snapshot_id=prediction_snapshot_id,
        )

    async def _bound_prediction_for_metrics(
        self,
        *,
        job: PublishingJob,
        platform: str,
    ):
        from app.application.prediction_service import resolve_publishing_prediction_snapshot

        snapshot = await resolve_publishing_prediction_snapshot(
            self.session,
            job_id=job.id,
            platform=platform,
        )
        if snapshot is None:
            raise ConflictError(
                "Metrics require an immutable PublishingJob × platform × prediction snapshot binding"
            )
        return snapshot

    async def create_channel(self, data) -> PublishingChannel:
        dump = data.model_dump()
        _apply_channel_defaults(dump)
        if dump.get("adapter_type") == "feishu_bot" and "endpoint_url" in dump:
            dump["endpoint_url"] = encrypt_channel_endpoint(dump.get("endpoint_url"))
        return await self.channel_repo.create(**dump)

    async def list_channels(
        self,
        workspace_id: uuid.UUID,
        role: str | None = None,
        adapter_type: str | None = None,
    ) -> list[PublishingChannel]:
        return await self.channel_repo.list_by_workspace(workspace_id, role=role, adapter_type=adapter_type)

    async def get_channel(self, channel_id: uuid.UUID) -> PublishingChannel:
        channel = await self.channel_repo.get_by_id(channel_id)
        if channel is None:
            raise NotFoundError("PublishingChannel", str(channel_id))
        return channel

    async def update_channel(self, channel_id: uuid.UUID, data) -> PublishingChannel:
        dump = data.model_dump(exclude_unset=True)
        _apply_channel_defaults(dump, existing=True)
        channel = await self.get_channel(channel_id)
        target_adapter_type = dump.get("adapter_type", channel.adapter_type)
        if target_adapter_type == "feishu_bot" and "endpoint_url" in dump:
            dump["endpoint_url"] = encrypt_channel_endpoint(dump.get("endpoint_url"))
        for key in ("auth_config", "routing_config", "message_preset"):
            if key in dump and isinstance(dump[key], dict):
                existing = dict(getattr(channel, key) or {})
                existing.update(dump[key])
                dump[key] = existing
        channel = await self.channel_repo.update(channel_id, **dump)
        if channel is None:
            raise NotFoundError("PublishingChannel", str(channel_id))
        return channel

    async def delete_channel(self, channel_id: uuid.UUID) -> None:
        ok = await self.channel_repo.delete(channel_id)
        if not ok:
            raise NotFoundError("PublishingChannel", str(channel_id))

    async def check_channel_health(self, channel_id: uuid.UUID) -> dict[str, Any]:
        channel = await self.get_channel(channel_id)
        checked_at = _utcnow()
        detail: dict[str, Any] = {}
        ok = False
        message = None
        try:
            if not channel.is_active:
                raise ConflictError("发送通道已停用")
            if channel.adapter_type == "feishu_approval":
                from app.application.feishu_approval_service import FeishuApprovalService

                detail = await FeishuApprovalService(session=self.session).check_channel(channel)
                ok = bool(detail.get("ok")) if isinstance(detail, dict) else False
                message = (
                    str(detail.get("message") or "飞书审批通道可用")
                    if isinstance(detail, dict)
                    else "飞书审批通道检查未通过"
                )
                if not ok and message == "飞书审批通道可用":
                    message = "飞书审批通道检查未通过"
            elif channel.adapter_type == "feishu_bot":
                try:
                    webhook = decrypt_channel_endpoint(channel.endpoint_url)
                except ChannelSecretError:
                    raise ConflictError("飞书群机器人 Webhook 无法读取")
                if not webhook:
                    raise ConflictError("飞书群机器人缺少 Webhook 地址")
                ok = True
                message = "飞书群机器人通道已配置"
            elif channel.adapter_type == "telegram_bot":
                auth = channel.auth_config or {}
                routing = channel.routing_config or {}
                if not auth.get("bot_token") or not routing.get("chat_id"):
                    raise ConflictError("Telegram 通道缺少 Bot Token 或 Chat ID")
                ok = True
                message = "Telegram 通道已配置"
            else:
                if not str(channel.endpoint_url or "").strip():
                    raise ConflictError("发送通道缺少地址")
                ok = True
                message = "发送通道已配置"
        except Exception as exc:
            ok = False
            message = safe_business_error(exc, fallback="连接检查未通过，请检查通道配置。")
            detail = {"error": message}

        preset = dict(channel.message_preset or {})
        preset["health"] = {
            "ok": ok,
            "message": message,
            "detail": detail,
            "checked_at": checked_at.isoformat(),
        }
        channel.message_preset = preset
        await self.session.flush()
        return {
            "ok": ok,
            "message": message,
            "detail": detail,
            "checked_at": checked_at,
        }

    async def get_workspace_feishu_config(self, workspace_id: uuid.UUID) -> WorkspaceFeishuConfig | None:
        result = await self.session.execute(
            select(WorkspaceFeishuConfig).where(WorkspaceFeishuConfig.workspace_id == workspace_id)
        )
        return result.scalar_one_or_none()

    async def upsert_workspace_feishu_config(self, workspace_id: uuid.UUID, data) -> WorkspaceFeishuConfig:
        config = await self.get_workspace_feishu_config(workspace_id)
        app_id = str(data.app_id or "").strip()
        app_secret = None if data.app_secret is None else str(data.app_secret).strip()
        bot_token = (
            None if data.bot_verification_token is None else str(data.bot_verification_token).strip()
        )
        if not app_id:
            raise ConflictError("app_id is required")

        if config is None:
            if not app_secret:
                raise ConflictError("app_secret is required when creating workspace Feishu config")
            config = WorkspaceFeishuConfig(
                workspace_id=workspace_id,
                app_id=app_id,
                app_secret=app_secret,
                bot_verification_token=bot_token or None,
                is_active=bool(data.is_active),
            )
            self.session.add(config)
        else:
            config.app_id = app_id
            if app_secret:
                config.app_secret = app_secret
            if data.bot_verification_token is not None:
                config.bot_verification_token = bot_token or None
            config.is_active = bool(data.is_active)
            if not str(config.app_secret or "").strip():
                raise ConflictError("app_secret is required for workspace Feishu config")
        await self.session.flush()
        return config

    async def create_job(self, data) -> PublishingJob:
        review_channel = await self.get_channel(data.review_channel_id)
        if review_channel.workspace_id != data.workspace_id:
            raise ConflictError("review_channel_id must belong to workspace_id")
        dispatch_channel = None
        if data.dispatch_channel_id:
            dispatch_channel = await self.get_channel(data.dispatch_channel_id)
            if dispatch_channel.workspace_id != data.workspace_id:
                raise ConflictError("dispatch_channel_id must belong to workspace_id")

        creation = await self.session.get(Creation, data.creation_id)
        if creation is None:
            raise NotFoundError("Creation", str(data.creation_id))
        return await self.create_job_for_creation(
            workspace_id=data.workspace_id,
            creation=creation,
            review_channel=review_channel,
            dispatch_channel=dispatch_channel,
            scheduled_publish_at=getattr(data, "scheduled_publish_at", None),
        )

    async def create_job_for_creation(
        self,
        *,
        workspace_id: uuid.UUID,
        creation: Creation,
        review_channel: PublishingChannel,
        dispatch_channel: PublishingChannel | None = None,
        snapshot_overrides: dict[str, Any] | None = None,
        scheduled_publish_at: datetime | None = None,
    ) -> PublishingJob:
        if creation.workspace_id != workspace_id:
            raise ConflictError("creation_id must belong to workspace_id")
        if review_channel.workspace_id != workspace_id:
            raise ConflictError("review_channel_id must belong to workspace_id")
        if dispatch_channel and dispatch_channel.workspace_id != workspace_id:
            raise ConflictError("dispatch_channel_id must belong to workspace_id")

        snapshot = build_payload_snapshot(creation)
        snapshot["compliance_summary"] = await self._load_compliance_summary(creation.id)
        scheduled_at = _normalize_scheduled_publish_at(scheduled_publish_at)
        if scheduled_at is not None:
            scheduled_iso = scheduled_at.isoformat()
            snapshot["scheduled_publish_at"] = scheduled_iso
            snapshot["publish_date"] = scheduled_iso
        if snapshot_overrides:
            snapshot.update(snapshot_overrides)

        job = await self.job_repo.create(
            workspace_id=workspace_id,
            creation_id=creation.id,
            review_channel_id=review_channel.id,
            dispatch_channel_id=dispatch_channel.id if dispatch_channel else None,
            channel_id=review_channel.id,
            source_platform_id=snapshot.get("source_platform_id"),
            payload_snapshot=snapshot,
            review_status="queued",
            approval_status="pending",
            dispatch_status="not_requested",
            status="pending",
        )
        await self._freeze_prediction_for_job(job=job, creation=creation)
        if scheduled_at is not None and scheduled_at > _utcnow():
            await self.enqueue_review_delivery(job, scheduled_at=scheduled_at)
        elif review_channel.adapter_type == "feishu_approval":
            package = build_review_package(job.payload_snapshot)
            try:
                await self._deliver_stage(job, review_channel, package, stage="review")
            except RuntimeError:
                if job.review_status != "failed":
                    raise
        else:
            await self.enqueue_review_delivery(job)
        return job

    async def create_compatibility_approved_job(
        self,
        *,
        workspace_id: uuid.UUID,
        creation: Creation,
        snapshot_overrides: dict[str, Any] | None = None,
    ) -> PublishingJob:
        if creation.workspace_id != workspace_id:
            raise ConflictError("creation_id must belong to workspace_id")

        snapshot = build_payload_snapshot(creation)
        snapshot["compliance_summary"] = await self._load_compliance_summary(creation.id)
        snapshot["review_mode"] = "dam_compatibility_bypass"
        if snapshot_overrides:
            snapshot.update(snapshot_overrides)

        now = _utcnow()
        job = await self.job_repo.create(
            workspace_id=workspace_id,
            creation_id=creation.id,
            review_channel_id=None,
            dispatch_channel_id=None,
            channel_id=None,
            source_platform_id=snapshot.get("source_platform_id"),
            payload_snapshot=snapshot,
            review_status="delivered",
            approval_status="confirmed",
            dispatch_status="not_requested",
            review_delivered_at=now,
            confirmed_at=now,
            status="confirmed",
        )
        await self._freeze_prediction_for_job(job=job, creation=creation)
        await self.session.flush()
        return job

    async def create_real_dam_review_job(
        self,
        *,
        workspace_id: uuid.UUID,
        creation: Creation,
        requested_by_user_id: uuid.UUID,
        target_type: str,
        snapshot_overrides: dict[str, Any] | None = None,
    ) -> PublishingJob:
        """Freeze one immutable submission and enqueue its only DAM delivery path."""
        require_real_mode_configuration()
        if creation.workspace_id != workspace_id:
            raise ConflictError("creation_id must belong to workspace_id")
        binding = await dam_binding_resolver.resolve(
            self.session,
            local_user_id=requested_by_user_id,
            local_workspace_id=workspace_id,
        )
        contract_snapshot = build_dam_review_snapshot(
            creation,
            target_type=target_type,
        )
        snapshot = build_payload_snapshot(creation)
        snapshot["compliance_summary"] = await self._load_compliance_summary(creation.id)
        snapshot["review_mode"] = "dam_real"
        snapshot["dam_submission"] = contract_snapshot.model_dump(mode="json")
        snapshot["content_type"] = contract_snapshot.payload.content_type
        if snapshot_overrides:
            snapshot.update(snapshot_overrides)

        job = await self.job_repo.create(
            workspace_id=workspace_id,
            creation_id=creation.id,
            review_channel_id=None,
            dispatch_channel_id=None,
            channel_id=None,
            source_platform_id=snapshot.get("source_platform_id"),
            payload_snapshot=snapshot,
            snapshot_hash=contract_snapshot.hash,
            review_status="queued",
            approval_status="pending",
            dispatch_status="not_requested",
            status="pending",
        )
        await self._freeze_prediction_for_job(job=job, creation=creation)
        from app.application.task_service import enqueue_task

        params = DamReviewSubmitTaskParams(
            contract_version="dam-content.v1",
            local_user_id=requested_by_user_id,
            local_workspace_id=workspace_id,
            observed_dam_actor_id=binding.dam_actor_id,
            observed_dam_workspace_id=binding.dam_workspace_id,
            publishing_job_id=job.id,
            snapshot_hash=contract_snapshot.hash,
            target_type=target_type,
        )
        await enqueue_task(
            self.session,
            task_type="dam.review.submit",
            entity_type="publish_job",
            entity_id=job.id,
            params=params.model_dump(mode="json", exclude_none=True),
            unique_key=f"review:{job.id}:{contract_snapshot.hash}",
            max_attempts=5,
        )
        await self.session.flush()
        return job

    async def list_dam_finished_videos(
        self,
        *,
        local_user_id: uuid.UUID,
        local_workspace_id: uuid.UUID,
        page: int,
        page_size: int,
        q: str | None = None,
    ):
        require_real_mode_configuration()
        binding = await dam_binding_resolver.resolve(
            self.session,
            local_user_id=local_user_id,
            local_workspace_id=local_workspace_id,
        )
        query: dict[str, Any] = {
            "review_status": "approved",
            "availability": "available",
            "page": page,
            "page_size": page_size,
        }
        if str(q or "").strip():
            query["q"] = str(q).strip()
        return await get_dam_contract_client().list_videos(
            binding=binding,
            query=query,
        )

    async def get_dam_finished_video(
        self,
        *,
        local_user_id: uuid.UUID,
        local_workspace_id: uuid.UUID,
        video_id: uuid.UUID,
    ) -> DamFinishedVideoProjection:
        require_real_mode_configuration()
        binding = await dam_binding_resolver.resolve(
            self.session,
            local_user_id=local_user_id,
            local_workspace_id=local_workspace_id,
        )
        video = await get_dam_contract_client().get_video(
            binding=binding,
            video_id=video_id,
        )
        if video.workspace_id != binding.dam_workspace_id:
            raise DamContractError("WORKSPACE_MISMATCH", "Video belongs to another Workspace", 403)
        return video

    async def create_job_from_dam_finished_video(
        self,
        *,
        local_user_id: uuid.UUID,
        local_workspace_id: uuid.UUID,
        video_id: uuid.UUID,
    ) -> PublishingJob:
        video = await self.get_dam_finished_video(
            local_user_id=local_user_id,
            local_workspace_id=local_workspace_id,
            video_id=video_id,
        )
        if video.review_status != "approved" or video.availability != "available":
            raise DamContractError(
                "SOURCE_UNAVAILABLE",
                "Only approved available finished video can be selected",
                409,
            )
        source_job = await self.get_job(video.source_script_submission_id)
        if source_job.workspace_id != local_workspace_id:
            raise DamContractError("WORKSPACE_MISMATCH", "Source script belongs to another Workspace", 403)
        if (
            source_job.approval_status != "confirmed"
            or str((source_job.payload_snapshot or {}).get("content_type") or "") != "script"
            or source_job.snapshot_hash != video.source_script_snapshot_hash
        ):
            raise DamContractError(
                "SOURCE_SCRIPT_INVALID",
                "Finished video source script is not the confirmed immutable submission",
                409,
            )
        existing_jobs = (
            await self.session.execute(
                select(PublishingJob).where(PublishingJob.workspace_id == local_workspace_id)
            )
        ).scalars().all()
        for existing in existing_jobs:
            ref = (existing.remote_refs or {}).get("dam_finished_video")
            if isinstance(ref, dict) and str(ref.get("id")) == str(video.id):
                raise ConflictError("Finished video already has a publishing job")

        video_snapshot = video.model_dump(mode="json")
        frozen_hash = canonical_json_sha256(video_snapshot)
        payload_snapshot = {
            "creation_id": str(source_job.creation_id),
            "workspace_id": str(local_workspace_id),
            "offer_id": (source_job.payload_snapshot or {}).get("offer_id"),
            "title": video.title,
            "content": (source_job.payload_snapshot or {}).get("content") or "",
            "content_type": "video",
            "tags": list((source_job.payload_snapshot or {}).get("tags") or []),
            "cover_image_url": None,
            "structured_content": {
                "primary_finished_video": video_snapshot,
                "source_script_publishing_job_id": str(source_job.id),
            },
            "source_app": "dam_finished_video",
            "source_note": None,
            "source_platform_id": source_job.source_platform_id,
            "review_mode": "dam_finished_video",
            "source_script_publishing_job_id": str(source_job.id),
            "source_script_snapshot_hash": source_job.snapshot_hash,
            "dam_finished_video": video_snapshot,
        }
        now = _utcnow()
        job = await self.job_repo.create(
            workspace_id=local_workspace_id,
            creation_id=source_job.creation_id,
            review_channel_id=None,
            dispatch_channel_id=None,
            channel_id=None,
            source_platform_id=source_job.source_platform_id,
            payload_snapshot=payload_snapshot,
            snapshot_hash=frozen_hash,
            review_status="delivered",
            approval_status="confirmed",
            dispatch_status="not_requested",
            review_delivered_at=now,
            confirmed_at=now,
            status="confirmed",
            remote_refs={
                "dam_finished_video": {
                    **video_snapshot,
                    "source_script_publishing_job_id": str(source_job.id),
                    "source_script_snapshot_hash": source_job.snapshot_hash,
                    "source_deleted": False,
                }
            },
        )
        source_creation = await self.session.get(Creation, source_job.creation_id)
        if source_creation is not None:
            await self._freeze_prediction_for_job(job=job, creation=source_creation)
        await self.session.flush()
        return job

    async def get_job(self, job_id: uuid.UUID) -> PublishingJob:
        job = await self.job_repo.get_by_id(job_id)
        if job is None:
            raise NotFoundError("PublishingJob", str(job_id))
        return job

    async def list_jobs(
        self,
        workspace_id: uuid.UUID,
        *,
        status_bucket: str | None = None,
        q: str | None = None,
        source_platform_id: str | None = None,
        platform: str | None = None,
        content_type: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[PublishingJob], int]:
        offset = (page - 1) * page_size
        return await self.job_repo.list_by_workspace(
            workspace_id,
            status_bucket=status_bucket,
            q=q,
            source_platform_id=source_platform_id,
            platform=platform,
            content_type=content_type,
            offset=offset,
            limit=page_size,
        )

    async def confirm_job(self, job_id: uuid.UUID) -> PublishingJob:
        job = await self.get_job(job_id)
        if (job.payload_snapshot or {}).get("review_mode") == "dam_real":
            raise ConflictError(
                "Real review decisions require a signed review callback"
            )
        if job.approval_status == "rejected":
            raise ConflictError("Rejected jobs cannot be confirmed")
        if job.approval_status == "confirmed":
            raise ConflictError("Job already confirmed")
        if job.review_status != "delivered":
            raise ConflictError("Only delivered review jobs can be confirmed")
        job.approval_status = "confirmed"
        job.confirmed_at = _utcnow()
        if job.dispatch_channel_id:
            job.dispatch_status = "queued"
            await self.enqueue_dispatch_delivery(job)
        await self._refresh_compat_fields(job)
        await self.session.flush()
        return job

    async def reject_job(self, job_id: uuid.UUID) -> PublishingJob:
        job = await self.get_job(job_id)
        if (job.payload_snapshot or {}).get("review_mode") == "dam_real":
            raise ConflictError(
                "Real review decisions require a signed review callback"
            )
        if job.approval_status == "confirmed":
            raise ConflictError("Confirmed jobs cannot be rejected")
        if job.approval_status == "rejected":
            raise ConflictError("Job already rejected")
        if job.review_status != "delivered":
            raise ConflictError("Only delivered review jobs can be rejected")
        job.approval_status = "rejected"
        await self._refresh_compat_fields(job)
        await self.session.flush()
        return job

    async def retry_job(self, job_id: uuid.UUID) -> PublishingJob:
        job = await self.get_job(job_id)
        if job.review_status == "failed":
            if job.retry_count_review >= job.max_retries:
                raise ConflictError("Review stage reached max retries")
            job.review_status = "queued"
            job.last_error = None
            if (job.payload_snapshot or {}).get("review_mode") == "dam_real":
                _assert_dam_job_snapshot_hash(job)
                previous = (
                    await self.session.execute(
                        select(TaskRun)
                        .where(
                            TaskRun.entity_type == "publish_job",
                            TaskRun.entity_id == job.id,
                            TaskRun.task_type == "dam.review.submit",
                        )
                        .order_by(TaskRun.created_at.desc())
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if previous is None:
                    raise ConflictError("DAM review retry facts are unavailable")
                previous_params = DamReviewSubmitTaskParams.model_validate_json(
                    json.dumps(previous.params or {}),
                    strict=True,
                )
                binding = await dam_binding_resolver.resolve(
                    self.session,
                    local_user_id=previous_params.local_user_id,
                    local_workspace_id=job.workspace_id,
                )
                params = previous_params.model_copy(
                    update={
                        "observed_dam_actor_id": binding.dam_actor_id,
                        "observed_dam_workspace_id": binding.dam_workspace_id,
                        "scheduled_at": None,
                    }
                )
                from app.application.task_service import enqueue_task

                await enqueue_task(
                    self.session,
                    task_type="dam.review.submit",
                    entity_type="publish_job",
                    entity_id=job.id,
                    params=params.model_dump(mode="json", exclude_none=True),
                    unique_key=f"review:{job.id}:{job.snapshot_hash}",
                    max_attempts=5,
                )
            else:
                await self.enqueue_review_delivery(job)
        elif job.dispatch_status == "failed":
            if job.retry_count_dispatch >= job.max_retries:
                raise ConflictError("Dispatch stage reached max retries")
            if job.approval_status != "confirmed":
                raise ConflictError("Only confirmed jobs can retry dispatch")
            job.dispatch_status = "queued"
            job.last_error = None
            await self.enqueue_dispatch_delivery(job)
        else:
            raise ConflictError("Only failed jobs can be retried")
        await self._refresh_compat_fields(job)
        await self.session.flush()
        return job

    async def confirm_user_sent(
        self,
        job_id: uuid.UUID,
        *,
        actor_user_id: uuid.UUID,
    ) -> PublishingJob:
        """Record an irreversible user assertion without rewriting the draft fact."""
        job = await self.get_job(job_id)
        refs = dict(job.remote_refs or {})
        external_raw = refs.get("external_execution")
        if not isinstance(external_raw, dict):
            raise ConflictError("A confirmed draft fact is required before confirming send")
        external = ExternalExecutionRef.model_validate(external_raw)
        if external.status == "user_confirmed_sent":
            return job
        if external.status == "completed":
            raise ConflictError("Historical platform-completed jobs keep their platform confirmation fact")
        if external.status not in {"draft_saved", "local_draft_saved"}:
            raise ConflictError("Only draft_saved or local_draft_saved jobs can be confirmed as sent")

        confirmed_at = _utcnow()
        updated = external.model_copy(
            update={
                "draft_status": external.status,
                "status": "user_confirmed_sent",
                "status_summary": "用户已发送（未由平台核验）",
                "user_confirmation": UserSendConfirmationAudit(
                    actor_user_id=actor_user_id,
                    confirmed_at=confirmed_at,
                ),
            }
        )
        refs["external_execution"] = updated.model_dump(mode="json")
        job.remote_refs = refs
        await self._refresh_compat_fields(job)
        await self.session.flush()
        return job

    async def update_job_metrics(
        self,
        job_id: uuid.UUID,
        data,
        *,
        actor_user_id: uuid.UUID | None = None,
    ) -> PublishingJob:
        job = await self.get_job(job_id)
        if job.approval_status != "confirmed":
            raise ConflictError("Only confirmed jobs can record actual metrics")

        if data.is_catalog_snapshot:
            if actor_user_id is None:
                raise ConflictError("Authenticated actor is required for a manual snapshot")
            return await self._update_manual_catalog_snapshot(
                job,
                data,
                actor_user_id=actor_user_id,
            )

        creation = await self.session.get(Creation, job.creation_id)
        if creation is None:
            raise ConflictError("Publishing job Creation is unavailable")
        payload = dict(job.payload_snapshot or {})
        structured = dict(creation.structured_content or {})
        platform = str(
            job.source_platform_id
            or payload.get("source_platform_id")
            or payload.get("platform_id")
            or structured.get("platform_id")
            or structured.get("platform")
            or ""
        ).strip()
        if not platform:
            raise ConflictError("Metrics require an explicit platform")
        prediction_snapshot = await self._bound_prediction_for_metrics(job=job, platform=platform)
        refs = dict(job.remote_refs or {})
        existing_actual_metrics = dict(refs.get("actual_metrics") or {})
        actual_metrics = {
            "published_at": data.published_at.isoformat(),
            "source": data.source,
            "cost": data.cost,
            "revenue": data.revenue,
            "conversions": data.conversions,
            "actual_spend": data.cost,
            "actual_spend_cny": (
                float(data.cost) * float(data.exchange_rate_to_cny)
                if data.cost is not None
                else None
            ),
            "direct_attributed_net_revenue": data.revenue,
            "direct_attributed_net_revenue_cny": (
                float(data.revenue) * float(data.exchange_rate_to_cny)
                if data.revenue is not None
                else None
            ),
            "revenue_attribution": (
                "direct_attribution"
                if data.revenue is not None
                else "conversion_estimate"
                if data.conversions is not None
                else "unavailable"
            ),
            "currency": data.currency,
            "timezone": data.timezone,
            "exchange_rate_to_cny": data.exchange_rate_to_cny,
            "attribution_window_days": data.attribution_window_days,
            "recorded_at": _utcnow().isoformat(),
            "prediction_snapshot_id": str(prediction_snapshot.id),
            "prediction_profile": prediction_snapshot.profile,
            "prediction_mode": prediction_snapshot.mode,
        }
        if "content_performance" in existing_actual_metrics:
            actual_metrics["content_performance"] = existing_actual_metrics["content_performance"]
        if data.impressions is not None:
            actual_metrics["impressions"] = data.impressions
        refs["actual_metrics"] = actual_metrics
        job.remote_refs = refs
        await self._refresh_compat_fields(job)
        await self.session.flush()

        # ---- closed-loop: update WorkspaceKOLRelation.average_roi_p50 ----
        await self._update_kol_avg_roi(job)
        # ---------------------------------------------------------------
        from app.application.strategy_simulation_service import StrategyLearningService

        await StrategyLearningService(self.session).refresh_for_job(job)

        return job

    async def _update_manual_catalog_snapshot(
        self,
        job: PublishingJob,
        data,
        *,
        actor_user_id: uuid.UUID,
    ) -> PublishingJob:
        refs = dict(job.remote_refs or {})
        external_raw = refs.get("external_execution")
        if not isinstance(external_raw, dict):
            raise ConflictError("User-confirmed send or historical platform completion is required")
        external = ExternalExecutionRef.model_validate(external_raw)
        if external.status not in {"user_confirmed_sent", "completed"}:
            raise ConflictError("Manual platform metrics require user_confirmed_sent or completed")

        try:
            platform_key = normalize_platform_key(data.platform_key)
            content_type_key = str(
                data.content_type_key or default_content_type(platform_key)
            ).strip().lower()
            definitions = applicable_metrics(platform_key, content_type_key)
        except ValueError as exc:
            raise ConflictError(str(exc)) from exc
        if not definitions:
            raise ConflictError("Per-content metrics are unsupported for this platform/content type")
        try:
            prediction_snapshot = await self._bound_prediction_for_metrics(
                job=job,
                platform=platform_key,
            )
        except ValueError as exc:
            # Unsupported Oransim platform aliases must surface as a stable
            # business conflict, never as an unhandled 500 during a manual
            # metrics write. The metrics contract still requires an immutable
            # PublishingJob × platform × prediction snapshot binding.
            raise ConflictError(str(exc)) from exc
        if data.impressions is not None:
            raise ConflictError("Catalog snapshots derive impressions from catalog raw fields")

        definition_by_key = {item.key: item for item in definitions}
        supplied = dict(data.content_performance or {})
        try:
            supplied = normalize_raw_metric_fields(platform_key, content_type_key, supplied)
            unavailable = {}
            for raw_key, reason in dict(data.unavailable_fields or {}).items():
                normalized_unavailable = normalize_raw_metric_fields(
                    platform_key,
                    content_type_key,
                    {raw_key: 0},
                )
                canonical_key = next(iter(normalized_unavailable))
                if canonical_key in unavailable:
                    raise ValueError(f"Conflicting aliases supplied for metric '{canonical_key}'")
                unavailable[canonical_key] = str(reason).strip()
        except ValueError as exc:
            raise ConflictError(str(exc)) from exc
        provisional = sorted(
            key
            for key in supplied
            if definition_by_key[key].requiredness == "provisional"
        )
        if provisional:
            raise ConflictError(f"Provisional metric fields are not writable: {', '.join(provisional)}")

        normalized_values: dict[str, int | float] = {}
        for key, raw_value in supplied.items():
            if isinstance(raw_value, bool) or not isinstance(raw_value, (int, float)):
                raise ConflictError(f"Metric '{key}' must be numeric")
            if raw_value < 0:
                raise ConflictError(f"Metric '{key}' cannot be negative")
            definition = definition_by_key[key]
            if definition.value_type == "count":
                if float(raw_value).is_integer() is False:
                    raise ConflictError(f"Metric '{key}' must be a whole number")
                normalized_values[key] = int(raw_value)
            else:
                normalized_values[key] = float(raw_value)
        for key, reason in unavailable.items():
            if not reason:
                raise ConflictError(f"Unavailable reason is required for metric '{key}'")
            if key in normalized_values:
                raise ConflictError(f"Metric '{key}' cannot have both a value and unavailable reason")
            if definition_by_key[key].requiredness == "provisional":
                raise ConflictError(f"Provisional metric '{key}' does not require an unavailable answer")

        missing_required = sorted(
            item.key
            for item in definitions
            if item.requiredness == "required_when_visible"
            and item.key not in normalized_values
            and item.key not in unavailable
        )
        if missing_required:
            raise ConflictError(
                "Required visible metrics need a value or unavailable reason: "
                + ", ".join(missing_required)
            )

        if data.evidence_asset_id is not None:
            asset = await self.session.get(Asset, data.evidence_asset_id)
            if asset is None or asset.workspace_id != job.workspace_id:
                raise ConflictError("evidence_asset_id must reference an Asset in the publishing job workspace")

        now = _utcnow()
        snapshot_at = _as_utc(data.snapshot_at)
        attribution_anchor = _as_utc(
            (
                external.user_confirmation.confirmed_at
                if external.user_confirmation is not None
                else None
            )
            or external.platform_timestamp
            or external.executed_at
            or external.confirmed_at
            or job.sent_at
            or snapshot_at
        )
        matures_at = attribution_anchor + timedelta(days=data.attribution_window_days)
        exchange_rate = float(data.exchange_rate_to_cny)
        content_engagement_rate, engagement_rate_context = derive_content_engagement_rate(
            platform_key,
            content_type_key,
            normalized_values,
        )
        engagement_rate_context = {
            **engagement_rate_context,
            "observation_source": data.source,
            "snapshot_at": snapshot_at.isoformat(),
            "currency": data.currency,
            "timezone": data.timezone,
            "exchange_rate_to_cny": exchange_rate,
            "attribution_window_days": data.attribution_window_days,
            "attribution_anchor_at": attribution_anchor.isoformat(),
            "matures_at": matures_at.isoformat(),
        }
        normalized_payload = {
            "platform_key": platform_key,
            "content_type_key": content_type_key,
            "snapshot_at": snapshot_at.isoformat(),
            "source": data.source,
            "source_reference": data.source_reference,
            "evidence_asset_id": str(data.evidence_asset_id) if data.evidence_asset_id else None,
            "cost": data.cost,
            "revenue": data.revenue,
            "conversions": data.conversions,
            "impressions": data.impressions,
            "currency": data.currency,
            "timezone": data.timezone,
            "exchange_rate_to_cny": exchange_rate,
            "attribution_window_days": data.attribution_window_days,
            "attribution_anchor_at": attribution_anchor.isoformat(),
            "matures_at": matures_at.isoformat(),
            "content_performance": normalized_values,
            "content_engagement_rate": content_engagement_rate,
            "engagement_rate_context": engagement_rate_context,
            "unavailable_fields": unavailable,
            "prediction_snapshot_id": str(prediction_snapshot.id),
        }

        existing_actual_metrics = dict(refs.get("actual_metrics") or {})
        existing_manual = existing_actual_metrics.get("manual_snapshot")
        if isinstance(existing_manual, dict) and existing_manual.get("snapshot_at"):
            existing_at = _as_utc(datetime.fromisoformat(str(existing_manual["snapshot_at"]).replace("Z", "+00:00")))
            if snapshot_at < existing_at:
                raise ConflictError("snapshot_at cannot be older than the current manual snapshot")
            if snapshot_at == existing_at:
                existing_payload = {
                    key: existing_manual.get(key)
                    for key in normalized_payload
                }
                if existing_payload == normalized_payload:
                    return job
                raise ConflictError("A different manual snapshot already exists at snapshot_at")

        performance = ContentPerformanceMetrics(
            **normalized_values,
            content_engagement_rate=content_engagement_rate,
            engagement_rate_context=engagement_rate_context,
            snapshot_at=snapshot_at,
            source="manual",
            recorded_at=now,
        ).model_dump(mode="json", exclude_none=True)
        previous_performance = existing_actual_metrics.get("content_performance")
        history = list(existing_actual_metrics.get("content_performance_history") or [])
        if isinstance(previous_performance, dict) and previous_performance != performance:
            history.append(previous_performance)

        actual_metrics = dict(existing_actual_metrics)
        actual_metrics.update(
            {
                "published_at": snapshot_at.isoformat(),
                "platform_key": platform_key,
                "content_type_key": content_type_key,
                "source": data.source,
                "cost": data.cost,
                "revenue": data.revenue,
                "conversions": data.conversions,
                "actual_spend": data.cost,
                "actual_spend_cny": (
                    float(data.cost) * exchange_rate if data.cost is not None else None
                ),
                "direct_attributed_net_revenue": data.revenue,
                "direct_attributed_net_revenue_cny": (
                    float(data.revenue) * exchange_rate if data.revenue is not None else None
                ),
                "revenue_attribution": (
                    "direct_attribution"
                    if data.revenue is not None
                    else "conversion_estimate"
                    if data.conversions is not None
                    else "unavailable"
                ),
                "currency": data.currency,
                "timezone": data.timezone,
                "exchange_rate_to_cny": exchange_rate,
                "attribution_window_days": data.attribution_window_days,
                "attribution_anchor_at": attribution_anchor.isoformat(),
                "matures_at": matures_at.isoformat(),
                "recorded_at": now.isoformat(),
                "prediction_snapshot_id": str(prediction_snapshot.id),
                "prediction_profile": prediction_snapshot.profile,
                "prediction_mode": prediction_snapshot.mode,
                "content_performance": performance,
                "manual_snapshot": {
                    **normalized_payload,
                    "snapshot_id": str(uuid.uuid4()),
                    "actor_user_id": str(actor_user_id),
                    "recorded_at": now.isoformat(),
                },
            }
        )
        if history:
            actual_metrics["content_performance_history"] = history

        mapped_impressions = next(
            (
                normalized_values[item.key]
                for item in definitions
                if item.mapping_target == "impressions" and item.key in normalized_values
            ),
            None,
        )
        if mapped_impressions is not None:
            actual_metrics["impressions"] = int(mapped_impressions)
        else:
            actual_metrics.pop("impressions", None)

        refs["actual_metrics"] = actual_metrics
        job.remote_refs = refs
        await self._refresh_compat_fields(job)
        await self.session.flush()

        # Recompute consumers even for a non-ROI replacement so a previously
        # eligible snapshot is removed from learning rather than left stale.
        await self._update_kol_avg_roi(job)
        from app.application.strategy_simulation_service import StrategyLearningService

        await StrategyLearningService(self.session).refresh_for_job(job)
        return job

    async def apply_dam_review_callback(
        self,
        data: DamReviewCallbackRequest,
    ) -> tuple[PublishingJob, str]:
        job = await self.get_job(data.source_submission_id)
        if job.workspace_id is None or job.snapshot_hash is None:
            raise ConflictError("Callback target is not a real DAM review submission")
        _assert_dam_job_snapshot_hash(job)
        if job.snapshot_hash != data.snapshot_hash:
            raise DamContractError(
                "SNAPSHOT_HASH_CONFLICT",
                "Callback snapshot does not match the immutable submission",
                409,
            )
        refs = dict(job.remote_refs or {})
        existing = refs.get("dam_review")
        if not isinstance(existing, dict):
            raise ConflictError("DAM review delivery reference is missing")
        if str(existing.get("review_task_id")) != str(data.review_task_id):
            raise DamContractError("REVIEW_TASK_MISMATCH", "Review task does not match", 409)
        if str(existing.get("dam_workspace_id")) != str(data.workspace_id):
            raise DamContractError("WORKSPACE_MISMATCH", "Callback workspace does not match", 403)

        current_version = int(existing.get("task_version") or 0)
        requested_approval = "confirmed" if data.approval_status == "approved" else "rejected"
        if data.task_version < current_version:
            return job, "stale"
        if job.approval_status in {"confirmed", "rejected"}:
            if job.approval_status != requested_approval:
                raise DamContractError(
                    "REVIEW_TERMINAL_CONFLICT",
                    "A terminal approval result cannot be reversed",
                    409,
                )
            return job, "stale"
        if data.task_version == current_version and existing.get("status") != data.approval_status:
            raise DamContractError(
                "REVIEW_VERSION_CONFLICT",
                "Review task version was reused for another result",
                409,
            )

        now = _utcnow()
        refs["dam_review"] = {
            **existing,
            "status": data.approval_status,
            "task_version": data.task_version,
            "review_comment": data.review_comment,
            "reject_reason": data.reject_reason,
            "reviewed_by": str(data.reviewer["reviewer_id"]),
            "reviewed_at": data.reviewed_at.isoformat(),
            "updated_at": now.isoformat(),
        }
        job.remote_refs = refs
        job.review_status = "delivered"
        job.approval_status = requested_approval
        if requested_approval == "confirmed":
            job.confirmed_at = data.reviewed_at
        job.last_error = None
        await self._refresh_compat_fields(job)
        await self.session.flush()
        return job, "applied"

    async def submit_external_execution_task(
        self,
        *,
        job: PublishingJob,
        platform_account: PlatformAccount,
        mode: PublishMode,
        scheduled_at: datetime | None = None,
        requested_by_user_id: uuid.UUID | None = None,
    ) -> TaskRun:
        if job.approval_status != "confirmed":
            raise ConflictError("Only confirmed publishing jobs can be submitted to external executors")
        finished_video_ref = (getattr(job, "remote_refs", None) or {}).get(
            "dam_finished_video"
        )
        if isinstance(finished_video_ref, dict):
            if requested_by_user_id is None:
                raise ConflictError("Authenticated actor is required for finished video execution")
            binding = await dam_binding_resolver.resolve(
                self.session,
                local_user_id=requested_by_user_id,
                local_workspace_id=job.workspace_id,
            )
            current_video = await get_dam_contract_client().get_video(
                binding=binding,
                video_id=uuid.UUID(str(finished_video_ref.get("id") or "")),
            )
            _assert_finished_video_matches(
                current_video,
                finished_video_ref,
                expected_workspace_id=binding.dam_workspace_id,
            )
        if platform_account.workspace_id != job.workspace_id:
            raise ConflictError("platform_account_id must belong to the publishing job workspace")
        if not platform_account.is_active:
            raise ConflictError("platform account is inactive")
        verified_at = getattr(platform_account, "last_verified_at", None)
        if not verified_at:
            raise ConflictError("platform account must be verified before external publish")
        normalized_verified_at = verified_at if verified_at.tzinfo else verified_at.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) - normalized_verified_at > timedelta(hours=24):
            platform_account.last_verified_at = None
            raise ConflictError("平台账号验证已过期，请先在设置页重新验证")

        platform = str(platform_account.platform)
        if mode == "direct" and platform in {"xiaohongshu", "wechat_official_account"}:
            raise ConflictError("covered platform executor supports draft mode only")

        refs = dict(getattr(job, "remote_refs", None) or {})
        existing_external = refs.get("external_execution")
        if isinstance(existing_external, dict) and existing_external.get("task_run_id"):
            raise ConflictError("该 publishing job 已经有一次草稿写入尝试，后续只能执行只读核验")

        permissions = platform_account.permissions_json or {}
        allowed_modes = [str(item) for item in permissions.get("allowed_modes") or []]
        if mode == "direct" and "direct" not in allowed_modes:
            raise ConflictError("platform account must explicitly allow direct publish mode")
        if allowed_modes and mode not in allowed_modes:
            raise ConflictError("platform account does not allow this publish mode")
        if mode == "direct" and not settings.CONTENT_EXECUTOR_ALLOW_DIRECT:
            raise ConflictError("direct publish requires CONTENT_EXECUTOR_ALLOW_DIRECT=true")

        if mode == "direct" and platform == "wechat_official_account" and platform_account.auth_type != "api_token":
            raise ConflictError("WeChat Official Account direct publish requires api_token auth_type")

        creation_snapshot = _build_execution_creation_snapshot(job)
        asset_refs = _build_execution_asset_refs(job)
        platform_payload = await build_platform_payload_summary(
            self.session,
            platform=platform,
            creation=creation_snapshot,
            assets=asset_refs,
        )

        params = PublishExecutionTaskParams(
            workspace_id=job.workspace_id,
            publishing_job_id=job.id,
            creation_id=job.creation_id,
            platform_account_id=platform_account.id,
            platform=platform,
            mode=mode,
            executor_key=_EXECUTOR_KEYS.get(platform, f"external.{platform}.publish"),
            creation_snapshot=creation_snapshot,
            assets=asset_refs,
            platform_payload=platform_payload,
            remote_id_required=bool(permissions.get("remote_id_required", True)),
            requested_by_user_id=requested_by_user_id,
        )
        from app.application.task_service import enqueue_task

        task = await enqueue_task(
            self.session,
            task_type="publish.external.execute",
            entity_type="publish_job",
            entity_id=job.id,
            params=params.model_dump(mode="json"),
            unique_key=f"publish.external.execute:{job.id}:{platform_account.id}:{mode}",
            max_attempts=1,
            scheduled_at=scheduled_at,
        )
        refs["external_execution"] = ExternalExecutionRef(
            platform=platform,
            platform_account_id=platform_account.id,
            mode=mode,
            task_run_id=task.id,
            status="submitted",
            status_summary="草稿任务已提交，正在等待执行回执。",
            evidence_refs=[],
            executed_at=_utcnow(),
        ).model_dump(mode="json")
        job.remote_refs = refs
        job.last_error = None
        return task

    async def submit_external_publish_poll_task(
        self,
        task_run: TaskRun,
        *,
        scheduled_at: datetime | None = None,
        poll_attempt: int = 0,
        deadline_at: datetime | None = None,
    ) -> TaskRun:
        raise_platform_automation_disabled()

    async def restart_external_publish_poll_task(self, task_run: TaskRun) -> TaskRun:
        raise_platform_automation_disabled()

    async def submit_external_draft_confirmation_task(self, source_task: TaskRun) -> TaskRun:
        source = PublishExecutionTaskParams.model_validate(source_task.params or {})
        job = await self.get_job(source.publishing_job_id)
        external = _external_execution_from_job(job)
        if external.status not in {"failed", "manual_required"}:
            raise ConflictError("Only failed or manual-required draft executions can be rechecked")
        manifest_path = Path(settings.CONTENT_EXECUTOR_ARTIFACT_DIR) / str(source_task.id) / "manifest.json"
        if not manifest_path.is_file():
            raise ConflictError("source draft evidence manifest is unavailable")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        raw = manifest.get("raw") if isinstance(manifest, dict) else None
        baseline_ids = raw.get("baseline_ids") if isinstance(raw, dict) else None
        if not isinstance(baseline_ids, list):
            raise ConflictError("source draft evidence has no baseline_ids")
        ended_at = datetime.fromisoformat(str(manifest["created_at"]).replace("Z", "+00:00"))
        params = PublishDraftConfirmationTaskParams(
            workspace_id=source.workspace_id,
            publishing_job_id=source.publishing_job_id,
            platform_account_id=source.platform_account_id,
            platform=source.platform,
            source_task_run_id=source_task.id,
            expected_title=source.platform_payload.title if source.platform_payload else source.creation_snapshot.title,
            baseline_ids=[str(item) for item in baseline_ids],
            window_started_at=source_task.created_at,
            window_ended_at=ended_at,
        )
        from app.application.task_service import enqueue_task
        return await enqueue_task(
            self.session,
            task_type="publish.external.draft.confirm",
            entity_type="publish_job",
            entity_id=job.id,
            params=params.model_dump(mode="json"),
            unique_key=f"publish.external.draft.confirm:{source_task.id}",
            max_attempts=1,
        )

    async def submit_external_metrics_pull_task(
        self,
        task_run: TaskRun,
        *,
        scheduled_at: datetime | None = None,
    ) -> TaskRun:
        raise_platform_automation_disabled()

    async def record_public_candidates(
        self,
        job_id: uuid.UUID,
        candidates: list[PublicContentCandidateEvidence],
        *,
        status_summary: str | None,
    ) -> PublishingJob:
        """Persist server identities while keeping the established draft fact intact."""
        job = await self.get_job(job_id)
        refs = dict(job.remote_refs or {})
        external = refs.get("external_execution")
        if not isinstance(external, dict):
            raise ConflictError("external_execution is required before recording public candidates")
        external = dict(external)
        external["public_candidates"] = [candidate.model_dump(mode="json") for candidate in candidates]
        external["public_observation_status"] = "manual_required"
        external["public_observation_error"] = None
        if status_summary:
            external["status_summary"] = status_summary
        # Validate the complete ledger before persistence; draft/local status is preserved.
        ExternalExecutionRef.model_validate(external)
        refs["external_execution"] = external
        job.remote_refs = refs
        job.last_error = None
        await self.session.flush()
        return job

    async def confirm_public_candidate(
        self,
        *,
        job_id: uuid.UUID,
        source_task: TaskRun,
        public_url: str,
        actor_user_id: uuid.UUID,
        authority: str,
    ) -> tuple[PublishingJob, TaskRun]:
        """Bind one stored creator-notes candidate and reuse the existing metrics task."""
        job = await self.get_job(job_id)
        refs = dict(job.remote_refs or {})
        external_raw = refs.get("external_execution")
        if not isinstance(external_raw, dict):
            raise ConflictError("external_execution is required before confirming a candidate")
        external = ExternalExecutionRef.model_validate(external_raw)
        if external.platform != "xiaohongshu" or external.status not in {"local_draft_saved", "draft_saved"}:
            raise ConflictError("Only an unbound Xiaohongshu draft can confirm a public candidate")
        selected = next((item for item in external.public_candidates if item.public_url == public_url), None)
        if selected is None:
            raise ConflictError("Public candidate URL is not present in the latest audited observation")
        if selected.remote_id.startswith("s:"):
            raise ConflictError("A local draft key cannot become a public note identity")
        confirmed_at = _utcnow()
        audit = PublicCandidateConfirmationAudit(
            actor_user_id=actor_user_id,
            authority=authority,
            public_url=selected.public_url,
            evidence_ref=selected.evidence_ref,
            confirmed_at=confirmed_at,
        )
        updated = external.model_copy(
            update={
                "status": "completed",
                "remote_id": selected.remote_id,
                "remote_url": selected.public_url,
                "platform_timestamp": selected.published_at,
                "confirmed_at": confirmed_at,
                "public_observation_status": "completed",
                "public_observation_error": None,
                "public_candidate_confirmation": audit,
                "status_summary": "公开笔记候选已由授权用户确认。",
                "evidence_refs": list(dict.fromkeys([*external.evidence_refs, *([selected.evidence_ref] if selected.evidence_ref else [])])),
            }
        )
        job = await self.record_external_execution_success(job.id, updated)
        # Superseded product path: keep historical candidate code readable but
        # never schedule a delayed metrics pull from it.
        return job, source_task

    async def record_external_execution_success(
        self,
        job_id: uuid.UUID,
        data: ExternalExecutionRef | dict[str, Any],
    ) -> PublishingJob:
        job = await self.get_job(job_id)
        try:
            ref = data if isinstance(data, ExternalExecutionRef) else ExternalExecutionRef.model_validate(data)
        except ValidationError:
            payload = data if isinstance(data, dict) else data.model_dump(mode="json")
            status = str(payload.get("status") or "")
            error_code = (
                "REMOTE_ID_NOT_FOUND"
                if status in {"completed", "draft_saved"} and not str(payload.get("remote_id") or "").strip()
                else "EXTERNAL_EXECUTION_SCHEMA_INVALID"
            )
            return await self.record_external_execution_failure(
                job.id,
                PublishLastError(
                    error_code=error_code,
                    stage="fetch_artifact",
                    message="External execution result did not satisfy the ledger schema",
                    debug_refs=_string_list(payload.get("evidence_refs")),
                    retryable=True,
                    failed_at=_utcnow(),
                ),
            )

        refs = dict(job.remote_refs or {})
        existing_external = refs.get("external_execution")
        if isinstance(existing_external, dict):
            if not ref.platform_account_id and existing_external.get("platform_account_id"):
                ref = ref.model_copy(update={"platform_account_id": existing_external.get("platform_account_id")})
            existing_evidence_refs = _string_list(existing_external.get("evidence_refs"))
            merged_evidence_refs: list[str] = []
            for item in [*existing_evidence_refs, *ref.evidence_refs]:
                if item and item not in merged_evidence_refs:
                    merged_evidence_refs.append(item)
            if merged_evidence_refs:
                ref = ref.model_copy(update={"evidence_refs": merged_evidence_refs})
        refs["external_execution"] = ref.model_dump(mode="json")
        job.remote_refs = refs
        job.last_error = None
        await self._refresh_compat_fields(job)
        await self.session.flush()
        return job

    async def record_external_execution_failure(
        self,
        job_id: uuid.UUID,
        error: PublishLastError | dict[str, Any],
    ) -> PublishingJob:
        job = await self.get_job(job_id)
        parsed = error if isinstance(error, PublishLastError) else PublishLastError.model_validate(error)
        refs = dict(job.remote_refs or {})
        existing_external = refs.get("external_execution")
        if isinstance(existing_external, dict):
            failed_external = dict(existing_external)
            failed_external.update(
                {
                    "status": "failed",
                    "status_summary": "草稿任务执行未完成，请检查账号登录状态后重试。",
                    "executed_at": parsed.failed_at.isoformat(),
                }
            )
            refs["external_execution"] = failed_external
            job.remote_refs = refs
        job.last_error = parsed.model_dump(mode="json")
        await self._refresh_compat_fields(job)
        await self.session.flush()
        return job

    async def record_public_observation(
        self,
        job_id: uuid.UUID,
        *,
        status: str,
        error: PublishLastError | None = None,
    ) -> PublishingJob:
        """Update the orthogonal public observation without erasing draft confirmation."""
        job = await self.get_job(job_id)
        refs = dict(job.remote_refs or {})
        external = refs.get("external_execution")
        if not isinstance(external, dict):
            raise ConflictError("external_execution is required before recording public observation")
        external = dict(external)
        external["public_observation_status"] = status
        external["public_observation_error"] = error.message if error else None
        refs["external_execution"] = external
        job.remote_refs = refs
        if error:
            job.last_error = error.model_dump(mode="json")
        elif status in {"running", "completed"}:
            job.last_error = None
        await self.session.flush()
        return job

    async def merge_content_performance_metrics(
        self,
        job_id: uuid.UUID,
        data: ContentPerformanceMetrics | dict[str, Any],
    ) -> PublishingJob:
        job = await self.get_job(job_id)
        metrics = data if isinstance(data, ContentPerformanceMetrics) else ContentPerformanceMetrics.model_validate(data)
        refs = dict(job.remote_refs or {})
        actual_metrics = dict(refs.get("actual_metrics") or {})
        actual_metrics["content_performance"] = metrics.model_dump(mode="json")
        refs["actual_metrics"] = actual_metrics
        job.remote_refs = refs
        await self.session.flush()
        return job

    async def _update_kol_avg_roi(self, job: PublishingJob) -> None:
        """Recompute average_roi_p50 for the KOL associated with this job."""
        snapshot = job.payload_snapshot or {}
        selected_kol = snapshot.get("selected_kol") or {}
        kol_profile_id_str = selected_kol.get("kol_profile_id")
        if not kol_profile_id_str:
            return

        try:
            kol_profile_id = uuid.UUID(str(kol_profile_id_str))
        except (ValueError, TypeError):
            return

        # Find the WorkspaceKOLRelation for this workspace + kol
        relation = (
            await self.session.execute(
                select(WorkspaceKOLRelation).where(
                    and_(
                        WorkspaceKOLRelation.workspace_id == job.workspace_id,
                        WorkspaceKOLRelation.kol_profile_id == kol_profile_id,
                    )
                )
            )
        ).scalar_one_or_none()
        if not relation:
            return

        # Query confirmed jobs for this workspace that have persisted actual metrics.
        rows = (
            await self.session.execute(
                select(PublishingJob, Creation, Offer)
                .join(Creation, Creation.id == PublishingJob.creation_id)
                .outerjoin(Offer, Offer.id == Creation.offer_id)
                .where(
                    and_(
                        PublishingJob.workspace_id == job.workspace_id,
                        PublishingJob.approval_status == "confirmed",
                        PublishingJob.remote_refs.is_not(None),
                    )
                )
            )
        ).all()

        actual_rois: list[float] = []

        from app.application.strategy_simulation_service import compute_actual_roi_from_metrics

        for existing_job, _creation, offer in rows:
            refs = existing_job.remote_refs or {}
            am = refs.get("actual_metrics") or {}
            if not am:
                continue
            existing_snapshot = existing_job.payload_snapshot or {}
            existing_kol = existing_snapshot.get("selected_kol") or {}
            if existing_kol.get("kol_profile_id") != kol_profile_id_str:
                continue
            try:
                actual_rois.append(
                    compute_actual_roi_from_metrics(
                        am,
                        conv_value_cny=getattr(offer, "conv_value_cny", None) if offer is not None else None,
                    )
                )
            except ValueError:
                continue

        if actual_rois:
            relation.average_roi_p50 = round(sum(actual_rois) / len(actual_rois), 6)
        else:
            relation.average_roi_p50 = None

        await self.session.flush()

    async def delete_job(self, job_id: uuid.UUID) -> None:
        job = await self.get_job(job_id)
        await self._delete_related_tasks(job.id)
        ok = await self.job_repo.delete(job_id)
        if not ok:
            raise NotFoundError("PublishingJob", str(job_id))

    async def _delete_related_tasks(self, job_id: uuid.UUID) -> None:
        await self.session.execute(
            delete(TaskRun).where(
                TaskRun.entity_type == "publish_job",
                TaskRun.entity_id == job_id,
            )
        )
        await self.session.flush()

    async def enqueue_review_delivery(
        self,
        job: PublishingJob,
        *,
        scheduled_at: datetime | None = None,
    ) -> None:
        from app.application.task_service import enqueue_task

        await enqueue_task(
            self.session,
            task_type="publish.review.deliver",
            entity_type="publish_job",
            entity_id=job.id,
            params={"job_id": str(job.id), "stage": "review"},
            unique_key=f"publish.review.deliver:{job.id}",
            max_attempts=1,
            scheduled_at=scheduled_at,
        )

    async def enqueue_dispatch_delivery(self, job: PublishingJob) -> None:
        from app.application.task_service import enqueue_task

        await enqueue_task(
            self.session,
            task_type="publish.dispatch.deliver",
            entity_type="publish_job",
            entity_id=job.id,
            params={"job_id": str(job.id), "stage": "dispatch"},
            unique_key=f"publish.dispatch.deliver:{job.id}",
            max_attempts=1,
        )

    async def deliver_review_job(self, job_id: uuid.UUID) -> None:
        job = await self.get_job(job_id)
        channel = await self.get_channel(job.review_channel_id)
        package = build_review_package(job.payload_snapshot)
        await self._deliver_stage(job, channel, package, stage="review")

    async def deliver_dispatch_job(self, job_id: uuid.UUID) -> None:
        job = await self.get_job(job_id)
        if not job.dispatch_channel_id:
            raise ConflictError("dispatch_channel_id is required for dispatch delivery")
        channel = await self.get_channel(job.dispatch_channel_id)
        package = build_dispatch_package(job.payload_snapshot)
        await self._deliver_stage(job, channel, package, stage="dispatch")

    async def _deliver_stage(
        self,
        job: PublishingJob,
        channel: PublishingChannel,
        package: DeliveryPackage,
        *,
        stage: str,
    ) -> None:
        if not channel.is_active:
            await self._mark_stage_failed(job, stage, "Channel is inactive", retryable=False)
            raise ConflictError("Channel is inactive")

        if channel.adapter_type == "feishu_approval":
            health = await self.check_channel_health(channel.id)
            if not health.get("ok"):
                await self._mark_stage_failed(
                    job,
                    stage,
                    health.get("message") or "飞书审批通道不可用",
                    retryable=False,
                    raw_response=health.get("detail"),
                )
                raise ConflictError(health.get("message") or "飞书审批通道不可用")

        adapter_kwargs = {}
        if channel.adapter_type == "feishu_approval":
            from app.application.feishu_approval_service import FeishuApprovalService

            adapter_kwargs["service"] = FeishuApprovalService(session=self.session)
        adapter = get_publish_adapter(channel.adapter_type, **adapter_kwargs)
        if stage == "review":
            job.review_status = "sending"
        else:
            job.dispatch_status = "sending"
        await self.session.flush()

        result = await adapter.send(channel, package)
        if result.success:
            refs = dict(job.remote_refs or {})
            refs[stage] = {
                "remote_id": result.remote_id,
                "raw_response": result.raw_response,
                "delivered_at": _utcnow().isoformat(),
                "adapter_type": channel.adapter_type,
            }
            job.remote_refs = refs
            if stage == "review":
                job.review_status = "delivered"
                job.review_delivered_at = _utcnow()
                job.qq_message_id = result.remote_id or job.qq_message_id
                job.sent_at = job.review_delivered_at
                if channel.adapter_type == "feishu_approval":
                    job.feishu_approval_instance_code = result.remote_id
            else:
                job.dispatch_status = "delivered"
                job.dispatch_delivered_at = _utcnow()
            job.last_error = None
            await self._refresh_compat_fields(job)
            await self.session.flush()
            return

        await self._mark_stage_failed(job, stage, result.normalized_error or "Delivery failed", retryable=result.retryable, raw_response=result.raw_response)
        raise RuntimeError(result.normalized_error or "Delivery failed")

    async def _mark_stage_failed(
        self,
        job: PublishingJob,
        stage: str,
        message: str,
        *,
        retryable: bool,
        raw_response: Any = None,
    ) -> None:
        if stage == "review":
            job.review_status = "failed"
            job.retry_count_review += 1
        else:
            job.dispatch_status = "failed"
            job.retry_count_dispatch += 1
        job.last_error = {
            "stage": stage,
            "message": message,
            "retryable": retryable,
            "raw_response": raw_response,
            "failed_at": _utcnow().isoformat(),
        }
        await self._refresh_compat_fields(job)
        await self.session.flush()

    async def _refresh_compat_fields(self, job: PublishingJob) -> None:
        if job.review_status == "queued":
            status = "pending"
        elif job.review_status == "sending":
            status = "sending"
        elif job.review_status == "failed" or job.dispatch_status == "failed" or job.approval_status == "rejected":
            status = "failed"
        elif job.approval_status == "confirmed":
            status = "confirmed"
        else:
            status = "sent"

        job.channel_id = job.review_channel_id
        job.status = status
        job.retry_count = max(job.retry_count_review, job.retry_count_dispatch)
        job.error_log = job.last_error

    async def _load_compliance_summary(self, creation_id: uuid.UUID) -> str | None:
        result = await self.session.execute(
            select(ContentAuditRecord)
            .where(
                ContentAuditRecord.object_type == "creation",
                ContentAuditRecord.object_id == creation_id,
                ContentAuditRecord.capability == "compliance_check",
            )
            .order_by(ContentAuditRecord.created_at.desc())
            .limit(1)
        )
        record = result.scalar_one_or_none()
        if record is None:
            return None
        if record.output_summary:
            return record.output_summary
        flags = record.moderation_flags or {}
        return str(flags) if flags else None


def build_payload_snapshot(creation: Creation) -> dict[str, Any]:
    structured = creation.structured_content or {}
    platform_id = structured.get("platform_id") if isinstance(structured, dict) else None
    return {
        "creation_id": str(creation.id),
        "workspace_id": str(creation.workspace_id),
        "offer_id": str(creation.offer_id) if creation.offer_id else None,
        "title": creation.title,
        "content": creation.content,
        "content_type": creation.content_type,
        "tags": creation.tags or [],
        "cover_image_url": creation.cover_image_url,
        "structured_content": creation.structured_content,
        "source_app": creation.source_app,
        "source_note": creation.source_note,
        "source_platform_id": platform_id,
    }


def _build_execution_creation_snapshot(job: PublishingJob) -> PublishExecutionCreationSnapshot:
    snapshot = dict(job.payload_snapshot or {})
    if str(snapshot.get("creation_id") or "") != str(job.creation_id):
        raise ConflictError("Publishing job payload_snapshot does not match creation_id")
    return PublishExecutionCreationSnapshot(
        id=job.creation_id,
        title=snapshot.get("title"),
        content=snapshot.get("content"),
        content_type=snapshot.get("content_type"),
        tags=[str(item) for item in (snapshot.get("tags") or []) if str(item or "").strip()],
        cover_image_url=snapshot.get("cover_image_url"),
        structured_content=snapshot.get("structured_content"),
        source_app=snapshot.get("source_app"),
        source_note=snapshot.get("source_note"),
    )


def _build_execution_asset_refs(job: PublishingJob) -> list[PublishExecutionAssetRef]:
    snapshot = dict(job.payload_snapshot or {})
    refs: list[PublishExecutionAssetRef] = []
    if snapshot.get("cover_image_url"):
        refs.append(
            PublishExecutionAssetRef(
                role="cover",
                kind="image",
                url=snapshot["cover_image_url"],
            )
        )
    structured = snapshot.get("structured_content")
    structured = structured if isinstance(structured, dict) else {}
    for item in structured.get("assets") or []:
        if not isinstance(item, dict):
            continue
        refs.append(PublishExecutionAssetRef.model_validate(item))
    return refs


def _external_execution_from_job(job: PublishingJob) -> ExternalExecutionRef:
    refs = job.remote_refs or {}
    external_execution = refs.get("external_execution") if isinstance(refs, dict) else None
    if not external_execution:
        raise ConflictError("external_execution is required before syncing metrics")
    return ExternalExecutionRef.model_validate(external_execution)


def _executor_task_params_from_task(
    task_run: TaskRun,
) -> PublishExecutionTaskParams | PublishExternalPollTaskParams | PublishMetricsPullTaskParams:
    for schema in (
        PublishExecutionTaskParams,
        PublishExternalPollTaskParams,
        PublishMetricsPullTaskParams,
    ):
        try:
            return schema.model_validate(task_run.params or {})
        except ValidationError:
            continue
    raise ConflictError("TaskRun params do not match publishing executor task params")


_DAM_UNSTABLE_KEYS = {
    "url",
    "uri",
    "download_url",
    "preview_url",
    "thumbnail_url",
    "storage_uri",
    "token",
    "secret",
}


def _stable_contract_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            str(key): _stable_contract_value(item)
            for key, item in sorted(value.items(), key=lambda pair: str(pair[0]))
            if str(key).lower() not in _DAM_UNSTABLE_KEYS
        }
    if isinstance(value, list):
        return [_stable_contract_value(item) for item in value]
    return value


def _dam_asset_refs(structured: dict[str, Any]) -> list[DamStableAssetRef]:
    raw_refs = structured.get("dam_asset_refs")
    if raw_refs is None:
        raw_refs = [
            item
            for item in (structured.get("assets") or [])
            if isinstance(item, dict) and item.get("ref_type") == "dam_media"
        ]
    if not isinstance(raw_refs, list):
        raise DamContractError(
            "CONTRACT_BODY_INVALID",
            "dam_asset_refs must be a list",
            422,
        )
    try:
        return [
            DamStableAssetRef.model_validate_json(json.dumps(item), strict=True)
            for item in raw_refs
        ]
    except ValidationError as exc:
        raise DamContractError(
            "CONTRACT_BODY_INVALID",
            "DAM asset references must use the stable contract projection",
            422,
        ) from exc


def build_dam_review_snapshot(
    creation: Creation,
    *,
    target_type: str,
) -> DamReviewSnapshot:
    normalized_target = str(target_type).strip().lower()
    expected_content_type = "script" if normalized_target == "script" else creation.content_type
    structured = (
        _stable_contract_value(creation.structured_content)
        if isinstance(creation.structured_content, dict)
        else {}
    )
    payload = DamReviewSnapshotPayload(
        source_creation_id=creation.id,
        source_offer_id=creation.offer_id,
        content_type=expected_content_type or "proposal",
        title=str(creation.title or "(untitled)"),
        body=str(creation.content or ""),
        structured_content=structured,
        tags=[str(item) for item in (creation.tags or []) if str(item).strip()],
        asset_refs=_dam_asset_refs(structured),
    )
    payload_json = payload.model_dump(mode="json")
    return DamReviewSnapshot(
        schema_version="content-submission.v1",
        hash_algorithm="sha256",
        hash=canonical_json_sha256(payload_json),
        payload=payload,
    )


def _assert_dam_job_snapshot_hash(job: PublishingJob) -> None:
    submission = (job.payload_snapshot or {}).get("dam_submission")
    if not isinstance(submission, dict) or not isinstance(submission.get("payload"), dict):
        raise DamContractError(
            "SNAPSHOT_HASH_CONFLICT",
            "Publishing job has no immutable DAM submission",
            409,
        )
    stored_hash = str(submission.get("hash") or "")
    computed_hash = canonical_json_sha256(submission["payload"])
    if not job.snapshot_hash or stored_hash != job.snapshot_hash or computed_hash != job.snapshot_hash:
        raise DamContractError(
            "SNAPSHOT_HASH_CONFLICT",
            "Publishing job snapshot was changed after creation",
            409,
        )


def _assert_finished_video_matches(
    current: DamFinishedVideoProjection,
    frozen: dict,
    *,
    expected_workspace_id: uuid.UUID,
) -> None:
    if current.workspace_id != expected_workspace_id:
        raise DamContractError("WORKSPACE_MISMATCH", "Finished video Workspace changed", 403)
    if current.review_status != "approved" or current.availability != "available":
        raise DamContractError(
            "SOURCE_UNAVAILABLE",
            "Finished video is no longer approved and available",
            409,
        )
    stable_fields = (
        "id",
        "resource_version",
        "checksum",
        "etag",
        "source_script_submission_id",
        "source_script_snapshot_hash",
        "review_task_id",
    )
    current_json = current.model_dump(mode="json")
    if any(str(current_json.get(field)) != str(frozen.get(field)) for field in stable_fields):
        raise DamContractError(
            "SOURCE_VERSION_CONFLICT",
            "Finished video evidence changed after selection",
            409,
        )


async def execute_dam_review_submit_task(session, task: TaskRun) -> None:
    params = DamReviewSubmitTaskParams.model_validate_json(
        json.dumps(task.params or {}),
        strict=True,
    )
    job = await session.get(PublishingJob, params.publishing_job_id)
    if job is None:
        raise NotFoundError("PublishingJob", str(params.publishing_job_id))
    if task.entity_id != job.id:
        raise DamContractError("TASK_SCOPE_MISMATCH", "Task entity does not match job", 409)
    if job.snapshot_hash != params.snapshot_hash:
        raise DamContractError(
            "SNAPSHOT_HASH_CONFLICT",
            "Queued snapshot hash no longer matches the publishing job",
            409,
        )
    _assert_dam_job_snapshot_hash(job)
    if job.approval_status != "pending" or job.review_status not in {"queued", "sending"}:
        raise DamContractError(
            "REVIEW_STATE_CONFLICT",
            "Only queued pending submissions can be delivered",
            409,
        )
    try:
        require_real_mode_configuration()
        binding = await dam_binding_resolver.resolve(
            session,
            local_user_id=params.local_user_id,
            local_workspace_id=params.local_workspace_id,
            observed_dam_actor_id=params.observed_dam_actor_id,
            observed_dam_workspace_id=params.observed_dam_workspace_id,
        )
    except AppError as exc:
        job.review_status = "failed"
        job.retry_count_review = max(job.retry_count_review, task.attempts)
        job.last_error = PublishLastError(
            error_code=exc.code,
            stage="submit",
            message=exc.message,
            debug_refs=[],
            retryable=False,
            failed_at=_utcnow(),
        ).model_dump(mode="json")
        task.max_attempts = task.attempts
        await session.flush()
        raise
    submission = (job.payload_snapshot or {}).get("dam_submission")
    try:
        snapshot = DamReviewSnapshot.model_validate_json(
            json.dumps(submission),
            strict=True,
        )
    except ValidationError as exc:
        raise DamContractError(
            "CONTRACT_BODY_INVALID",
            "Stored DAM submission snapshot is invalid",
            409,
        ) from exc
    if snapshot.hash != job.snapshot_hash:
        raise DamContractError(
            "SNAPSHOT_HASH_CONFLICT",
            "Stored submission hash no longer matches the publishing job",
            409,
        )

    request = DamReviewTaskCreate(
        contract_version="dam-content.v1",
        correlation_id=job.id,
        source_domain="content",
        source_submission_id=job.id,
        target_type=params.target_type,
        target_id=job.id,
        display_title=snapshot.payload.title[:255],
        display_summary=(snapshot.payload.body or snapshot.payload.title)[:2000],
        actor=DamActorAssertion(
            actor_id=binding.dam_actor_id,
            actor_type="user",
            origin_domain="content",
            workspace_id=binding.dam_workspace_id,
            role_snapshot="content_user",
            origin_actor_id=binding.local_user_id,
        ),
        snapshot=snapshot,
    )
    job.review_status = "sending"
    await session.flush()
    try:
        projection = await get_dam_contract_client().create_review_task(
            binding=binding,
            request=request,
            idempotency_key=f"review:{job.id}:{job.snapshot_hash}",
        )
        if (
            projection.workspace_id != binding.dam_workspace_id
            or projection.source_submission_id != job.id
        ):
            raise DamContractError(
                "WORKSPACE_MISMATCH",
                "DAM review response does not match the queued submission",
                502,
            )
        if projection.snapshot_hash != job.snapshot_hash:
            raise DamContractError(
                "SNAPSHOT_HASH_CONFLICT",
                "DAM review response returned another snapshot hash",
                409,
            )
        if projection.status != "pending_review":
            raise DamContractError(
                "CONTRACT_RESPONSE_INVALID",
                "New DAM review task must start pending_review",
                502,
            )
    except DamContractError as exc:
        will_retry = exc.retryable and task.attempts < task.max_attempts
        job.review_status = "queued" if will_retry else "failed"
        job.retry_count_review = max(job.retry_count_review, task.attempts)
        job.last_error = PublishLastError(
            error_code=exc.code,
            stage="submit",
            message=exc.message,
            debug_refs=[],
            retryable=exc.retryable,
            failed_at=_utcnow(),
        ).model_dump(mode="json")
        if will_retry:
            next_at = _utcnow() + timedelta(
                seconds=dam_retry_delay_seconds(
                    task.attempts,
                    retry_after_seconds=exc.retry_after_seconds,
                )
            )
            task.params = {**(task.params or {}), "scheduled_at": next_at.isoformat()}
        else:
            task.max_attempts = task.attempts
        await session.flush()
        raise

    now = _utcnow()
    refs = dict(job.remote_refs or {})
    refs["dam_review"] = {
        "review_task_id": str(projection.review_task_id),
        "dam_workspace_id": str(projection.workspace_id),
        "target_type": projection.target_type,
        "target_id": str(job.id),
        "status": projection.status,
        "snapshot_hash": projection.snapshot_hash,
        "task_version": projection.task_version,
        "submitted_at": now.isoformat(),
        "updated_at": projection.updated_at.isoformat(),
        "source": "dam",
    }
    job.remote_refs = refs
    job.review_status = "delivered"
    job.review_delivered_at = now
    job.last_error = None
    await PublishingService(session)._refresh_compat_fields(job)
    await session.flush()


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item) for item in value if str(item or "").strip()]


def build_review_package(snapshot: dict[str, Any]) -> DeliveryPackage:
    tags = " ".join(f"#{t}" for t in (snapshot.get("tags") or []) if t)
    platform = _platform_label(snapshot.get("source_platform_id"))
    prediction = _extract_prediction(snapshot)
    bitable_url = _extract_bitable_url(snapshot)
    publish_date = _extract_publish_date(snapshot)
    image_codes = _extract_string_list(snapshot, "image_codes")
    attachment_codes = _extract_string_list(snapshot, "attachment_codes")
    roi_range = _format_roi_range(prediction)
    compliance_summary = str(snapshot.get("compliance_summary") or "").strip() or None
    text = f"📢 新内容待发送\n\n标题: {snapshot.get('title') or '(无标题)'}"
    if platform:
        text += f"\n平台: {platform}"
    if prediction.get("roi_p50") is not None:
        text += f"\nROI P50: {prediction['roi_p50']}"
    if roi_range:
        text += f"\nROI 区间: {roi_range}"
    if bitable_url:
        text += f"\n多维表格: {bitable_url}"
    if compliance_summary:
        text += f"\n合规检查: {compliance_summary}"
    text += f"\n━━━━━━━━━━━━━━━━━━━━━\n{snapshot.get('content') or ''}"
    if tags:
        text += f"\n\n标签: {tags}"
    if snapshot.get("cover_image_url"):
        text += f"\n\n封面: {snapshot['cover_image_url']}"
    return DeliveryPackage(
        stage="review",
        title=snapshot.get("title") or "(无标题)",
        text=text,
        metadata={
            "platform": platform,
            "content_full": snapshot.get("content") or "",
            "approval_content": text,
            "publish_date": publish_date,
            "image_codes": image_codes,
            "attachment_codes": attachment_codes,
            "bitable_url": bitable_url,
            "roi_p50": prediction.get("roi_p50"),
            "roi_p35": prediction.get("roi_p35"),
            "roi_p65": prediction.get("roi_p65"),
            "roi_range": roi_range,
            "compliance_result": compliance_summary,
        },
        image_urls=[snapshot["cover_image_url"]] if snapshot.get("cover_image_url") else [],
    )


def build_dispatch_package(snapshot: dict[str, Any]) -> DeliveryPackage:
    tags = " ".join(f"#{t}" for t in (snapshot.get("tags") or []) if t)
    platform = _platform_label(snapshot.get("source_platform_id"))
    text = f"📤 待发送内容\n\n标题: {snapshot.get('title') or '(无标题)'}"
    if platform:
        text += f"\n平台: {platform}"
    text += f"\n━━━━━━━━━━━━━━━━━━━━━\n{snapshot.get('content') or ''}"
    if tags:
        text += f"\n\n标签: {tags}"
    if snapshot.get("cover_image_url"):
        text += f"\n\n封面: {snapshot['cover_image_url']}"
    return DeliveryPackage(
        stage="dispatch",
        title=snapshot.get("title") or "(无标题)",
        text=text,
        metadata={"platform": platform},
        image_urls=[snapshot["cover_image_url"]] if snapshot.get("cover_image_url") else [],
    )


def _apply_channel_defaults(payload: dict[str, Any], existing: bool = False) -> None:
    if not existing:
        payload.setdefault("role", "review")


def _platform_label(platform_id: Any) -> str | None:
    value = str(platform_id or "").strip().lower()
    if not value:
        return None
    return {
        "xiaohongshu": "小红书",
        "douyin": "抖音",
        "kuaishou": "快手",
        "video_account": "视频号",
        "wechat_video": "视频号",
        "wechat_gzh": "公众号",
        "weibo": "微博",
        "bilibili": "哔哩哔哩",
        "tiktok": "TikTok",
        "youtube_shorts": "YouTube Shorts",
    }.get(value, "其他平台")


def _extract_prediction(snapshot: dict[str, Any]) -> dict[str, Any]:
    structured = snapshot.get("structured_content")
    if not isinstance(structured, dict):
        return {}
    prediction = structured.get("oransim_prediction")
    return prediction if isinstance(prediction, dict) else {}


def _extract_bitable_url(snapshot: dict[str, Any]) -> str | None:
    structured = snapshot.get("structured_content")
    if isinstance(structured, dict):
        for key in (
            "bitable_url",
            "base_url",
            "review_bitable_url",
            "review_sheet_url",
            "multidim_table_url",
        ):
            value = str(structured.get(key) or "").strip()
            if value:
                return value
    note = str(snapshot.get("source_note") or "").strip()
    return note or None


def _extract_publish_date(snapshot: dict[str, Any]) -> str | None:
    for key in ("publish_date", "scheduled_publish_at", "scheduled_at", "publish_at"):
        value = str(snapshot.get(key) or "").strip()
        if value:
            return value
    structured = snapshot.get("structured_content")
    if isinstance(structured, dict):
        for key in ("publish_date", "scheduled_publish_at", "scheduled_at", "publish_at"):
            value = str(structured.get(key) or "").strip()
            if value:
                return value
    return None


def _normalize_scheduled_publish_at(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        text = str(value).strip()
        if not text:
            return None
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone(timedelta(hours=8)))
    return dt.astimezone(timezone.utc)


def _extract_string_list(snapshot: dict[str, Any], key: str) -> list[str]:
    structured = snapshot.get("structured_content")
    if not isinstance(structured, dict):
        return []
    value = structured.get(key)
    if isinstance(value, list):
        return [str(item) for item in value if str(item or "").strip()]
    text = str(value or "").strip()
    return [text] if text else []


def _format_roi_range(prediction: dict[str, Any]) -> str | None:
    low = prediction.get("roi_p35")
    high = prediction.get("roi_p65")
    if low in (None, "") and high in (None, ""):
        return None
    return f"{low} ~ {high}"
