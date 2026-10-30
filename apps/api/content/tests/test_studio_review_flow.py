"""The three backend gaps behind the studio and review flow."""
from __future__ import annotations

import uuid

from datetime import datetime, timezone

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.application.brandkit_service import BrandKitService
from app.application.creation_service import CreationService
from app.application.image_service import _register_generated_image
from app.exceptions import ConflictError
from app.models.asset import Asset
from app.models.brandkit import BrandKit
from app.models.creation import Creation
from app.models.knowledge_item import KnowledgeItem
from app.models.content_audit_record import ContentAuditRecord
from app.models.offer import Offer
from app.models.publishing_job import PublishingJob
from app.models.user import User
from app.models.workspace import Workspace
from app.models.workspace_domain_grant import WorkspaceDomainGrant
from app.schemas.brandkit import BrandKitCreate
from app.schemas.creation import CreationCreate
from app.schemas.dam_integration import DamUploadTaskConfirmProjection, DamUploadTaskCreateProjection


@pytest.fixture
async def session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as connection:
        for table in (Workspace.__table__, User.__table__, WorkspaceDomainGrant.__table__, Offer.__table__, BrandKit.__table__, Asset.__table__, Creation.__table__, PublishingJob.__table__, ContentAuditRecord.__table__, KnowledgeItem.__table__):
            await connection.run_sync(table.create)
    async with factory() as db:
        yield db
    await engine.dispose()


async def _workspace(db) -> Workspace:
    workspace = Workspace(id=uuid.uuid4(), name="Acme", is_active=True)
    db.add(workspace)
    db.add(WorkspaceDomainGrant(workspace_id=workspace.id, domain="content", enabled=True))
    await db.commit()
    return workspace


async def test_workspace_allows_only_one_brand(session):
    workspace = await _workspace(session)
    service = BrandKitService(session)
    payload = BrandKitCreate(scope_type="workspace", scope_id=workspace.id, status="active")

    first = await service.create(payload)
    await session.commit()

    with pytest.raises(ConflictError):
        await service.create(payload)
    brands = (await session.execute(
        BrandKit.__table__.select().where(BrandKit.scope_id == workspace.id)
    )).fetchall()
    assert [row.id for row in brands] == [first.id]


async def test_products_keep_their_own_brands(session):
    workspace = await _workspace(session)
    offers = [Offer(id=uuid.uuid4(), workspace_id=workspace.id, name=name) for name in ("One", "Two")]
    session.add_all(offers)
    await session.commit()
    service = BrandKitService(session)

    created = [await service.create(BrandKitCreate(scope_type="offer", scope_id=offer.id, status="active")) for offer in offers]
    await session.commit()

    assert len({kit.id for kit in created}) == 2


async def test_completed_image_becomes_a_reviewable_creation(session, tmp_path, monkeypatch):
    workspace = await _workspace(session)
    offer = Offer(id=uuid.uuid4(), workspace_id=workspace.id, name="Widget")
    session.add(offer)
    await session.commit()

    image = tmp_path / "generated.png"
    image.write_bytes(b"png")

    class _Storage:
        def get_absolute_path(self, storage_uri):
            return str(image)

    class _Assets:
        async def _generate_image_thumbnail(self, asset, path):
            return "thumbs/generated.png"

    monkeypatch.setattr("app.application.image_service.AssetService", lambda db, storage: _Assets())
    monkeypatch.setattr("app.application.image_service.AssetRepository", _Repo)

    asset_id = await _register_generated_image(
        session, offer_id=offer.id, job_id=uuid.uuid4(), storage_uri="generated.png",
        storage=_Storage(), title="Widget poster")
    await session.commit()

    creation = (await session.execute(Creation.__table__.select())).fetchone()
    assert creation.content_type == "image"
    assert creation.structured_content["asset_id"] == asset_id
    assert creation.offer_id == offer.id


class _Repo:
    def __init__(self, db):
        self.db = db

    async def create(self, **kwargs):
        asset = Asset(**kwargs)
        self.db.add(asset)
        await self.db.flush()
        return asset


async def test_image_creation_submits_into_a_publishing_job(session, monkeypatch):
    from fastapi import Request

    from app.api.review_list import submit_review_list
    from app.schemas.review_list import ReviewListSubmitRequest

    workspace = await _workspace(session)
    user = User(id=uuid.uuid4(), email="editor@acme.test", hashed_password="x",
                content_role="content_user", workspace_id=workspace.id, is_active=True)
    offer = Offer(id=uuid.uuid4(), workspace_id=workspace.id, name="Widget")
    session.add_all([user, offer])
    await session.commit()
    creation = await CreationService(session).create(CreationCreate(
        offer_id=offer.id, title="Widget poster", content="/uploads/generated.png",
        content_type="image", source_app="image_generation"))
    batch_id = uuid.uuid4()
    creation.review_batch_id = batch_id
    await session.commit()

    # Compat mode confirms the job without a DAM round-trip, so the image
    # reaches the publishing center through the same submit as text content.
    request = Request({"type": "http", "headers": [], "path": "/api/v1/review-lists", "query_string": b""})
    request.state.user_id = str(user.id)
    response = await submit_review_list(
        batch_id,
        ReviewListSubmitRequest(items=[{"creation_id": creation.id, "kol_profile_id": None}]),
        request,
        session,
    )

    jobs = (await session.execute(PublishingJob.__table__.select())).fetchall()
    assert response.created_count == 1
    assert [job.creation_id for job in jobs] == [creation.id]
    assert jobs[0].approval_status == "confirmed"


