from __future__ import annotations

import os
import json
from datetime import datetime, timezone
from urllib.parse import urlencode
from uuid import uuid4

import pytest
from starlette.requests import Request
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.ext.compiler import compiles

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"

from app.adapters.dam_contract import DamContractError, DamHmacSigner
from app.api.publish import get_publish_job, list_publish_jobs, receive_publish_callback
from app.application.publishing_service import (
    PublishingService,
    build_dam_review_snapshot,
    execute_dam_review_submit_task,
)
from app.config import settings
from app.exceptions import AppError, ConflictError
from app.models.content_audit_record import ContentAuditRecord
from app.models.account_quota_policy import AccountQuotaPolicy
from app.models.creation import Creation
from app.models.offer import Offer
from app.models.inbound_dam_receipt import InboundDamReceipt
from app.models.publishing_job import PublishingJob
from app.models.task_run import TaskRun
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.dam_integration import DamReviewTaskProjection
from app.schemas.publish import DamReviewCallbackRequest


@compiles(JSONB, "sqlite")
def _compile_jsonb_as_json(_type, _compiler, **_kwargs):
    return "JSON"


@pytest.fixture
async def review_db():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as connection:
        for table in (
            Workspace.__table__,
            AccountQuotaPolicy.__table__,
            User.__table__,
            Creation.__table__,
            Offer.__table__,
            PublishingJob.__table__,
            TaskRun.__table__,
            InboundDamReceipt.__table__,
            ContentAuditRecord.__table__,
        ):
            await connection.run_sync(table.create)
    try:
        yield session_factory
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_browser_script_proxy_uses_confirmed_real_projection_without_fallback(review_db, monkeypatch):
    from types import SimpleNamespace
    from fastapi import HTTPException
    from app.api import dam_proxy

    async with review_db() as session:
        workspace, user, creation = await _seed_bound_submission(session)
        binding = SimpleNamespace(local_workspace_id=workspace.id)

        async def bound(_db, _request):
            return binding

        monkeypatch.setattr(dam_proxy, "_binding", bound)
        compat = PublishingJob(
            workspace_id=workspace.id, creation_id=creation.id,
            approval_status="confirmed", status="confirmed",
            payload_snapshot={"content_type": "article", "review_mode": "dam_compatibility_bypass"},
        )
        session.add(compat)
        await session.flush()
        response = await dam_proxy.list_published_scripts(None, session, 1, 20)
        assert response["data"] == []
        assert response["total"] == 0
        with pytest.raises(HTTPException) as error:
            await dam_proxy.get_published_script(compat.id, None, session)
        assert error.value.status_code == 404

        real = PublishingJob(
            workspace_id=workspace.id, creation_id=creation.id,
            approval_status="confirmed", status="confirmed", confirmed_at=datetime.now(timezone.utc),
            snapshot_hash="a" * 64,
            payload_snapshot={"content_type": "script", "review_mode": "dam_real", "title": "Confirmed script"},
        )
        session.add(real)
        await session.flush()
        response = await dam_proxy.list_published_scripts(None, session, 1, 20)
        assert response["total"] == 1
        assert response["data"][0]["workspace_id"] == str(workspace.dam_workspace_id)
        assert response["data"][0]["snapshot_hash"] == real.snapshot_hash
        detail = await dam_proxy.get_published_script(real.id, None, session)
        assert detail["data"] == response["data"][0]


