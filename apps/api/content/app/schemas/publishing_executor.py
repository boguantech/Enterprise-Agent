import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

PublishPlatform = Literal["xiaohongshu", "wechat_channels", "wechat_official_account"]
PublishMode = Literal["direct", "draft", "manual"]
PublishCreationKind = Literal["article", "plain_text", "unsupported"]
ExternalExecutionStatus = Literal[
    "submitted",
    "running",
    "completed",
    "draft_saved",
    "local_draft_saved",
    "user_confirmed_sent",
    "manual_required",
    "failed",
]
ExternalExecutionStage = Literal[
    "validate_account",
    "submit",
    "execute",
    "fetch_artifact",
    "poll_publish",
    "sync_metrics",
    "callback",
    "unknown",
]


class PublishLastError(BaseModel):
    error_code: str = Field(..., min_length=1, max_length=80)
    stage: ExternalExecutionStage = "unknown"
    message: str = Field(..., min_length=1, max_length=1000)
    debug_refs: list[str] = Field(default_factory=list)
    retryable: bool = True
    failed_at: datetime


class PublicContentCandidateEvidence(BaseModel):
    """Server-side public-note identity retained in the existing ledger."""

    remote_id: str = Field(..., min_length=1, max_length=255)
    public_url: str = Field(..., min_length=1, max_length=1000)
    title: str | None = Field(None, max_length=256)
    published_at: datetime | None = None
    counters: dict[str, int] = Field(default_factory=dict)
    evidence_ref: str | None = Field(None, max_length=1000)


class PublicContentCandidate(BaseModel):
    """Safe public projection: the raw platform note id is intentionally absent."""

    public_url: str = Field(..., min_length=1, max_length=1000)
    title: str | None = Field(None, max_length=256)
    published_at: datetime | None = None
    counters: dict[str, int] = Field(default_factory=dict)


class PublicCandidateConfirmationAudit(BaseModel):
    actor_user_id: uuid.UUID
    authority: Literal["original_submitter", "workspace_admin_takeover", "global_admin_takeover"]
    public_url: str = Field(..., min_length=1, max_length=1000)
    evidence_ref: str | None = Field(None, max_length=1000)
    confirmed_at: datetime


class UserSendConfirmationAudit(BaseModel):
    actor_user_id: uuid.UUID
    confirmed_at: datetime


class ExternalExecutionRef(BaseModel):
    platform: PublishPlatform
    platform_account_id: uuid.UUID | None = None
    mode: PublishMode
    remote_id: str | None = Field(None, max_length=255)
    remote_url: str | None = Field(None, max_length=1000)
    task_id: str | None = Field(None, max_length=255)
    task_run_id: uuid.UUID | None = None
    status: ExternalExecutionStatus
    draft_status: Literal["draft_saved", "local_draft_saved"] | None = None
    status_summary: str | None = Field(None, max_length=1000)
    evidence_refs: list[str] = Field(default_factory=list)
    platform_timestamp: datetime | None = None
    window_started_at: datetime | None = None
    window_ended_at: datetime | None = None
    confirmed_at: datetime | None = None
    executed_at: datetime | None = None
    confirmation_scope: Literal["platform", "same_profile_local"] | None = None
    local_draft_id: str | None = Field(None, max_length=255)
    availability: Literal["available", "unavailable", "unknown"] = "unknown"
    availability_reason: str | None = Field(None, max_length=500)
    availability_observed_at: datetime | None = None
    public_observation_status: Literal["not_started", "running", "manual_required", "failed", "completed"] = "not_started"
    public_observation_error: str | None = Field(None, max_length=1000)
    public_candidates: list[PublicContentCandidateEvidence] = Field(default_factory=list)
    public_candidate_confirmation: PublicCandidateConfirmationAudit | None = None
    user_confirmation: UserSendConfirmationAudit | None = None

    @model_validator(mode="after")
    def require_remote_id_for_success(self) -> "ExternalExecutionRef":
        if self.status in {"completed", "draft_saved"} and not str(self.remote_id or "").strip():
            raise ValueError("remote_id is required for completed or draft_saved external execution")
        if self.status == "local_draft_saved":
            if self.confirmation_scope != "same_profile_local" or not str(self.local_draft_id or "").strip():
                raise ValueError("local_draft_saved requires same-profile local evidence")
            if self.remote_id:
                raise ValueError("local_draft_saved must not carry remote_id")
        if self.status == "user_confirmed_sent":
            if self.draft_status not in {"draft_saved", "local_draft_saved"}:
                raise ValueError("user_confirmed_sent requires an underlying draft status")
            if self.user_confirmation is None:
                raise ValueError("user_confirmed_sent requires a user confirmation audit")
        return self


