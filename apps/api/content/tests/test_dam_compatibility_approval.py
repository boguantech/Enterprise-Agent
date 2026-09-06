from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

from app.application.publishing_service import PublishingService
from app.schemas.publish import PublishChannelCreate
from pydantic import ValidationError
import pytest


async def test_compatibility_submission_creates_confirmed_job_without_channel():
    workspace_id = uuid4()
    creation = SimpleNamespace(
        id=uuid4(),
        workspace_id=workspace_id,
        offer_id=None,
        title="待提交图文",
        content="正文",
        content_type="article",
        tags=[],
        source_app="article",
        source_note=None,
        structured_content={},
        cover_image_url=None,
    )
    captured: dict[str, object] = {}
    created_job = SimpleNamespace(**{
        "id": uuid4(),
        "review_channel_id": None,
        "channel_id": None,
        "review_status": "delivered",
        "approval_status": "confirmed",
        "dispatch_status": "not_requested",
        "review_delivered_at": datetime.now().astimezone(),
        "confirmed_at": datetime.now().astimezone(),
    })

    class FakeJobRepo:
        async def create(self, **kwargs):
            captured.update(kwargs)
            return created_job

    class FakeSession:
        async def flush(self):
            return None

    svc = PublishingService(FakeSession())
    svc.job_repo = FakeJobRepo()
    svc._load_compliance_summary = AsyncMock(return_value=None)

    result = await svc.create_compatibility_approved_job(
        workspace_id=workspace_id,
        creation=creation,
        snapshot_overrides={"review_batch_id": str(uuid4())},
    )

    assert result is created_job
    assert captured["review_channel_id"] is None
    assert captured["channel_id"] is None
    assert captured["review_status"] == "delivered"
    assert captured["approval_status"] == "confirmed"
    assert captured["dispatch_status"] == "not_requested"
    assert captured["review_delivered_at"] is not None
    assert captured["confirmed_at"] is not None
    assert captured["payload_snapshot"]["review_mode"] == "dam_compatibility_bypass"


def test_runtime_has_no_internal_self_review_fallback():
    root = Path(__file__).resolve().parents[1]
    sources = [
        root / "app/api/review_list.py",
        root / "app/application/publishing_service.py",
    ]

    for source in sources:
        assert "internal_self_review" not in source.read_text(encoding="utf-8")

    with pytest.raises(ValidationError):
        PublishChannelCreate(
            workspace_id=uuid4(),
            name="hidden",
            role="review",
            adapter_type="internal_self_review",
        )


def test_cleanup_command_has_dry_run_and_preserves_content_scope():
    root = Path(__file__).resolve().parents[1]
    script = root / "scripts/cleanup_internal_self_review.py"

    assert script.exists()
    source = script.read_text(encoding="utf-8")
    assert "--execute" in source
    assert "internal_self_review" in source
    assert "PublishingJob" in source
    assert "TaskRun" in source
    assert "DELETE FROM creations" not in source
    assert "DELETE FROM workspaces" not in source
    assert "DELETE FROM platform_accounts" not in source


def test_openapi_exposes_channel_free_review_compatibility_contract():
    schema_path = Path(__file__).resolve().parents[4] / "docs/Content/api-contracts/openapi-schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    schemas = schema["components"]["schemas"]

    assert set(schemas["ReviewListSubmitRequest"]["properties"]) == {"items"}
    review_channel = schemas["ReviewSubmissionJobResponse"]["properties"]["review_channel_id"]
    assert {variant.get("type") for variant in review_channel["anyOf"]} == {"string", "null"}
    publish_channel = schemas["PublishJobResponse"]["properties"]["review_channel_id"]
    assert {variant.get("type") for variant in publish_channel["anyOf"]} == {"string", "null"}


def test_migrations_make_both_review_channel_columns_nullable():
    versions = Path(__file__).resolve().parents[1] / "alembic/versions"
    review_migration = (versions / "dam1_nullable_review_channel.py").read_text(encoding="utf-8")
    compat_migration = (versions / "dam2_nullable_compat_channel.py").read_text(encoding="utf-8")

    assert '"review_channel_id"' in review_migration
    assert '"channel_id"' in compat_migration
    assert "nullable=True" in review_migration
    assert "nullable=True" in compat_migration