def _enable_real(monkeypatch) -> None:
    monkeypatch.setattr(settings, "DAM_INTEGRATION_MODE", "real")
    monkeypatch.setattr(settings, "DAM_API_BASE", "https://dam.example.test")
    monkeypatch.setattr(settings, "DAM_HMAC_CURRENT_KEY_ID", "current")
    monkeypatch.setattr(settings, "DAM_HMAC_CURRENT_SECRET", "current-secret")
    monkeypatch.setattr(settings, "DAM_HMAC_PREVIOUS_KEY_ID", "previous")
    monkeypatch.setattr(settings, "DAM_HMAC_PREVIOUS_SECRET", "previous-secret")
    # The inbound verifier has its own directional rotation set.  Keep the
    # fixture explicit so callback and C-03/C-04 tests exercise the same
    # current/previous contract as production.
    monkeypatch.setattr(settings, "DAM_SERVICE_HMAC_CURRENT_KEY_ID", "current")
    monkeypatch.setattr(settings, "DAM_SERVICE_HMAC_CURRENT_SECRET", "current-secret")
    monkeypatch.setattr(settings, "DAM_SERVICE_HMAC_PREVIOUS_KEY_ID", "previous")
    monkeypatch.setattr(settings, "DAM_SERVICE_HMAC_PREVIOUS_SECRET", "previous-secret")
    monkeypatch.setattr(settings, "CONTENT_API_EMBEDDED_WORKER", False)
    monkeypatch.setattr(settings, "DAM_CONTRACT_PROBE_VERIFIED", True)
    monkeypatch.setattr(
        "app.adapters.dam_contract.read_worker_runtime_readiness",
        lambda: {
            "worker_ready": True,
            "worker_id": "content-worker-browser",
            "worker_instance_id": "test-worker-instance",
        },
    )


async def _seed_bound_submission(session):
    now = datetime.now(timezone.utc)
    workspace = Workspace(
        name="Bound",
        dam_workspace_id=uuid4(),
        dam_binding_enabled=True,
        dam_binding_verified_at=now,
    )
    session.add(workspace)
    await session.flush()
    user = User(
        email=f"{uuid4()}@example.test",
        hashed_password="x",
        workspace_id=workspace.id,
        dam_actor_id=uuid4(),
        dam_binding_enabled=True,
        dam_binding_verified_at=now,
    )
    creation = Creation(
        workspace_id=workspace.id,
        title="Immutable script",
        content="A stable body",
        content_type="script",
        tags=["stable"],
        structured_content={
            "sections": [{"text": "one", "preview_url": "https://ephemeral.invalid/1"}],
        },
    )
    session.add_all([user, creation])
    await session.flush()
    return workspace, user, creation


@pytest.mark.asyncio
@pytest.mark.parametrize("structured, expected", [
    ({"content_type": "video"}, "script"),
    (None, "script"),
    ({"content_type": "text_post"}, "script_text_post"),
])
async def test_script_writer_persists_reviewable_type(review_db, structured, expected):
    from app.application.script_writer_service import ScriptWriterService
    from app.schemas.app import ScriptWriterRequest
    async with review_db() as session:
        workspace, _, _ = await _seed_bound_submission(session)
        offer = Offer(workspace_id=workspace.id, name="stub tutorial product")
        session.add(offer)
        await session.flush()
        creation_id = await ScriptWriterService(session)._save_creation(
            ScriptWriterRequest(offer_id=offer.id, topic="stub shooting script"),
            "Three shots", structured,
        )
        assert creation_id is not None
        session.expire_all()
        from uuid import UUID
        saved = await session.get(Creation, UUID(creation_id))
        assert saved.content_type == expected
        assert saved.structured_content == structured


@pytest.mark.asyncio
@pytest.mark.parametrize("content_type, target", [
    ("script", "script"), ("script_video", "script"), ("script_writer", "script"),
    ("script_text_post", "script"), ("article", "proposal"),
])
async def test_review_submission_routes_generated_types(review_db, monkeypatch, content_type, target):
    from unittest.mock import AsyncMock
    from app.api import review_list
    from app.schemas.review_list import ReviewListSubmitRequest, ReviewListSubmitItem
    _enable_real(monkeypatch)
    async with review_db() as session:
        workspace, user, creation = await _seed_bound_submission(session)
        creation.content_type = content_type
        creation.review_batch_id = uuid4()
        await session.flush()
        monkeypatch.setattr(review_list, "enforce_request_workspace_id", AsyncMock(return_value=workspace.id))
        monkeypatch.setattr(review_list, "get_request_user", AsyncMock(return_value=user))
        result = await review_list.submit_review_list(
            creation.review_batch_id,
            ReviewListSubmitRequest(items=[ReviewListSubmitItem(creation_id=creation.id)]),
            None, session,
        )
        job = await session.get(PublishingJob, result.jobs[0].publishing_job_id)
        assert job.payload_snapshot["content_type"] == ("script" if target == "script" else content_type)
        task = (await session.execute(select(TaskRun))).scalar_one()
        assert task.params["target_type"] == target


