import hashlib
import uuid
from datetime import datetime
from pydantic import BaseModel, Field, model_validator


class ReviewTaskCreateRequest(BaseModel):
    contract_version: str = Field(default="dam-content.v1", pattern="^dam-content\\.v1$")
    correlation_id: uuid.UUID | None = None
    target_type: str = Field(pattern="^(proposal|script)$")
    target_id: uuid.UUID
    source_domain: str = Field(default="content", pattern="^content$")
    display_title: str = Field(min_length=1, max_length=255)
    display_summary: str = Field(min_length=1, max_length=2000)
    source_submission_id: uuid.UUID
    snapshot_hash: str = Field(default="", pattern="^[0-9a-f]{64}$")
    snapshot: dict = Field(default_factory=dict)
    actor: dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def _validate_contract(self) -> "ReviewTaskCreateRequest":
        return self.validate_contract()

    def validate_contract(self) -> "ReviewTaskCreateRequest":
        if self.target_id != self.source_submission_id:
            raise ValueError("target_id must equal source_submission_id")
        if self.snapshot.get("schema_version") != "content-submission.v1":
            raise ValueError("unsupported snapshot schema_version")
        if self.snapshot.get("hash_algorithm") != "sha256":
            raise ValueError("unsupported snapshot hash_algorithm")
        actor = self.actor if isinstance(self.actor, dict) else {}
        if not actor.get("actor_id") or str(actor.get("workspace_id")) == "None":
            raise ValueError("actor identity is required")
        supplied = self.snapshot_hash or str(self.snapshot.get("hash") or "")
        payload = self.snapshot.get("payload") if isinstance(self.snapshot, dict) else None
        if not isinstance(payload, dict):
            raise ValueError("snapshot.payload is required")
        if not supplied or supplied != hashlib.sha256(__import__("rfc8785").dumps(payload)).hexdigest():
            raise ValueError("snapshot hash mismatch")
        content_type = payload.get("content_type")
        if self.target_type == "script" and content_type != "script":
            raise ValueError("script target requires script content_type")
        if self.target_type == "proposal" and content_type == "script":
            raise ValueError("script content_type requires script target")
        return self


class ReviewTaskResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    target_type: str
    target_id: uuid.UUID
    source_submission_id: uuid.UUID | None = None
    snapshot_hash: str = ""
    source_domain: str
    display_title: str
    display_summary: str
    status: str
    review_comment: str
    reject_reason: str
    scheme_storage_key: str | None = None
    scheme_filename: str | None = None
    scheme_size: int | None = None
    created_by: uuid.UUID | None
    reviewer_id: uuid.UUID | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    snapshot_schema_version: str = ""
    snapshot_json: dict = Field(default_factory=dict)
    attachment_refs: list = Field(default_factory=list)
    source_service_id: str = "dam"
    origin_actor_id: uuid.UUID | None = None
    origin_actor_role_snapshot: str = ""
    correlation_id: uuid.UUID | None = None
    task_version: int = 1
    resource_version: int = 1
    model_config = {"from_attributes": True}


class ReviewTaskReviewRequest(BaseModel):
    action: str = Field(pattern="^(approve|reject)$")
    expected_task_version: int = Field(ge=1)
    reject_reason: str = Field(default="", max_length=1000)
    review_comment: str = Field(default="", max_length=1000)
    actor_id: uuid.UUID | None = None
