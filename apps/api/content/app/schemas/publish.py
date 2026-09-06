import uuid
import re
from datetime import datetime
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator, model_validator


_URL_LIKE_SOURCE_REFERENCE = re.compile(
    r"(?ix)(?:"
    r"(?:https?|ftp|file|data|javascript|chrome|about):|"
    r"(?:^|\s)//|"
    r"\bwww\.|"
    r"\blocalhost(?::\d+)?(?:[/:?#]|$)|"
    r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?(?:[/:?#]|$)|"
    r"\[[0-9a-f:]+\](?::\d+)?(?:[/:?#]|$)|"
    r"\b(?:[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?\.)+"
    r"(?:[a-z]{2,63}|xn--[a-z0-9-]{2,59})(?::\d+)?(?:[/:?#]|$)|"
    r"^[a-z]:[\\/]|"
    r"^(?:/|\\\\)"
    r")"
)


def _safe_source_reference(value: Any) -> str | None:
    """Return a safe human description, never a dashboard URL or URI."""
    if not isinstance(value, str):
        return None
    normalized = " ".join(value.split()).strip()
    if not normalized or _URL_LIKE_SOURCE_REFERENCE.search(normalized):
        return None
    return normalized


def _public_safe_metrics_value(value: Any) -> Any:
    """Recursively prevent legacy audit locations from leaking via metrics."""
    if isinstance(value, dict):
        return {
            key: _public_safe_metrics_value(item)
            for key, item in value.items()
            if key not in {"source_reference", "evidence_asset_id"}
        }
    if isinstance(value, list):
        return [_public_safe_metrics_value(item) for item in value]
    if isinstance(value, str) and _URL_LIKE_SOURCE_REFERENCE.search(value):
        return None
    return value


def _public_remote_refs(value: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return value
    public: dict[str, Any] = {}
    external = value.get("external_execution")
    if isinstance(external, dict):
        allowed = {
            "platform",
            "mode",
            "task_run_id",
            "status",
            "draft_status",
            "status_summary",
            "confirmation_scope",
            "availability",
            "availability_reason",
            "availability_observed_at",
            "public_observation_status",
            "platform_timestamp",
            "window_started_at",
            "window_ended_at",
            "confirmed_at",
            "executed_at",
        }
        public["external_execution"] = {
            **{key: external.get(key) for key in allowed if key in external},
            "evidence_available": bool(external.get("evidence_refs")),
        }
        user_confirmation = external.get("user_confirmation")
        if isinstance(user_confirmation, dict) and user_confirmation.get("confirmed_at"):
            public["external_execution"]["user_confirmation"] = {
                "confirmed_at": user_confirmation.get("confirmed_at"),
            }
    actual_metrics = value.get("actual_metrics")
    if isinstance(actual_metrics, dict):
        safe_actual = _public_safe_metrics_value(actual_metrics)
        manual_snapshot = actual_metrics.get("manual_snapshot")
        if isinstance(manual_snapshot, dict):
            safe_manual = {
                key: manual_snapshot.get(key)
                for key in (
                    "platform_key",
                    "content_type_key",
                    "snapshot_at",
                    "recorded_at",
                    "source",
                    "unavailable_fields",
                )
                if key in manual_snapshot
            }
            safe_source_reference = _safe_source_reference(
                manual_snapshot.get("source_reference")
            )
            if safe_source_reference is not None:
                safe_manual["source_reference"] = safe_source_reference
            safe_manual["evidence_available"] = bool(manual_snapshot.get("evidence_asset_id"))
            safe_actual["manual_snapshot"] = safe_manual
        public["actual_metrics"] = safe_actual
    review = value.get("dam_review")
    if isinstance(review, dict):
        public["dam_review"] = {
            key: review.get(key)
            for key in ("status", "created_at", "updated_at")
            if key in review
        }
    return public


def _public_last_error(value: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return value
    return {
        key: value.get(key)
        for key in ("message", "retryable", "failed_at")
        if key in value
    }


class PublishChannelCreate(BaseModel):
    workspace_id: uuid.UUID
    name: str = Field(..., min_length=1, max_length=128)
    role: str = Field(..., pattern=r"^(review|dispatch)$")
    adapter_type: str = Field(
        ..., pattern=r"^(discord_webhook|telegram_bot|feishu_bot|feishu_approval|wecom_bot)$"
    )
    endpoint_url: str | None = None
    auth_config: dict[str, Any] | None = None
    routing_config: dict[str, Any] | None = None
    message_preset: dict[str, Any] | None = None
    is_active: bool = True


class PublishChannelUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=128)
    role: str | None = Field(None, pattern=r"^(review|dispatch)$")
    endpoint_url: str | None = None
    auth_config: dict[str, Any] | None = None
    routing_config: dict[str, Any] | None = None
    message_preset: dict[str, Any] | None = None
    is_active: bool | None = None


class PublishChannelHealthResponse(BaseModel):
    ok: bool
    checked_at: datetime
    message: str | None = None
    detail: dict[str, Any] | None = None


class PublishChannelResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    name: str
    role: str
    adapter_type: str
    endpoint_configured: bool = False
    auth_config: dict[str, Any] | None = None
    routing_config: dict[str, Any] | None = None
    message_preset: dict[str, Any] | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class WorkspaceFeishuConfigResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    app_id: str
    has_app_secret: bool
    has_bot_verification_token: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


class WorkspaceFeishuConfigUpdate(BaseModel):
    workspace_id: uuid.UUID | None = None
    app_id: str = Field(..., min_length=1, max_length=128)
    app_secret: str | None = Field(None, max_length=255)
    bot_verification_token: str | None = Field(None, max_length=255)
    is_active: bool = True


class FeishuApprovalDefinitionResponse(BaseModel):
    approval_code: str
    approval_name: str
    form_schema: list[dict[str, Any]] = []
    required_field_count: int = 0
    requires_node_approver: bool = False


class FeishuDirectoryUserResponse(BaseModel):
    open_id: str | None = None
    user_id: str | None = None
    name: str
    department_ids: list[str] = []


class FeishuDirectoryDepartmentResponse(BaseModel):
    department_id: str
    name: str


class PublishJobCreate(BaseModel):
    workspace_id: uuid.UUID
    creation_id: uuid.UUID
    review_channel_id: uuid.UUID
    dispatch_channel_id: uuid.UUID | None = None
    scheduled_publish_at: datetime | None = None


class DamFinishedVideoJobCreate(BaseModel):
    model_config = {"extra": "forbid"}

    video_id: uuid.UUID


class DamIntegrationStatusResponse(BaseModel):
    mode: Literal["compat", "real"]
    ready: bool
    review_submission_enabled: bool
    media_reference_enabled: bool
    finished_video_enabled: bool
    status_message: str


class PublishJobResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    creation_id: uuid.UUID
    review_channel_id: uuid.UUID | None = None
    dispatch_channel_id: uuid.UUID | None = None
    source_platform_id: str | None = None
    payload_snapshot: dict[str, Any]
    review_status: str
    approval_status: str
    dispatch_status: str
    retry_count_review: int
    retry_count_dispatch: int
    max_retries: int
    remote_refs: dict[str, Any] | None = None
    last_error: dict[str, Any] | None = None
    review_delivered_at: datetime | None = None
    confirmed_at: datetime | None = None
    dispatch_delivered_at: datetime | None = None
    feishu_approval_instance_code: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

    @field_validator("remote_refs", mode="before")
    @classmethod
    def redact_remote_refs(cls, value):
        return _public_remote_refs(value)

    @field_validator("last_error", mode="before")
    @classmethod
    def redact_last_error(cls, value):
        return _public_last_error(value)


class PublishJobCompatResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    creation_id: uuid.UUID
    channel_id: uuid.UUID | None = None
    status: str
    qq_message_id: str | None = None
    retry_count: int = 0
    max_retries: int = 3
    error_log: dict[str, Any] | None = None
    sent_at: datetime | None = None
    confirmed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class PublishActionRequest(BaseModel):
    pass


class PublishJobMetricsUpdate(BaseModel):
    model_config = {
        "extra": "forbid",
        "json_schema_extra": {
            "description": (
                "Existing publishing metrics update. Legacy ROI-only updates remain "
                "compatible; catalog snapshots use platform_key, content_type_key, "
                "snapshot_at, content_performance, and unavailable_fields."
            )
        }
    }

    published_at: datetime | None = None
    snapshot_at: datetime | None = None
    source: str = Field(..., min_length=1, max_length=128)
    platform_key: str | None = Field(None, min_length=1, max_length=64)
    content_type_key: str | None = Field(None, min_length=1, max_length=64)
    content_performance: dict[str, float] | None = None
    unavailable_fields: dict[str, str] = Field(default_factory=dict)
    source_reference: str | None = Field(
        None,
        max_length=500,
        description="Sanitized human description only; URL/URI and private dashboard locations are rejected.",
    )
    evidence_asset_id: uuid.UUID | None = None
    cost: float | None = Field(None, ge=0)
    revenue: float | None = Field(None, ge=0)
    conversions: int | None = Field(None, ge=0)
    currency: str = Field("CNY", pattern=r"^[A-Z]{3}$")
    timezone: str = Field("Asia/Shanghai", min_length=1, max_length=64)
    exchange_rate_to_cny: float | None = Field(None, gt=0)
    attribution_window_days: Literal[14] = 14
    impressions: int | None = Field(
        None,
        ge=0,
        description="Legacy ROI-only input; catalog snapshots derive this from an applicable catalog mapping.",
    )

    @field_validator("source_reference")
    @classmethod
    def reject_url_source_reference(cls, value: str | None) -> str | None:
        if value is None:
            return None
        safe = _safe_source_reference(value)
        if safe is None:
            raise ValueError(
                "source_reference must be a description, not a URL or private dashboard location"
            )
        return safe

    @field_validator("timezone")
    @classmethod
    def require_iana_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("timezone must be a valid IANA timezone") from exc
        return value

    @model_validator(mode="after")
    def require_business_outcome(self) -> "PublishJobMetricsUpdate":
        if self.currency == "CNY":
            if self.exchange_rate_to_cny not in (None, 1, 1.0):
                raise ValueError("CNY metrics require exchange_rate_to_cny=1")
            self.exchange_rate_to_cny = 1.0
        elif self.exchange_rate_to_cny is None:
            raise ValueError("Non-CNY metrics require exchange_rate_to_cny")
        catalog_mode = any(
            value is not None
            for value in (
                self.platform_key,
                self.content_type_key,
                self.snapshot_at,
                self.content_performance,
                self.evidence_asset_id,
            )
        ) or bool(self.unavailable_fields)
        if catalog_mode:
            if self.platform_key is None or self.snapshot_at is None:
                raise ValueError("platform_key and snapshot_at are required for a catalog snapshot")
            if not self.content_performance:
                raise ValueError("At least one content performance value is required")
            if self.impressions is not None:
                raise ValueError("Catalog snapshots derive impressions from catalog raw fields")
        else:
            if self.published_at is None or self.cost is None or self.cost <= 0:
                raise ValueError("Legacy ROI updates require published_at and positive cost")
            if self.revenue is None and self.conversions is None:
                raise ValueError("Either revenue or conversions is required")
        return self

    @property
    def is_catalog_snapshot(self) -> bool:
        return self.platform_key is not None or self.snapshot_at is not None


DamReviewStatus = Literal["pending_review", "approved", "rejected", "failed"]


class DamReviewRef(BaseModel):
    review_task_id: uuid.UUID
    target_type: str = Field("script", min_length=1, max_length=30)
    target_id: uuid.UUID
    status: DamReviewStatus
    review_comment: str | None = Field(None, max_length=1000)
    reject_reason: str | None = Field(None, max_length=1000)
    reviewed_by: uuid.UUID | None = None
    reviewed_at: datetime | None = None
    submitted_at: datetime | None = None
    updated_at: datetime
    source: str = Field("dam", min_length=1, max_length=64)
    remote_url: str | None = Field(None, max_length=1000)


class DamReviewSubmitRequest(BaseModel):
    target_type: Literal["proposal", "script"] = "script"
    note: str | None = Field(None, max_length=1000)


class DamReviewSubmitResponse(BaseModel):
    publishing_job_id: uuid.UUID
    dam_review: DamReviewRef


class DamCallbackActor(BaseModel):
    model_config = {"extra": "forbid"}

    actor_id: uuid.UUID
    actor_type: Literal["user", "service"]
    origin_domain: Literal["dam"]
    workspace_id: uuid.UUID
    role_snapshot: str = Field(..., min_length=1, max_length=120)
    origin_actor_id: uuid.UUID | None = None


class DamReviewCallbackRequest(BaseModel):
    model_config = {"extra": "forbid"}

    contract_version: Literal["dam-content.v1"]
    event_id: uuid.UUID
    correlation_id: uuid.UUID
    workspace_id: uuid.UUID
    review_task_id: uuid.UUID
    source_submission_id: uuid.UUID
    snapshot_hash: str = Field(..., pattern=r"^[0-9a-f]{64}$")
    approval_status: Literal["approved", "rejected"]
    task_version: int = Field(..., ge=1)
    review_comment: str | None = Field(None, max_length=1000)
    reject_reason: str | None = Field(None, max_length=1000)
    reviewer: dict[str, uuid.UUID]
    reviewed_at: datetime
    actor: DamCallbackActor

    @model_validator(mode="after")
    def validate_review_result(self) -> "DamReviewCallbackRequest":
        if set(self.reviewer) != {"reviewer_id"}:
            raise ValueError("reviewer must contain only reviewer_id")
        if self.actor.workspace_id != self.workspace_id:
            raise ValueError("actor workspace must equal callback workspace")
        if self.approval_status == "rejected":
            if not str(self.reject_reason or "").strip():
                raise ValueError("reject_reason is required for rejected callbacks")
        elif self.reject_reason is not None:
            raise ValueError("reject_reason must be null for approved callbacks")
        return self


class DamReviewCallbackData(BaseModel):
    model_config = {"extra": "forbid"}

    status: Literal["applied", "stale"]
    event_id: uuid.UUID
    publishing_job_id: uuid.UUID
    approval_status: Literal["confirmed", "rejected"]
    duplicate: bool = False


class DamReviewCallbackMeta(BaseModel):
    model_config = {"extra": "forbid"}

    request_id: uuid.UUID
    correlation_id: uuid.UUID
    contract_version: Literal["dam-content.v1"]


class DamReviewCallbackResponse(BaseModel):
    model_config = {"extra": "forbid"}

    data: DamReviewCallbackData
    meta: DamReviewCallbackMeta