@pytest.mark.asyncio
async def test_script_filter_includes_legacy_writer_types(review_db):
    from app.infrastructure.creation_repo import CreationRepository
    async with review_db() as session:
        workspace, _, _ = await _seed_bound_submission(session)
        for content_type in ("script_video", "script_writer", "script_text_post", "article"):
            session.add(Creation(workspace_id=workspace.id, title="stub filter", content="stub body", content_type=content_type))
        await session.flush()
        rows, total = await CreationRepository(session).list(workspace_id=workspace.id, content_type="script")
        assert total == 4
        assert {row.content_type for row in rows} == {"script", "script_video", "script_writer", "script_text_post"}


@pytest.mark.asyncio
@pytest.mark.parametrize("action", ["confirm_job", "reject_job"])
async def test_real_review_rejects_legacy_terminal_actions(
    review_db,
    monkeypatch,
    action,
) -> None:
    _enable_real(monkeypatch)
    async with review_db() as session:
        workspace, user, creation = await _seed_bound_submission(session)
        job = await PublishingService(session).create_real_dam_review_job(
            workspace_id=workspace.id,
            creation=creation,
            requested_by_user_id=user.id,
            target_type="script",
        )
        job.review_status = "delivered"
        await session.flush()

        with pytest.raises(ConflictError, match="signed review callback"):
            await getattr(PublishingService(session), action)(job.id)

        await session.refresh(job)
        assert job.approval_status == "pending"
        assert job.confirmed_at is None


def test_canonical_snapshot_excludes_ephemeral_locations() -> None:
    creation = Creation(
        id=uuid4(),
        workspace_id=uuid4(),
        title="Proposal",
        content="Body",
        content_type="article",
        tags=["one"],
        structured_content={
            "body": {"text": "stable", "download_url": "https://temporary.invalid"},
            "token": "must-not-cross-domain",
        },
    )
    first = build_dam_review_snapshot(creation, target_type="proposal")
    second = build_dam_review_snapshot(creation, target_type="proposal")

    assert first.hash == second.hash
    assert first.payload.structured_content == {"body": {"text": "stable"}}


@pytest.mark.asyncio
async def test_real_review_freezes_job_and_queues_existing_taskrun(review_db, monkeypatch) -> None:
    _enable_real(monkeypatch)
    async with review_db() as session:
        workspace, user, creation = await _seed_bound_submission(session)
        job = await PublishingService(session).create_real_dam_review_job(
            workspace_id=workspace.id,
            creation=creation,
            requested_by_user_id=user.id,
            target_type="script",
        )

        task = (
            await session.execute(select(TaskRun).where(TaskRun.entity_id == job.id))
        ).scalar_one()
        assert job.snapshot_hash == job.payload_snapshot["dam_submission"]["hash"]
        assert job.review_status == "queued"
        assert job.approval_status == "pending"
        assert task.task_type == "dam.review.submit"
        assert task.unique_key == f"review:{job.id}:{job.snapshot_hash}"
        assert task.params["observed_dam_actor_id"] == str(user.dam_actor_id)


@pytest.mark.asyncio
async def test_real_review_job_and_task_roll_back_as_one_transaction(review_db, monkeypatch) -> None:
    _enable_real(monkeypatch)
    async with review_db() as session:
        workspace, user, creation = await _seed_bound_submission(session)
        await session.commit()
        job = await PublishingService(session).create_real_dam_review_job(
            workspace_id=workspace.id,
            creation=creation,
            requested_by_user_id=user.id,
            target_type="script",
        )
        job_id = job.id
        await session.rollback()

        assert await session.get(PublishingJob, job_id) is None
        assert (
            await session.execute(select(TaskRun).where(TaskRun.entity_id == job_id))
        ).scalar_one_or_none() is None