class _FakeDam:
    """Stands in for the DAM contract client and records what was returned."""

    def __init__(self, fail=False):
        self.fail = fail
        self.created: list = []
        self.confirmed: list = []

    async def create_upload_task(self, *, binding, request, idempotency_key):
        self.created.append((request, idempotency_key))
        return DamUploadTaskCreateProjection(
            task_id=uuid.uuid4(), status="pending", storage_key=f"media/{request.filename}",
            expire_at=None, upload_url="http://store/upload", fields={})

    async def confirm_upload_task(self, *, binding, task_id, idempotency_key):
        if self.fail:
            from app.adapters.dam_contract import DamContractError
            raise DamContractError("STORE_UNAVAILABLE", "store unavailable", 503)
        self.confirmed.append(task_id)
        return DamUploadTaskConfirmProjection(resource_type="media", resource_id=uuid.uuid4())


def _bound_user(workspace):
    now = datetime.now(timezone.utc)
    return User(
        id=uuid.uuid4(), email=f"{uuid.uuid4().hex[:8]}@acme.test", hashed_password="x",
        content_role="content_user", workspace_id=workspace.id, is_active=True,
        dam_actor_id=uuid.uuid4(), dam_binding_enabled=True, dam_binding_verified_at=now,
    )


async def _finished_job(session, workspace, user):
    from app.models.publishing_job import PublishingJob as Job

    offer = Offer(id=uuid.uuid4(), workspace_id=workspace.id, name="Widget")
    session.add(offer)
    await session.flush()
    creation = await CreationService(session).create(CreationCreate(
        offer_id=offer.id, title="Approved copy", content="final text",
        content_type="article", source_app="content_studio"))
    job = Job(workspace_id=workspace.id, creation_id=creation.id, payload_snapshot={},
              review_status="delivered", approval_status="confirmed", dispatch_status="not_requested")
    session.add(job)
    await session.commit()
    return job


async def _return(session, job, user, target):
    from fastapi import Request

    from app.api.publish import return_finished_content, ContentReturnRequest

    request = Request({"type": "http", "headers": [], "path": "/api/v1/publish/jobs/return", "query_string": b""})
    request.state.user_id = str(user.id)
    return await return_finished_content(
        job.id, ContentReturnRequest(publishing_job_id=job.id), request, target, session)


async def test_send_to_asset_library_writes_no_knowledge(session, monkeypatch):
    workspace = await _workspace(session)
    workspace.dam_workspace_id = uuid.uuid4()
    workspace.dam_binding_enabled = True
    workspace.dam_binding_verified_at = datetime.now(timezone.utc)
    user = _bound_user(workspace)
    session.add(user)
    await session.commit()
    job = await _finished_job(session, workspace, user)
    fake = _FakeDam()
    monkeypatch.setattr("app.api.publish.get_dam_contract_client", lambda: fake)

    result = await _return(session, job, user, "asset_library")

    items = (await session.execute(KnowledgeItem.__table__.select())).fetchall()
    assert items == []
    assert result["knowledge_item_id"] is None
    assert len(fake.created) == 1 and len(fake.confirmed) == 1
    assert fake.created[0][0].source_bytes == "final text".encode()


async def test_send_to_knowledge_also_projects_and_rolls_back_together(session, monkeypatch):
    workspace = await _workspace(session)
    workspace.dam_workspace_id = uuid.uuid4()
    workspace.dam_binding_enabled = True
    workspace.dam_binding_verified_at = datetime.now(timezone.utc)
    user = _bound_user(workspace)
    session.add(user)
    await session.commit()
    job = await _finished_job(session, workspace, user)

    ok = _FakeDam()
    monkeypatch.setattr("app.api.publish.get_dam_contract_client", lambda: ok)
    result = await _return(session, job, user, "knowledge")
    stored = (await session.execute(KnowledgeItem.__table__.select())).fetchall()
    assert result["knowledge_item_id"] == str(stored[0].id)
    assert stored[0].source_ref == f"publishing_job:{job.id}"
    assert len(ok.confirmed) == 1

    # A distinct finished item, so the failure is the projection rather than
    # the knowledge title constraint rejecting a repeat of the first one.
    other = await _finished_job(session, workspace, user)
    failing = _FakeDam(fail=True)
    monkeypatch.setattr("app.api.publish.get_dam_contract_client", lambda: failing)
    from fastapi import HTTPException
    with pytest.raises(HTTPException):
        await _return(session, other, user, "knowledge")
    stored = (await session.execute(KnowledgeItem.__table__.select())).fetchall()
    assert len(stored) == 1
