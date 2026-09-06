from __future__ import annotations

import hashlib
import uuid
from datetime import datetime
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


DAM_BINDING_MANIFEST_VERSION: Literal["content-dam-bindings.v1"] = (
    "content-dam-bindings.v1"
)
DAM_BINDING_MANIFEST_MAX_ROWS = 1000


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
        fields = (
            "local_user_id",
            "local_workspace_id",
            "dam_actor_id",
            "dam_workspace_id",
        )
        for field_name in fields:
            values = [getattr(row, field_name) for row in self.bindings]
            if len(values) != len(set(values)):
                raise ValueError(f"bindings contains duplicate {field_name}")
        return self


class ParsedDamBindingManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", arbitrary_types_allowed=True)

    manifest: DamBindingManifest
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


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
    manifest_sha256: str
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


class DamReviewTaskProjection(DamContractModel):
    review_task_id: uuid.UUID
    workspace_id: uuid.UUID
    source_submission_id: uuid.UUID
    target_type: Literal["proposal", "script"]
    status: Literal["pending_review", "approved", "rejected"]
    snapshot_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    task_version: int = Field(ge=1)
    created_at: datetime
    updated_at: datetime
    snapshot_schema_version: Literal["content-submission.v1"] | None = None
    review_comment: str | None = Field(default=None, max_length=1000)
    reject_reason: str | None = Field(default=None, max_length=1000)
    reviewer: DamReviewer | None = None
    reviewed_at: datetime | None = None


class DamSourceTag(DamContractModel):
    id: uuid.UUID
    value: str = Field(min_length=1, max_length=255)
    dimension_id: uuid.UUID
    dimension_name: str = Field(min_length=1, max_length=255)
    source: str = Field(min_length=1, max_length=80)
    confidence: float | None = None


class DamMediaProjection(DamContractModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    title: str = Field(min_length=1, max_length=512)
    original_filename: str = Field(min_length=1, max_length=512)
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
    created_at: datetime
    updated_at: datetime


class DamShortLivedAccess(DamContractModel):
    resource_id: uuid.UUID
    resource_version: int = Field(ge=1)
    url: str = Field(pattern=r"^https?://", max_length=4096)
    expires_at: datetime
    content_disposition: Literal["inline", "attachment"]
    mime_type: str = Field(min_length=1, max_length=128)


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


class DamLifecycleSourceTag(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    value: str = Field(min_length=1, max_length=255)
    dimension_id: uuid.UUID
    dimension_name: str = Field(min_length=1, max_length=255)
    source: str = Field(min_length=1, max_length=80)
    confidence: float | None = None


class DamLifecycleData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    availability: Literal["available", "unavailable", "deleted"] | None = None
    review_status: Literal["pending_review", "approved", "rejected"] | None = None
    review_task_id: uuid.UUID | None = None
    reason_code: str | None = Field(default=None, max_length=120)
    source_tags_snapshot: list[DamLifecycleSourceTag] | None = None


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
        if self.event_type.endswith("tags_changed") and self.data.source_tags_snapshot is None:
            raise ValueError("tags_changed requires source_tags_snapshot")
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
    digest = hashlib.sha256(raw).hexdigest()
    manifest = DamBindingManifest.model_validate_json(raw, strict=True)
    return ParsedDamBindingManifest(
        manifest=manifest,
        sha256=digest,
    )