@pytest.mark.asyncio
async def test_worker_rechecks_binding_and_writes_only_strict_projection(review_db, monkeypatch) -> None:
    _enable_real(monkeypatch)
    async with review_db() as session:
        workspace, user, creation = await _seed_bound_submission(session)
        job = await PublishingService(session).create_real_dam_review_job(
            workspace_id=workspace.id,
            creation=creation,
            requested_by_user_id=user.id,
            target_type="script",
        )
        task = (
            await session.execute(select(TaskRun).where(TaskRun.entity_id == job.id))
        ).scalar_one()
        task.attempts = 1

        projection = DamReviewTaskProjection(
            review_task_id=uuid4(),
            workspace_id=workspace.dam_workspace_id,
            source_submission_id=job.id,
            target_type="script",
            status="pending_review",
            snapshot_hash=job.snapshot_hash,
            task_version=1,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        class StubClient:
            calls = 0

            async def create_review_task(self, **kwargs):
                self.calls += 1
                assert kwargs["request"].snapshot.hash == job.snapshot_hash
                return projection

        stub = StubClient()
        monkeypatch.setattr(
            "app.application.publishing_service.get_dam_contract_client",
            lambda: stub,
        )
        await execute_dam_review_submit_task(session, task)

        assert stub.calls == 1
        assert job.review_status == "delivered"
        assert job.approval_status == "pending"
        assert job.remote_refs["dam_review"]["review_task_id"] == str(projection.review_task_id)
        assert "remote_url" not in job.remote_refs["dam_review"]

        user.dam_binding_enabled = False
        job.review_status = "queued"
        with pytest.raises(AppError, match="DAM_BINDING_DISABLED"):
            await execute_dam_review_submit_task(session, task)
        assert stub.calls == 1
        assert job.review_status == "failed"


@pytest.mark.asyncio
async def test_retryable_delivery_keeps_pending_fact_and_recovers_without_compat_success(
    review_db,
    monkeypatch,
) -> None:
    _enable_real(monkeypatch)
    async with review_db() as session:
        workspace, user, creation = await _seed_bound_submission(session)
        job = await PublishingService(session).create_real_dam_review_job(
            workspace_id=workspace.id,
            creation=creation,
            requested_by_user_id=user.id,
            target_type="script",
        )
        task = (
            await session.execute(select(TaskRun).where(TaskRun.entity_id == job.id))
        ).scalar_one()
        task.attempts = 1
        projection = DamReviewTaskProjection(
            review_task_id=uuid4(),
            workspace_id=workspace.dam_workspace_id,
            source_submission_id=job.id,
            target_type="script",
            status="pending_review",
            snapshot_hash=job.snapshot_hash,
            task_version=1,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        class StubClient:
            calls = 0

            async def create_review_task(self, **_kwargs):
                self.calls += 1
                if self.calls == 1:
                    raise DamContractError(
                        "DAM_TRANSPORT_RETRYABLE",
                        "temporary transport failure",
                        503,
                        retryable=True,
                    )
                return projection

        stub = StubClient()
        monkeypatch.setattr(
            "app.application.publishing_service.get_dam_contract_client",
            lambda: stub,
        )
        with pytest.raises(DamContractError, match="temporary transport failure"):
            await execute_dam_review_submit_task(session, task)
        assert job.review_status == "queued"
        assert job.approval_status == "pending"
        assert job.confirmed_at is None
        assert job.last_error["retryable"] is True

        task.attempts = 2
        await execute_dam_review_submit_task(session, task)
        assert job.review_status == "delivered"
        assert job.approval_status == "pending"
        assert stub.calls == 2


@pytest.mark.asyncio
async def test_callback_is_monotonic_and_terminal_cannot_reverse(review_db, monkeypatch) -> None:
    _enable_real(monkeypatch)
    async with review_db() as session:
        workspace, user, creation = await _seed_bound_submission(session)
        job = await PublishingService(session).create_real_dam_review_job(
            workspace_id=workspace.id,
            creation=creation,
            requested_by_user_id=user.id,
            target_type="script",
        )
        review_task_id = uuid4()
        job.review_status = "delivered"
        job.remote_refs = {
            "dam_review": {
                "review_task_id": str(review_task_id),
                "dam_workspace_id": str(workspace.dam_workspace_id),
                "status": "pending_review",
                "task_version": 1,
            }
        }
        common = {
            "contract_version": "dam-content.v1",
            "correlation_id": uuid4(),
            "workspace_id": workspace.dam_workspace_id,
            "review_task_id": review_task_id,
            "source_submission_id": job.id,
            "snapshot_hash": job.snapshot_hash,
            "review_comment": "ok",
            "reviewer": {"reviewer_id": uuid4()},
            "reviewed_at": datetime.now(timezone.utc),
            "actor": {
                "actor_id": uuid4(),
                "actor_type": "user",
                "origin_domain": "dam",
                "workspace_id": workspace.dam_workspace_id,
                "role_snapshot": "dam_operator",
            },
        }
        service = PublishingService(session)
        applied_job, result = await service.apply_dam_review_callback(
            DamReviewCallbackRequest(
                **common,
                event_id=uuid4(),
                approval_status="approved",
                task_version=2,
            )
        )
        assert result == "applied"
        assert applied_job.approval_status == "confirmed"

        stale_job, result = await service.apply_dam_review_callback(
            DamReviewCallbackRequest(
                **common,
                event_id=uuid4(),
                approval_status="approved",
                task_version=1,
            )
        )
        assert result == "stale"
        assert stale_job.approval_status == "confirmed"

        with pytest.raises(DamContractError, match="REVIEW_TERMINAL_CONFLICT"):
            await service.apply_dam_review_callback(
                DamReviewCallbackRequest(
                    **{
                        **common,
                        "event_id": uuid4(),
                        "approval_status": "rejected",
                        "reject_reason": "no",
                        "review_comment": None,
                        "task_version": 3,
                    }
                )
            )


def _signed_request(body: dict, signer: DamHmacSigner) -> Request:
    raw = json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode()
    headers = signer.sign(
        service_id="dam",
        method="POST",
        path="/api/v1/publish/callback",
        query_items=None,
        body=body,
    )
    headers["Idempotency-Key"] = f"event:{body['event_id']}"
    delivered = False

    async def receive():
        nonlocal delivered
        if delivered:
            return {"type": "http.request", "body": b"", "more_body": False}
        delivered = True
        return {"type": "http.request", "body": raw, "more_body": False}

    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/publish/callback",
            "query_string": b"",
            "headers": [
                (key.lower().encode("latin-1"), value.encode("latin-1"))
                for key, value in headers.items()
            ],
            "scheme": "https",
            "server": ("content.example.test", 443),
            "client": ("127.0.0.1", 1234),
        },
        receive,
    )