class PublishExecutionAssetRef(BaseModel):
    asset_id: uuid.UUID | None = None
    role: str | None = Field(None, max_length=64)
    kind: str | None = Field(None, max_length=64)
    url: str | None = Field(None, max_length=1000)
    local_path: str | None = Field(None, max_length=1000)
    mime_type: str | None = Field(None, max_length=128)


class PublishExecutionPayloadSummary(BaseModel):
    platform: PublishPlatform
    renderer: str = Field(..., min_length=1, max_length=128)
    creation_kind: PublishCreationKind = "unsupported"
    creation_type: str | None = Field(None, max_length=50)
    title: str | None = Field(None, max_length=128)
    body_text: str | None = Field(None, max_length=5000)
    body_html: str | None = Field(None, max_length=20000)
    description: str | None = Field(None, max_length=5000)
    digest: str | None = Field(None, max_length=256)
    author: str | None = Field(None, max_length=64)
    tags: list[str] = Field(default_factory=list)
    cover: PublishExecutionAssetRef | None = None
    images: list[PublishExecutionAssetRef] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class PublishExecutionCreationSnapshot(BaseModel):
    id: uuid.UUID
    title: str | None = None
    content: str | None = None
    content_type: str | None = None
    tags: list[str] = Field(default_factory=list)
    cover_image_url: str | None = None
    structured_content: dict[str, Any] | None = None
    source_app: str | None = None
    source_note: str | None = None


class PublishExecutionTaskParams(BaseModel):
    schema_version: Literal["content.publish.external.v1"] = "content.publish.external.v1"
    workspace_id: uuid.UUID
    publishing_job_id: uuid.UUID
    creation_id: uuid.UUID
    platform_account_id: uuid.UUID
    platform: PublishPlatform
    mode: PublishMode
    executor_key: str = Field(..., min_length=1, max_length=128)
    creation_snapshot: PublishExecutionCreationSnapshot
    assets: list[PublishExecutionAssetRef] = Field(default_factory=list)
    platform_payload: PublishExecutionPayloadSummary | None = None
    remote_id_required: bool = True
    requested_by_user_id: uuid.UUID | None = None


class PublishMetricsPullTaskParams(BaseModel):
    schema_version: Literal["content.publish.metrics.v1"] = "content.publish.metrics.v1"
    workspace_id: uuid.UUID
    publishing_job_id: uuid.UUID
    platform_account_id: uuid.UUID
    platform: PublishPlatform
    remote_id: str = Field(..., min_length=1, max_length=255)
    remote_url: str | None = Field(None, max_length=1000)
    source: str = Field(..., min_length=1, max_length=128)


class PublishDraftConfirmationTaskParams(BaseModel):
    schema_version: Literal["content.publish.draft-confirmation.v1"] = "content.publish.draft-confirmation.v1"
    workspace_id: uuid.UUID
    publishing_job_id: uuid.UUID
    platform_account_id: uuid.UUID
    platform: PublishPlatform
    source_task_run_id: uuid.UUID
    expected_title: str | None = Field(None, max_length=128)
    baseline_ids: list[str] = Field(default_factory=list)
    window_started_at: datetime
    window_ended_at: datetime


class PublishExternalPollTaskParams(BaseModel):
    schema_version: Literal["content.publish.poll.v1"] = "content.publish.poll.v1"
    workspace_id: uuid.UUID
    publishing_job_id: uuid.UUID
    platform_account_id: uuid.UUID
    platform: PublishPlatform
    mode: PublishMode
    draft_remote_id: str | None = Field(None, min_length=1, max_length=255)
    local_draft_id: str | None = Field(None, min_length=1, max_length=255)
    draft_remote_url: str | None = Field(None, max_length=1000)
    source_task_run_id: uuid.UUID | None = None
    expected_title: str | None = Field(None, max_length=128)
    platform_payload: PublishExecutionPayloadSummary | None = None
    poll_attempt: int = Field(0, ge=0)
    observation_started_at: datetime | None = None
    deadline_at: datetime

    @model_validator(mode="after")
    def require_draft_identity(self) -> "PublishExternalPollTaskParams":
        if not self.draft_remote_id and not self.local_draft_id:
            raise ValueError("draft_remote_id or local_draft_id is required")
        return self


