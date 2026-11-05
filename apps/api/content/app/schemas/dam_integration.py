from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


DAM_BINDING_MANIFEST_VERSION: Literal["content-dam-bindings.v1"] = (
    "content-dam-bindings.v1"
)
DAM_BINDING_MANIFEST_MAX_ROWS = 1000

# The immutable content-submission snapshot is identified by a lowercase
# SHA-256 hex digest. Only Content-origin review tasks carry one; DAM-local
# tasks have no Content submission at all.
CONTENT_SUBMISSION_SNAPSHOT_HASH = re.compile(r"^[0-9a-f]{64}$")


class DamVisualTagRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    contract_version: Literal["dam-content.v1"]
    workspace_id: uuid.UUID
    actor_id: uuid.UUID
    upload_task_id: uuid.UUID
    image: str = Field(max_length=1_500_000, pattern=r"^data:image/jpeg;base64,[A-Za-z0-9+/]+=*$")


class DamVisualTagData(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tags: list[str] = Field(max_length=10)
    config_id: uuid.UUID


class DamBindingManifestRow(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    local_user_id: uuid.UUID
    local_workspace_id: uuid.UUID
    dam_actor_id: uuid.UUID
    dam_workspace_id: uuid.UUID
    enabled: bool
    verified_at: datetime

    @field_validator("verified_at")
    @classmethod
    def require_utc_timestamp(cls, value: datetime) -> datetime:
        offset = value.utcoffset()
        if value.tzinfo is None or offset is None:
            raise ValueError("verified_at must include a UTC timezone")
        if offset.total_seconds() != 0:
            raise ValueError("verified_at must be UTC")
        return value


class DamBindingManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    schema_version: Literal["content-dam-bindings.v1"]
    generated_at: datetime
    bindings: list[DamBindingManifestRow] = Field(
        min_length=1,
        max_length=DAM_BINDING_MANIFEST_MAX_ROWS,
    )

    @field_validator("generated_at")
    @classmethod
    def require_utc_timestamp(cls, value: datetime) -> datetime:
        offset = value.utcoffset()
        if value.tzinfo is None or offset is None:
            raise ValueError("generated_at must include a UTC timezone")
        if offset.total_seconds() != 0:
            raise ValueError("generated_at must be UTC")
        return value

    @model_validator(mode="after")
    def require_unique_local_and_remote_ids(self) -> "DamBindingManifest":
        # A Workspace binding is intentionally shared by every bound user in
        # that Workspace. A global admin may therefore appear once per
        # selected Workspace. Actor identity remains globally unique; local
        # user/workspace pairs and remote actor/workspace pairs are unique.
        pair_values = [(row.local_user_id, row.local_workspace_id) for row in self.bindings]
        if len(pair_values) != len(set(pair_values)):
            raise ValueError("bindings contains duplicate local_user_workspace_pair")
        actor_values = [row.dam_actor_id for row in self.bindings]
        if len(actor_values) != len(set(actor_values)):
            raise ValueError("bindings contains duplicate dam_actor_id")
        return self


class ParsedDamBindingManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", arbitrary_types_allowed=True)

    manifest: DamBindingManifest


class DamActorBinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    local_user_id: uuid.UUID
    local_workspace_id: uuid.UUID
    dam_actor_id: uuid.UUID
    dam_workspace_id: uuid.UUID
    verified_at: datetime


class DamBindingImportResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["content-dam-bindings.v1"] = DAM_BINDING_MANIFEST_VERSION
    mode: Literal["dry-run", "apply"]
    result: Literal["validated", "applied", "idempotent", "rejected"]
    row_count: int
    changed_count: int = 0
    idempotent_count: int = 0
    disabled_count: int = 0
    error_code: str | None = None


class DamContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class DamActorAssertion(DamContractModel):
    actor_id: uuid.UUID
    actor_type: Literal["user", "service"]
    origin_domain: Literal["content", "dam"]
    workspace_id: uuid.UUID
    role_snapshot: str = Field(min_length=1, max_length=120)
    origin_actor_id: uuid.UUID | None = None


class DamResponseMeta(DamContractModel):
    request_id: uuid.UUID
    correlation_id: uuid.UUID
    contract_version: Literal["dam-content.v1"]


DataT = TypeVar("DataT")


class DamSingleResponse(DamContractModel, Generic[DataT]):
    data: DataT
    meta: DamResponseMeta


class DamListResponse(DamContractModel, Generic[DataT]):
    data: list[DataT]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    meta: DamResponseMeta


class DamErrorDetail(DamContractModel):
    code: str = Field(min_length=1, max_length=120)
    message: str = Field(min_length=1, max_length=1000)
    retryable: bool


class DamErrorResponse(DamContractModel):
    error: DamErrorDetail
    meta: DamResponseMeta


class DamStableAssetRef(DamContractModel):
    ref_type: Literal["dam_media"]
    ref_id: uuid.UUID
    role: str = Field(min_length=1, max_length=80)
    filename: str = Field(min_length=1, max_length=512)
    mime_type: str = Field(min_length=1, max_length=128)
    size: int = Field(ge=0)
    checksum: str = Field(min_length=1, max_length=160)
    availability: Literal["available", "unavailable", "deleted"]


class DamReviewSnapshotPayload(DamContractModel):
    source_creation_id: uuid.UUID
    source_offer_id: uuid.UUID | None = None
    content_type: str = Field(min_length=1, max_length=50)
    title: str = Field(min_length=1, max_length=512)
    body: str
    structured_content: dict[str, Any]
    tags: list[str]
    asset_refs: list[DamStableAssetRef]


class DamReviewSnapshot(DamContractModel):
    schema_version: Literal["content-submission.v1"]
    hash_algorithm: Literal["sha256"]
    hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    payload: DamReviewSnapshotPayload


class DamReviewTaskCreate(DamContractModel):
    contract_version: Literal["dam-content.v1"]
    correlation_id: uuid.UUID
    source_domain: Literal["content"]
    source_submission_id: uuid.UUID
    target_type: Literal["proposal", "script"]
    target_id: uuid.UUID
    display_title: str = Field(min_length=1, max_length=255)
    display_summary: str = Field(min_length=1, max_length=2000)
    actor: DamActorAssertion
    snapshot: DamReviewSnapshot

    @model_validator(mode="after")
    def validate_submission_invariants(self) -> "DamReviewTaskCreate":
        if self.target_id != self.source_submission_id:
            raise ValueError("target_id must equal source_submission_id")
        if self.target_type == "script" and self.snapshot.payload.content_type != "script":
            raise ValueError("script target requires script content_type")
        if self.target_type != "script" and self.snapshot.payload.content_type == "script":
            raise ValueError("script content_type requires script target")
        return self


class DamReviewer(DamContractModel):
    reviewer_id: uuid.UUID


class DamReviewCommand(DamContractModel):
    action: Literal["approve", "reject"]
    expected_task_version: int = Field(ge=1)
    reject_reason: str = Field(default="", max_length=1000)
    review_comment: str = Field(default="", max_length=1000)


class DamReviewTaskProjection(DamContractModel):
    review_task_id: uuid.UUID
    workspace_id: uuid.UUID
    target_id: uuid.UUID | None = None
    # ``source_submission_id`` + ``snapshot_hash`` are the immutable identity of
    # a *Content* submission. A DAM-local review task reviews an object that
    # lives in DAM (a locally created script / proposal / finished video) and
    # has no Content submission, so DAM stores NULL / empty for both (see
    # ``dam.alembic`` revision ``009_scope_review_identity_uniqueness``, whose
    # uniqueness guard only applies when the identity is present). The validator
    # below keeps the identity mandatory for Content-origin rows, so relaxing it
    # here is not a blanket relaxation.
    source_submission_id: uuid.UUID | None = None
    target_type: Literal["proposal", "script", "finished_video"]
    status: Literal["pending_review", "approved", "rejected"]
    snapshot_hash: str | None = None
    task_version: int = Field(ge=1)
    created_at: datetime
    updated_at: datetime
    snapshot_schema_version: Literal["content-submission.v1"] | None = None
    source_domain: Literal["content", "dam"] | None = None
    display_title: str | None = Field(default=None, max_length=255)
    display_summary: str | None = Field(default=None, max_length=2000)
    snapshot_json: dict[str, Any] | None = None
    body: str | None = None
    attachment_refs: list[dict[str, Any]] = Field(default_factory=list)
    resource_version: int = Field(default=1, ge=1)
    review_comment: str | None = Field(default=None, max_length=1000)
    reject_reason: str | None = Field(default=None, max_length=1000)
    reviewer: DamReviewer | None = None
    submitted_by_name: str | None = None
    reviewer_name: str | None = None
    source_script_submission_id: uuid.UUID | None = None
    reviewed_at: datetime | None = None

    @model_validator(mode="after")
    def enforce_content_submission_identity(self) -> "DamReviewTaskProjection":
        # A DAM-local task (``source_domain == 'dam'``) is not backed by a
        # Content submission: it has no Content PublishingJob id and no
        # immutable content-submission snapshot, so the honest projection is
        # *absence*. Populating a hash of the local content would give one field
        # two meanings (an unauthorized second hash usage); the single source of
        # truth for ``snapshot_hash`` remains the Content submission snapshot.
        if self.source_domain == "dam":
            if self.snapshot_hash and not CONTENT_SUBMISSION_SNAPSHOT_HASH.match(
                self.snapshot_hash
            ):
                raise ValueError(
                    "snapshot_hash must be a 64-character lowercase sha256 hex "
                    "digest when present"
                )
            return self
        # Content-origin (or a legacy projection that omits ``source_domain``)
        # must carry the real immutable-submission identity.
        if self.source_submission_id is None:
            raise ValueError(
                "source_submission_id is required for a Content submission review task"
            )
        if not self.snapshot_hash or not CONTENT_SUBMISSION_SNAPSHOT_HASH.match(
            self.snapshot_hash
        ):
            raise ValueError(
                "snapshot_hash must be a 64-character lowercase sha256 hex digest "
                "for a Content submission review task"
            )
        return self


class DamSourceTag(DamContractModel):
    id: uuid.UUID
    value: str = Field(min_length=1, max_length=255)
    dimension_id: uuid.UUID | None
    dimension_name: str | None = Field(min_length=1, max_length=255)
    source: str = Field(min_length=1, max_length=80)
    confidence: float | None = None


class DamMediaProjection(DamContractModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    title: str = Field(min_length=1, max_length=512)
    original_filename: str = Field(min_length=1, max_length=512)
    folder_name: str = Field(default="", max_length=255)
    relative_path: str = Field(default="", max_length=500)
    file_type: Literal["image", "video", "document"]
    mime_type: str = Field(min_length=1, max_length=128)
    file_size: int = Field(ge=0)
    checksum: str = Field(min_length=1, max_length=160)
    etag: str = Field(min_length=1, max_length=512)
    resource_version: int = Field(ge=1)
    availability: Literal["available", "unavailable", "deleted"]
    tags: list[DamSourceTag]
    custom_tags: list[str]
    script_submission_ids: list[uuid.UUID]
    created_at: datetime
    updated_at: datetime


class DamFinishedVideoProjection(DamContractModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    title: str = Field(min_length=1, max_length=512)
    original_filename: str = Field(min_length=1, max_length=512)
    mime_type: str = Field(pattern=r"^video/")
    file_size: int = Field(ge=0)
    checksum: str = Field(min_length=1, max_length=160)
    etag: str = Field(min_length=1, max_length=512)
    source_script_submission_id: uuid.UUID
    source_script_snapshot_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    review_task_id: uuid.UUID
    review_status: Literal["pending_review", "approved", "rejected"]
    availability: Literal["available", "unavailable", "deleted"]
    resource_version: int = Field(ge=1)
    reviewed_at: datetime | None = None
    uploaded_by: uuid.UUID | None = None
    uploader_name: str | None = None
    reviewer_name: str | None = None
    created_at: datetime
    updated_at: datetime


class DamShortLivedAccess(DamContractModel):
    resource_id: uuid.UUID
    resource_version: int = Field(ge=1)
    url: str = Field(pattern=r"^https?://", max_length=4096)
    expires_at: datetime
    content_disposition: Literal["inline", "attachment"]
    mime_type: str = Field(min_length=1, max_length=128)


class DamFolderProjection(DamContractModel):
    name: str = Field(min_length=1, max_length=255)
    total_files: int = Field(ge=0)
    total_size: int = Field(ge=0)


class DamTagOptionProjection(DamContractModel):
    id: uuid.UUID
    dimension_id: uuid.UUID
    value: str = Field(min_length=1, max_length=50)
    ai_style_prompt: str
    order: int


class DamTagDimensionProjection(DamContractModel):
    id: uuid.UUID
    workspace_id: uuid.UUID | None
    name: str = Field(min_length=1, max_length=50)
    is_system: bool
    ai_prompt: str
    order: int
    options: list[DamTagOptionProjection] = Field(default_factory=list)


class DamMediaAiTagProjection(DamContractModel):
    """AI visual tagging outcome recorded on the linked DAM upload task."""

    media_file_id: uuid.UUID
    status: str = Field(min_length=1, max_length=32)
    attempts: int = Field(ge=0)
    error: str


class VerifiedDamRequest(DamContractModel):
    service_id: Literal["dam"]
    key_id: str
    timestamp: int
    nonce: uuid.UUID
    correlation_id: uuid.UUID
    body_hash: str = Field(pattern=r"^[0-9a-f]{64}$")


class DamReviewSubmitTaskParams(DamContractModel):
    contract_version: Literal["dam-content.v1"]
    local_user_id: uuid.UUID
    local_workspace_id: uuid.UUID
    observed_dam_actor_id: uuid.UUID
    observed_dam_workspace_id: uuid.UUID
    publishing_job_id: uuid.UUID
    snapshot_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    target_type: Literal["proposal", "script"]
    scheduled_at: datetime | None = None


class DamUploadTaskCreate(DamContractModel):
    # HTTP JSON boundaries carry UUIDs as strings. Keep the contract strict on
    # unknown fields while allowing Pydantic's UUID parser to perform the
    # transport mapping before the provider-neutral adapter is called.
    model_config = ConfigDict(extra="forbid", strict=False)

    filename: str = Field(min_length=1, max_length=255)
    file_size: int = Field(default=0, ge=0, le=500 * 1024 * 1024)
    content_type: str = Field(default="", max_length=100)
    resource_type: Literal["media", "script", "scheme", "finished_video"] = "media"
    review_task_id: uuid.UUID | None = None
    title: str = Field(default="", max_length=255)
    note: str = ""
    folder_name: str = Field(default="", max_length=255)
    relative_path: str = Field(default="", max_length=500)
    city: str = Field(default="", max_length=100)
    script_ids: list[uuid.UUID] = Field(default_factory=list)
    tag_option_ids: list[uuid.UUID] = Field(default_factory=list)
    actor_id: uuid.UUID | None = None
    # Present only for a server-side return. Excluded from the JSON sent to
    # DAM, which never sees the bytes; the caller writes them to the object
    # the created task names.
    source_bytes: bytes | None = Field(default=None, exclude=True)


class DamUploadTaskCreateProjection(DamContractModel):
    task_id: uuid.UUID
    status: str
    storage_key: str
    expire_at: datetime | None
    upload_url: str
    fields: dict[str, str]


class DamUploadTaskDetailProjection(DamContractModel):
    id: uuid.UUID
    status: str
    storage_key: str
    original_filename: str
    expected_size: int
    created_at: datetime
    expire_at: datetime | None
    relative_path: str
    media_file_id: uuid.UUID | None = None
    error_message: str = ""


class DamUploadTaskConfirmProjection(DamContractModel):
    detail: str = "ok"
    resource_type: str
    resource_id: uuid.UUID | None = None


class DamMediaScriptLinkRequest(DamContractModel):
    script_ids: list[uuid.UUID] = Field(default_factory=list)


class DamMediaScriptLinkProjection(DamContractModel):
    media_file_id: uuid.UUID
    script_ids: list[uuid.UUID]


class DamMediaReconcileTaskParams(DamContractModel):
    contract_version: Literal["dam-content.v1"]
    local_user_id: uuid.UUID
    local_workspace_id: uuid.UUID
    observed_dam_actor_id: uuid.UUID
    observed_dam_workspace_id: uuid.UUID
    page_size: int = Field(default=100, ge=1, le=100)
    scheduled_at: datetime | None = None


class DamInboundActor(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor_id: uuid.UUID
    actor_type: Literal["user", "service"]
    origin_domain: Literal["dam"]
    workspace_id: uuid.UUID
    role_snapshot: str = Field(min_length=1, max_length=120)
    origin_actor_id: uuid.UUID | None = None


class DamLifecycleData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    availability: Literal["available", "unavailable", "deleted"] | None = None
    review_status: Literal["pending_review", "approved", "rejected"] | None = None
    review_task_id: uuid.UUID | None = None
    reason_code: str | None = Field(default=None, max_length=120)


class DamLifecycleEventRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: Literal["dam-content.v1"]
    event_id: uuid.UUID
    correlation_id: uuid.UUID
    event_type: Literal[
        "media.availability_changed",
        "media.deleted",
        "media.tags_changed",
        "video.availability_changed",
        "video.review_changed",
        "video.deleted",
    ]
    workspace_id: uuid.UUID
    aggregate_type: Literal["media_file", "finished_video"]
    aggregate_id: uuid.UUID
    resource_version: int = Field(ge=1)
    occurred_at: datetime
    data: DamLifecycleData
    actor: DamInboundActor

    @model_validator(mode="after")
    def validate_event_shape(self) -> "DamLifecycleEventRequest":
        expected_aggregate = "media_file" if self.event_type.startswith("media.") else "finished_video"
        if self.aggregate_type != expected_aggregate:
            raise ValueError("aggregate_type does not match event_type")
        if self.actor.workspace_id != self.workspace_id:
            raise ValueError("actor workspace must equal event workspace")
        if self.event_type.endswith(".deleted") and self.data.availability != "deleted":
            raise ValueError("deleted event requires availability=deleted")
        return self


class DamLifecycleEventData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["applied", "stale"]
    event_id: uuid.UUID
    aggregate_id: uuid.UUID
    duplicate: bool = False


class DamLifecycleEventResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    data: DamLifecycleEventData
    meta: DamResponseMeta


class DamScriptSubmissionProjection(DamContractModel):
    publishing_job_id: uuid.UUID
    workspace_id: uuid.UUID
    creation_id: uuid.UUID
    content_type: Literal["script"]
    title: str = Field(min_length=1, max_length=512)
    approval_status: Literal["confirmed"]
    snapshot_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    confirmed_at: datetime
    source_availability: Literal["available", "unavailable"]
    updated_at: datetime


def parse_dam_binding_manifest(raw: bytes) -> ParsedDamBindingManifest:
    manifest = DamBindingManifest.model_validate_json(raw, strict=True)
    return ParsedDamBindingManifest(manifest=manifest)