def _signed_get_request(
    path: str,
    query_items: list[tuple[str, str]],
    signer: DamHmacSigner,
) -> Request:
    headers = signer.sign(
        service_id="dam",
        method="GET",
        path=path,
        query_items=query_items,
        body=None,
    )
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": path,
            "query_string": urlencode(query_items).encode(),
            "headers": [
                (key.lower().encode("latin-1"), value.encode("latin-1"))
                for key, value in headers.items()
            ],
            "scheme": "https",
            "server": ("content.example.test", 443),
            "client": ("127.0.0.1", 1234),
        }
    )


@pytest.mark.asyncio
async def test_callback_receiver_verifies_hmac_and_replays_safe_receipt(review_db, monkeypatch) -> None:
    _enable_real(monkeypatch)
    monkeypatch.setattr(settings, "DAM_EXPECTED_SERVICE_ID", "dam")
    async with review_db() as session:
        workspace, user, creation = await _seed_bound_submission(session)
        job = await PublishingService(session).create_real_dam_review_job(
            workspace_id=workspace.id,
            creation=creation,
            requested_by_user_id=user.id,
            target_type="script",
        )
        review_task_id = uuid4()
        job.review_status = "delivered"
        job.remote_refs = {
            "dam_review": {
                "review_task_id": str(review_task_id),
                "dam_workspace_id": str(workspace.dam_workspace_id),
                "status": "pending_review",
                "task_version": 1,
            }
        }
        await session.commit()
        body = DamReviewCallbackRequest(
            contract_version="dam-content.v1",
            event_id=uuid4(),
            correlation_id=uuid4(),
            workspace_id=workspace.dam_workspace_id,
            review_task_id=review_task_id,
            source_submission_id=job.id,
            snapshot_hash=job.snapshot_hash,
            approval_status="approved",
            task_version=2,
            review_comment="ok",
            reviewer={"reviewer_id": uuid4()},
            reviewed_at=datetime.now(timezone.utc),
            actor={
                "actor_id": uuid4(),
                "actor_type": "user",
                "origin_domain": "dam",
                "workspace_id": workspace.dam_workspace_id,
                "role_snapshot": "dam_operator",
            },
        ).model_dump(mode="json")
        signer = DamHmacSigner.from_settings()
        first = await receive_publish_callback(
            DamReviewCallbackRequest.model_validate(body),
            _signed_request(body, signer),
            f"event:{body['event_id']}",
            session,
        )
        assert first.data.status == "applied"
        assert first.data.duplicate is False

        replay = await receive_publish_callback(
            DamReviewCallbackRequest.model_validate(body),
            _signed_request(body, signer),
            f"event:{body['event_id']}",
            session,
        )
        assert replay.data.duplicate is True
        assert replay.data.publishing_job_id == job.id


