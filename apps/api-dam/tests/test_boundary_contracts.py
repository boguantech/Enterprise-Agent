from __future__ import annotations

import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
import httpx
from fastapi import HTTPException

from routers.media import _contract_media_response
from routers.videos import _contract_video_response
from services.media_service import update_media_tags
from integrations import oss_client
from config import settings
from integrations.contract import redact_log_value, log_dam_security_event
from main import app
from routers.review_tasks import _contract_projection
from routers.review_tasks import execute_review
from schemas.review_task import ReviewTaskReviewRequest


def _video(**overrides):
    values = dict(
        id=uuid.uuid4(), workspace_id=uuid.uuid4(), title="v", original_filename="v.mp4",
        mime_type="video/mp4", file_size=10, checksum="sha256:" + "a" * 64, etag="e",
        source_script_submission_id=uuid.uuid4(), source_script_snapshot_hash="b" * 64,
        review_task_id=uuid.uuid4(), review_status="approved", availability="available",
        resource_version=2, reviewed_at=None,
        uploaded_by=uuid.uuid4(), reviewed_by=None,
        created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc),
    )
    values.update(overrides)
    return SimpleNamespace(**values)


def test_video_contract_rejects_unverified_source_or_missing_review_task():
    with pytest.raises(HTTPException, match="SOURCE_SCRIPT_UNVERIFIED"):
        _contract_video_response(_video(source_script_snapshot_hash="short"))
    with pytest.raises(HTTPException, match="SOURCE_SCRIPT_UNVERIFIED"):
        _contract_video_response(_video(review_task_id=None))


def test_video_contract_freezes_source_observation_and_lifecycle_fields():
    video = _video(availability="deleted", resource_version=7)
    projection = _contract_video_response(video)
    assert projection["source_script_submission_id"] == video.source_script_submission_id
    assert projection["source_script_snapshot_hash"] == "b" * 64
    assert projection["availability"] == "deleted"
    assert projection["resource_version"] == 7
    assert "storage_key" not in projection


def test_media_contract_projects_tags_and_excludes_storage_and_short_urls():
    media = SimpleNamespace(
        id=uuid.uuid4(), workspace_id=uuid.uuid4(), title="m", original_filename="m.jpg",
        file_type="image", mime_type="image/jpeg", file_size=4, checksum="sha256:" + "c" * 64,
        etag="etag", resource_version=3, availability="available", custom_tags=["manual"],
        storage_key="private/key", folder_name="", created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc), tags=[],
    )
    projection = _contract_media_response(media, [])
    assert projection["custom_tags"] == ["manual"]
    assert projection["resource_version"] == 3
    assert "storage_key" not in projection
    assert "preview_url" not in projection


@pytest.mark.asyncio
async def test_media_tag_update_preserves_ai_tags_and_scopes_manual_rows():
    workspace_id = uuid.uuid4()
    media_id = uuid.uuid4()
    manual = SimpleNamespace(media_file_id=media_id, source="manual")
    ai = SimpleNamespace(media_file_id=media_id, source="vision_llm")
    deleted = []
    added = []

    class Result:
        def __init__(self, value):
            self.value = value

        def scalars(self):
            return self

        def all(self):
            return self.value

        def scalar_one_or_none(self):
            return None

    class DB:
        def __init__(self):
            self.calls = 0

        async def execute(self, statement):
            self.calls += 1
            if self.calls == 1:
                return Result([manual])
            return Result([])

        async def delete(self, item):
            deleted.append(item)

        def add(self, item):
            added.append(item)

        async def flush(self):
            return None

    media = SimpleNamespace(id=media_id, workspace_id=workspace_id, uploaded_by=uuid.uuid4())
    await update_media_tags(DB(), media, [], "")
    assert deleted == [manual]
    assert ai not in deleted
    assert added == []


def test_short_url_resolution_is_disabled_without_real_oss_and_never_returns_storage_key(monkeypatch):
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "local")
    assert oss_client.get_preview_url("private/object") is None
    assert oss_client.get_download_url("private/object", "file.jpg") is None


def test_storage_policy_is_provider_neutral(monkeypatch):
    class Client:
        def generate_presigned_post(self, **kwargs):
            assert kwargs["Bucket"] == "bucket"
            assert ["content-length-range", 0, 500 * 1024 * 1024] in kwargs["Conditions"]
            return {"url": "http://localhost:9000/bucket", "fields": {"key": kwargs["Key"], "x-amz-algorithm": "AWS4-HMAC-SHA256"}}

    monkeypatch.setattr(settings, "STORAGE_BACKEND", "s3")
    monkeypatch.setattr(settings, "STORAGE_ENDPOINT", "http://minio:9000")
    monkeypatch.setattr(settings, "STORAGE_PUBLIC_ENDPOINT", "http://localhost:9000")
    monkeypatch.setattr(settings, "STORAGE_BUCKET_NAME", "bucket")
    monkeypatch.setattr(settings, "STORAGE_ACCESS_KEY_ID", "minioadmin")
    monkeypatch.setattr(settings, "STORAGE_SECRET_ACCESS_KEY", "minioadmin")
    monkeypatch.setattr(oss_client, "_client", lambda public=False: Client())
    policy = oss_client.get_oss_presign_post("media/object")
    assert policy["upload_url"] == "http://localhost:9000/bucket"
    assert "fields" in policy and "policy" not in policy
    from schemas.upload_task import UploadTaskCreateRequest
    with pytest.raises(ValueError):
        UploadTaskCreateRequest(filename="oversize.tif", file_size=500 * 1024 * 1024 + 1)
    from services.upload_task_service import _determine_file_type
    assert _determine_file_type("reported.tiff", "image/tiff") == "image"
    assert _determine_file_type("reported.tif", "image/tiff") == "image"