class ContentPerformanceMetrics(BaseModel):
    model_config = {"extra": "forbid"}

    views: int | None = Field(None, ge=0)
    sessions: int | None = Field(None, ge=0)
    impressions: int | None = Field(None, ge=0)
    clicks: int | None = Field(None, ge=0)
    likes: int | None = Field(None, ge=0)
    comments: int | None = Field(None, ge=0)
    shares: int | None = Field(None, ge=0)
    saves: int | None = Field(None, ge=0)
    collects: int | None = Field(None, ge=0)
    follows: int | None = Field(None, ge=0)
    active_users: int | None = Field(None, ge=0)
    engaged_sessions: int | None = Field(None, ge=0)
    key_events: int | None = Field(None, ge=0)
    attributed_revenue: float | None = Field(None, ge=0)
    reach: int | None = Field(None, ge=0)
    reposts: int | None = Field(None, ge=0)
    instagram_action_total: int | None = Field(None, ge=0)
    profile_visits: int | None = Field(None, ge=0)
    reactions: int | None = Field(None, ge=0)
    reshares: int | None = Field(None, ge=0)
    sends: int | None = Field(None, ge=0)
    upvotes: int | None = Field(None, ge=0)
    upvote_rate: float | None = Field(None, ge=0)
    awards: int | None = Field(None, ge=0)
    recipients: int | None = Field(None, ge=0)
    opens: int | None = Field(None, ge=0)
    open_rate: float | None = Field(None, ge=0)
    delivery_rate: float | None = Field(None, ge=0)
    link_clicks: int | None = Field(None, ge=0)
    free_subscriptions: int | None = Field(None, ge=0)
    paid_subscriptions: int | None = Field(None, ge=0)
    reading_users: int | None = Field(None, ge=0)
    reading_count: int | None = Field(None, ge=0)
    original_page_users: int | None = Field(None, ge=0)
    original_page_count: int | None = Field(None, ge=0)
    share_users: int | None = Field(None, ge=0)
    share_count: int | None = Field(None, ge=0)
    favorites: int | None = Field(None, ge=0)
    replies: int | None = Field(None, ge=0)
    quotes: int | None = Field(None, ge=0)
    bookmarks: int | None = Field(None, ge=0)
    engaged_views: int | None = Field(None, ge=0)
    subscribers_gained: int | None = Field(None, ge=0)
    subscribers_lost: int | None = Field(None, ge=0)
    watch_time: float | None = Field(None, ge=0)
    average_view_duration: float | None = Field(None, ge=0)
    content_engagement_rate: float | None = Field(None, ge=0)
    engagement_rate_context: dict[str, Any] | None = None
    snapshot_at: datetime
    source: str = Field(..., min_length=1, max_length=128)
    recorded_at: datetime

    @model_validator(mode="after")
    def require_at_least_one_metric(self) -> "ContentPerformanceMetrics":
        metric_values = [
            self.views,
            self.sessions,
            self.impressions,
            self.clicks,
            self.likes,
            self.comments,
            self.shares,
            self.saves,
            self.collects,
            self.follows,
            self.active_users,
            self.engaged_sessions,
            self.key_events,
            self.attributed_revenue,
            self.reach,
            self.reposts,
            self.instagram_action_total,
            self.profile_visits,
            self.reactions,
            self.reshares,
            self.sends,
            self.upvotes,
            self.upvote_rate,
            self.awards,
            self.recipients,
            self.opens,
            self.open_rate,
            self.delivery_rate,
            self.link_clicks,
            self.free_subscriptions,
            self.paid_subscriptions,
            self.reading_users,
            self.reading_count,
            self.original_page_users,
            self.original_page_count,
            self.share_users,
            self.share_count,
            self.favorites,
            self.replies,
            self.quotes,
            self.bookmarks,
            self.engaged_views,
            self.subscribers_gained,
            self.subscribers_lost,
            self.watch_time,
            self.average_view_duration,
            self.content_engagement_rate,
            self.engagement_rate_context,
        ]
        if all(value is None for value in metric_values):
            raise ValueError("At least one content performance metric is required")
        return self


class PublishingExecutorSubmitRequest(BaseModel):
    publishing_job_id: uuid.UUID
    platform_account_id: uuid.UUID
    mode: PublishMode
    scheduled_at: datetime | None = None