@pytest.mark.asyncio
async def test_c03_c04_service_projection_is_signed_allowlisted_and_workspace_scoped(
    review_db,
    monkeypatch,
) -> None:
    _enable_real(monkeypatch)
    monkeypatch.setattr(settings, "DAM_EXPECTED_SERVICE_ID", "dam")
    async with review_db() as session:
        workspace, user, creation = await _seed_bound_submission(session)
        job = await PublishingService(session).create_real_dam_review_job(
            workspace_id=workspace.id,
            creation=creation,
            requested_by_user_id=user.id,
            target_type="script",
        )
        job.review_status = "delivered"
        job.approval_status = "confirmed"
        job.confirmed_at = datetime.now(timezone.utc)
        await session.flush()
        other_workspace, other_user, other_creation = await _seed_bound_submission(session)
        other_job = await PublishingService(session).create_real_dam_review_job(
            workspace_id=other_workspace.id,
            creation=other_creation,
            requested_by_user_id=other_user.id,
            target_type="script",
        )
        other_job.review_status = "delivered"
        other_job.approval_status = "confirmed"
        other_job.confirmed_at = datetime.now(timezone.utc)
        await session.flush()

        signer = DamHmacSigner.from_settings()
        query_items = [
            ("workspace_id", str(workspace.dam_workspace_id)),
            ("content_type", "script"),
            ("approval_status", "confirmed"),
            ("page", "1"),
            ("page_size", "20"),
        ]
        list_response = await list_publish_jobs(
            _signed_get_request("/api/v1/publish/jobs", query_items, signer),
            {"page": 1, "page_size": 20},
            workspace_id=workspace.dam_workspace_id,
            status_bucket=None,
            q=None,
            source_platform_id=None,
            content_type="script",
            approval_status="confirmed",
            db=session,
        )
        assert list_response.total == 1
        assert [item.publishing_job_id for item in list_response.data] == [job.id]
        assert list_response.data[0].workspace_id == workspace.dam_workspace_id
        assert "remote_refs" not in list_response.data[0].model_dump()

        detail_response = await get_publish_job(
            job.id,
            _signed_get_request(f"/api/v1/publish/jobs/{job.id}", [], signer),
            session,
        )
        assert detail_response.data.publishing_job_id == job.id
        assert detail_response.data.snapshot_hash == job.snapshot_hash