def test_security_logging_redacts_object_refs_and_exports_only_allowlisted_fields(caplog):
    workspace_id = uuid.uuid4()
    sensitive = "oss://bucket/private/secret-object?signature=abc"
    assert redact_log_value(sensitive) != sensitive
    assert redact_log_value(sensitive) == redact_log_value(sensitive)
    with caplog.at_level("WARNING"):
        log_dam_security_event(
            event_type="transport",
            operation="D-05",
            result="retryable",
            workspace_id=workspace_id,
            latency_ms=12,
            retry_classification="retryable",
        )
    record = caplog.records[-1]
    assert record.message == "dam_security_event"
    assert record.__dict__["contract_version"] == "dam-content.v1"
    assert record.__dict__["workspace_hash"] != str(workspace_id)
    assert "signature" not in record.getMessage().lower()
    assert "secret" not in record.getMessage().lower()


@pytest.mark.asyncio
async def test_request_guard_rejects_oversized_body_before_auth_or_domain_work():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://dam.test") as client:
        response = await client.post(
            "/api/v1/dam/00000000-0000-4000-8000-000000000002/upload-tasks",
            content=b"{}",
            headers={"Content-Length": str(2 * 1024 * 1024 + 1)},
        )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "REQUEST_BODY_TOO_LARGE"


@pytest.mark.asyncio
async def test_request_body_guard_does_not_require_external_runtime_service():
    """DAM request-body protection remains local and dependency-free."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://dam.test") as client:
        response = await client.get(
            "/api/v1/dam/00000000-0000-4000-8000-000000000002/media"
        )
    assert response.status_code in {401, 403}


def test_review_projection_contains_only_persisted_audit_facts_and_redacts_sensitive_values():
    task = SimpleNamespace(
        id=uuid.uuid4(), workspace_id=uuid.uuid4(), source_submission_id=uuid.uuid4(),
        target_id=uuid.uuid4(), created_by=None, origin_actor_id=None,
        target_type="script", source_domain="content", display_title="Script",
        display_summary="Summary", status="approved", snapshot_schema_version="content-submission.v1",
        snapshot_hash="a" * 64, snapshot_json={"content_type": "script"}, attachment_refs=[],
        task_version=2, resource_version=3, review_comment="approved", reject_reason="",
        reviewer_id=uuid.uuid4(), reviewed_at=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc),
    )
    projection = _contract_projection(task, {task.reviewer_id: "审核员"})
    assert projection["status"] == "approved"
    assert projection["snapshot_hash"] == "a" * 64
    assert projection["reviewer_name"] == "审核员"
    assert projection["submitted_by_name"] is None
    assert "email" not in projection
    assert "storage_key" not in projection
    assert "signature" not in str(projection).lower()
    assert "secret" not in str(projection).lower()


def test_media_projection_requires_observed_storage_metadata():
    from routers.media import _contract_media_response

    media = SimpleNamespace(tags=[], checksum="", etag="", storage_key="ordinary/path.png")
    with pytest.raises(HTTPException) as error:
        _contract_media_response(media, [])
    assert error.value.status_code == 409
    assert error.value.detail == "STORAGE_METADATA_UNVERIFIED"


def _review_task(**overrides):
    values = dict(
        id=uuid.uuid4(), workspace_id=uuid.uuid4(), target_type="script", target_id=uuid.uuid4(),
        source_submission_id=uuid.uuid4(), snapshot_hash="a" * 64, source_domain="dam",
        display_title="Script", display_summary="Summary", status="approved",
        review_comment="ok", reject_reason="", scheme_storage_key="", scheme_filename="", scheme_size=0,
        created_by=uuid.uuid4(), reviewer_id=uuid.uuid4(), reviewed_at=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc),
        snapshot_schema_version="content-submission.v1", snapshot_json={}, attachment_refs=[],
        source_service_id="dam", origin_actor_id=uuid.uuid4(), origin_actor_role_snapshot="dam_operator",
        correlation_id=uuid.uuid4(), task_version=2, resource_version=2,
    )
    values.update(overrides)
    return SimpleNamespace(**values)


@pytest.mark.asyncio
async def test_review_terminal_duplicate_is_idempotent_and_opposite_action_is_rejected(monkeypatch):
    task = _review_task()

    async def authorized(*_args, **_kwargs):
        return SimpleNamespace(dam_role="dam_operator")

    monkeypatch.setattr("routers.review_tasks.authorize_signed_actor", authorized)

    class Result:
        def scalar_one_or_none(self):
            return task

    class DB:
        async def execute(self, _statement):
            return Result()

    request = SimpleNamespace(state=SimpleNamespace())
    current_user = SimpleNamespace(id=uuid.uuid4(), is_super_admin=False)
    duplicate = await execute_review(
        workspace_id=task.workspace_id,
        task_id=task.id,
        body=ReviewTaskReviewRequest(action="approve", expected_task_version=2),
        request=request,
        current_user=current_user,
        db=DB(),
    )
    assert duplicate["data"]["status"] == "approved"
    with pytest.raises(HTTPException) as opposite:
        await execute_review(
            workspace_id=task.workspace_id,
            task_id=task.id,
            body=ReviewTaskReviewRequest(action="reject", expected_task_version=2),
            request=request,
            current_user=current_user,
            db=DB(),
        )
    assert opposite.value.status_code == 409