class PublishingPublicCandidateConfirmRequest(BaseModel):
    public_url: str = Field(..., min_length=1, max_length=1000)


class PublishingExecutorJobResponse(BaseModel):
    task_run_id: uuid.UUID
    publishing_job_id: uuid.UUID
    platform_account_id: uuid.UUID | None = None
    task_status: str
    platform: PublishPlatform
    mode: PublishMode
    platform_status: ExternalExecutionStatus | None = None
    status_message: str | None = None
    evidence_available: bool = False
    platform_timestamp: datetime | None = None
    window_started_at: datetime | None = None
    window_ended_at: datetime | None = None
    confirmed_at: datetime | None = None
    content_performance: ContentPerformanceMetrics | None = None
    failure_message: str | None = None
    confirmation_scope: Literal["platform", "same_profile_local"] | None = None
    availability: Literal["available", "unavailable", "unknown"] = "unknown"
    availability_reason: str | None = None
    public_observation_status: Literal["not_started", "running", "manual_required", "failed", "completed"] = "not_started"
    public_candidates: list[PublicContentCandidate] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class PublishingExecutorSyncMetricsResponse(BaseModel):
    task_run_id: uuid.UUID
    publishing_job_id: uuid.UUID
    task_status: str


class PublishingExecutorCapabilitiesResponse(BaseModel):
    enabled: bool
    real_runner: bool
    supported_platforms: list[PublishPlatform]
    supported_modes_by_platform: dict[PublishPlatform, list[PublishMode]]
    default_mode: PublishMode = "draft"
    account_login_tasks_enabled: bool
    draft_polling_enabled: bool
    metrics_pull_enabled: bool
    opencli_configured: bool = False
    wechatsync_bridge_configured: bool = False
    profile_root_configured: bool = False
    browser_handoff_enabled: bool = False
    browser_handoff_provider: str | None = None
    browser_runtime_configured: bool = False
    browser_gateway_enabled: bool = False
    browser_worker_ready: bool = False
    browser_max_sessions: int = 0
    profile_root_writable: bool = False
    chromium_configured: bool = False
    novnc_assets_ready: bool = False
    draft_only_product: bool = True


class PlatformMetricCatalogField(BaseModel):
    model_config = {"extra": "forbid"}

    key: str
    label: str
    synonyms: list[str] = Field(default_factory=list)
    raw_field_aliases: list[str] = Field(default_factory=list)
    value_type: Literal["count", "decimal", "percentage", "currency", "duration"]
    unit: str
    requiredness: Literal["required_when_visible", "optional", "provisional"]
    mapping_target: str | None = None
    source_url: str
    source_date: str
    confidence: Literal["verified", "official_page_pending_review", "provisional"]


class PlatformEngagementRateRule(BaseModel):
    model_config = {"extra": "forbid"}

    rate_key: str
    rate_family: Literal[
        "native_rate",
        "exposure_action_rate",
        "content_consumption_action_rate",
        "audience_action_rate",
    ]
    rule_version: str
    numerator_fields: list[str]
    denominator_field: str
    semantic_label_zh: str
    numerator_label_zh: str
    denominator_label_zh: str
    unavailable_reason: str
    source_url: str
    source_date: str
    confidence: Literal["verified", "product_defined"]


class PlatformMetricsCatalogEntry(BaseModel):
    model_config = {"extra": "forbid"}

    shipped_label: str
    canonical_platform: str
    display_name: str
    default_content_type: str
    executor_alias: str | None = None
    draft_supported: bool = False
    metrics_by_content_type: dict[str, list[PlatformMetricCatalogField]] = Field(default_factory=dict)
    rate_rules_by_content_type: dict[str, PlatformEngagementRateRule] = Field(default_factory=dict)
    unsupported_reason: str | None = None


class PlatformMetricsFinancialMetadata(BaseModel):
    model_config = {"extra": "forbid"}

    currency: Literal["ISO-4217"] = "ISO-4217"
    timezone: Literal["IANA"] = "IANA"
    exchange_rate_target: Literal["CNY"] = "CNY"
    attribution_window_days: Literal[14] = 14


class PlatformMetricsCatalogResponse(BaseModel):
    model_config = {"extra": "forbid"}

    version: Literal["2026-08-10"] = "2026-08-10"
    financial_metadata: PlatformMetricsFinancialMetadata = Field(
        default_factory=PlatformMetricsFinancialMetadata
    )
    entries: list[PlatformMetricsCatalogEntry]
