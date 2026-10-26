from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from starlette.requests import Request
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.ext.compiler import compiles

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"

from app.adapters.dam_contract import DamContractError, DamHmacSigner
from app.api.dam_integrations import receive_dam_lifecycle_event
from app.application.asset_service import AssetService, execute_dam_media_reconcile_task
from app.config import settings
from app.models.account_quota_policy import AccountQuotaPolicy
from app.models.asset import Asset
from app.models.asset_slice import AssetSlice
from app.models.inbound_dam_receipt import InboundDamReceipt
from app.models.task_run import TaskRun
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.dam_integration import (
    DamLifecycleEventRequest,
    DamMediaProjection,
    DamShortLivedAccess,
    DamSourceTag,
)


@compiles(JSONB, "sqlite")
def _compile_jsonb_as_json(_type, _compiler, **_kwargs):
    return "JSON"


@pytest.fixture
async def media_db():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as connection:
        for table in (
            Workspace.__table__,
            AccountQuotaPolicy.__table__,
            User.__table__,
            Asset.__table__,
            AssetSlice.__table__,
            InboundDamReceipt.__table__,
        ):
            await connection.run_sync(table.create)
    try:
        yield session_factory
    finally:
        await engine.dispose()


def _enable_real(monkeypatch):
    monkeypatch.setattr(settings, "DAM_INTEGRATION_MODE", "real")
    monkeypatch.setattr(settings, "DAM_API_BASE", "https://dam.example.test")
    monkeypatch.setattr(settings, "DAM_HMAC_CURRENT_KEY_ID", "current")
    monkeypatch.setattr(settings, "DAM_HMAC_CURRENT_SECRET", "current-secret")
    monkeypatch.setattr(settings, "DAM_HMAC_PREVIOUS_KEY_ID", "previous")
    monkeypatch.setattr(settings, "DAM_HMAC_PREVIOUS_SECRET", "previous-secret")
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


async def _seed_binding(session):
    now = datetime.now(timezone.utc)
    workspace = Workspace(
        name="Workspace",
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
    session.add(user)
    await session.flush()
    return workspace, user


def _media(workspace_id, *, media_id=None, version=1, availability="available"):
    now = datetime.now(timezone.utc)
    return DamMediaProjection(
        id=media_id or uuid4(),
        workspace_id=workspace_id,
        title="Remote image",
        original_filename="remote.png",
        file_type="image",
        mime_type="image/png",
        file_size=100,
        checksum="sha256:abc",
        etag=f"etag-{version}",
        resource_version=version,
        availability=availability,
        tags=[
            DamSourceTag(
                id=uuid4(),
                value="people",
                dimension_id=uuid4(),
                dimension_name="subject",
                source="manual",
            )
        ],
        custom_tags=["campaign"],
        script_submission_ids=[],
        created_at=now,
        updated_at=now,
    )


def _signed_event_request(body: dict, signer: DamHmacSigner) -> Request:
    raw = json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode()
    headers = signer.sign(
        service_id="dam",
        method="POST",
        path="/api/v1/integrations/dam/events",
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
            "path": "/api/v1/integrations/dam/events",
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


@pytest.mark.asyncio
async def test_reference_is_soft_idempotent_and_does_not_overwrite_user_tags(media_db, monkeypatch):
    _enable_real(monkeypatch)
    async with media_db() as session:
        workspace, user = await _seed_binding(session)
        projection = _media(workspace.dam_workspace_id)

        class StubClient:
            async def get_media(self, **_kwargs):
                return projection

        monkeypatch.setattr(
            "app.application.asset_service.get_dam_contract_client",
            lambda: StubClient(),
        )
        service = AssetService(session, storage=None)
        first = await service.reference_dam_media(
            local_user_id=user.id,
            local_workspace_id=workspace.id,
            media_id=projection.id,
        )
        assert first.storage_uri is None
        assert first.preview_uri is None
        # Content tags DAM references with its own pipeline: the DAM tag
        # snapshot is never mirrored into the Content tag fact.
        assert first.tags_json is None
        assert first.parse_status == "pending"

        first.tags_json = {"user": ["edited"]}
        projection = _media(
            workspace.dam_workspace_id,
            media_id=projection.id,
            version=2,
        )
        second = await service.reference_dam_media(
            local_user_id=user.id,
            local_workspace_id=workspace.id,
            media_id=projection.id,
        )
        assert second.id == first.id
        assert second.tags_json == {"user": ["edited"]}
        assert second.metadata_json["source"]["resource_version"] == 2


@pytest.mark.asyncio
async def test_reference_rejects_cross_workspace_and_unavailable(media_db, monkeypatch):
    _enable_real(monkeypatch)
    async with media_db() as session:
        workspace, user = await _seed_binding(session)
        projection = _media(uuid4())

        class StubClient:
            async def get_media(self, **_kwargs):
                return projection

        monkeypatch.setattr(
            "app.application.asset_service.get_dam_contract_client",
            lambda: StubClient(),
        )
        with pytest.raises(DamContractError, match="WORKSPACE_MISMATCH"):
            await AssetService(session, storage=None).reference_dam_media(
                local_user_id=user.id,
                local_workspace_id=workspace.id,
                media_id=projection.id,
            )

        projection = _media(workspace.dam_workspace_id, availability="deleted")
        with pytest.raises(DamContractError, match="SOURCE_UNAVAILABLE"):
            await AssetService(session, storage=None).reference_dam_media(
                local_user_id=user.id,
                local_workspace_id=workspace.id,
                media_id=projection.id,
            )


@pytest.mark.asyncio
@pytest.mark.parametrize('representation', ['original', 'thumbnail'])
async def test_short_access_is_validated_and_never_persisted(media_db, monkeypatch, representation):
    _enable_real(monkeypatch)
    async with media_db() as session:
        workspace, user = await _seed_binding(session)
        projection = _media(workspace.dam_workspace_id)
        access = DamShortLivedAccess(
            resource_id=projection.id,
            resource_version=projection.resource_version,
            url="https://objects.example.test/signed",
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=1),
            content_disposition="inline",
            mime_type="image/png",
        )

        from unittest.mock import AsyncMock, ANY
        from types import SimpleNamespace
        client = SimpleNamespace(get_media=AsyncMock(return_value=projection),
            get_media_download=AsyncMock(return_value=access), get_media_preview=AsyncMock(return_value=access))
        monkeypatch.setattr("app.application.asset_service.get_dam_contract_client", lambda: client)
        service = AssetService(session, storage=None)
        asset = await service.reference_dam_media(
            local_user_id=user.id,
            local_workspace_id=workspace.id,
            media_id=projection.id,
        )
        returned = await service.get_dam_media_access(asset, local_user_id=user.id, representation=representation)
        assert returned.url == access.url
        assert "signed" not in str(asset.metadata_json)
        chosen = client.get_media_download if representation == 'original' else client.get_media_preview
        chosen.assert_awaited_once_with(binding=ANY, media_id=projection.id, audience='service')
        other = client.get_media_preview if representation == 'original' else client.get_media_download
        other.assert_not_awaited()


@pytest.mark.asyncio
async def test_lifecycle_is_monotonic_and_deleted_is_terminal(media_db, monkeypatch):
    _enable_real(monkeypatch)
    async with media_db() as session:
        workspace, user = await _seed_binding(session)
        projection = _media(workspace.dam_workspace_id)

        class StubClient:
            async def get_media(self, **_kwargs):
                return projection

        monkeypatch.setattr(
            "app.application.asset_service.get_dam_contract_client",
            lambda: StubClient(),
        )
        service = AssetService(session, storage=None)
        asset = await service.reference_dam_media(
            local_user_id=user.id,
            local_workspace_id=workspace.id,
            media_id=projection.id,
        )
        _, result = await service.apply_dam_media_lifecycle(
            local_workspace_id=workspace.id,
            media_id=projection.id,
            resource_version=2,
            data={"availability": "deleted", "occurred_at": datetime.now(timezone.utc).isoformat()},
        )
        assert result == "applied"
        assert asset.metadata_json["source"]["source_deleted"] is True
        _, result = await service.apply_dam_media_lifecycle(
            local_workspace_id=workspace.id,
            media_id=projection.id,
            resource_version=1,
            data={"availability": "available"},
        )
        assert result == "stale"
        with pytest.raises(DamContractError, match="SOURCE_TERMINAL_CONFLICT"):
            await service.apply_dam_media_lifecycle(
                local_workspace_id=workspace.id,
                media_id=projection.id,
                resource_version=3,
                data={"availability": "available"},
            )


@pytest.mark.asyncio
async def test_c02_receiver_verifies_hmac_and_replays_safe_receipt(media_db, monkeypatch):
    _enable_real(monkeypatch)
    monkeypatch.setattr(settings, "DAM_EXPECTED_SERVICE_ID", "dam")
    async with media_db() as session:
        workspace, user = await _seed_binding(session)
        projection = _media(workspace.dam_workspace_id)

        class StubClient:
            async def get_media(self, **_kwargs):
                return projection

        monkeypatch.setattr(
            "app.application.asset_service.get_dam_contract_client",
            lambda: StubClient(),
        )
        asset = await AssetService(session, storage=None).reference_dam_media(
            local_user_id=user.id,
            local_workspace_id=workspace.id,
            media_id=projection.id,
        )
        await session.commit()
        event = DamLifecycleEventRequest(
            contract_version="dam-content.v1",
            event_id=uuid4(),
            correlation_id=uuid4(),
            event_type="media.deleted",
            workspace_id=workspace.dam_workspace_id,
            aggregate_type="media_file",
            aggregate_id=projection.id,
            resource_version=2,
            occurred_at=datetime.now(timezone.utc),
            data={"availability": "deleted", "reason_code": "removed"},
            actor={
                "actor_id": uuid4(),
                "actor_type": "service",
                "origin_domain": "dam",
                "workspace_id": workspace.dam_workspace_id,
                "role_snapshot": "lifecycle_publisher",
            },
        )
        body = event.model_dump(mode="json")
        signer = DamHmacSigner.from_settings()
        first = await receive_dam_lifecycle_event(
            event,
            _signed_event_request(body, signer),
            f"event:{event.event_id}",
            session,
        )
        replay = await receive_dam_lifecycle_event(
            event,
            _signed_event_request(body, signer),
            f"event:{event.event_id}",
            session,
        )

        assert first.data.status == "applied"
        assert first.data.duplicate is False
        assert replay.data.duplicate is True
        assert asset.metadata_json["source"]["source_deleted"] is True


@pytest.mark.asyncio
async def test_reconciliation_paginates_and_refreshes_only_existing_soft_refs(media_db, monkeypatch):
    _enable_real(monkeypatch)
    async with media_db() as session:
        workspace, user = await _seed_binding(session)
        first = _media(workspace.dam_workspace_id)
        second = _media(workspace.dam_workspace_id)

        class InitialClient:
            async def get_media(self, **_kwargs):
                return first

        monkeypatch.setattr(
            "app.application.asset_service.get_dam_contract_client",
            lambda: InitialClient(),
        )
        asset = await AssetService(session, storage=None).reference_dam_media(
            local_user_id=user.id,
            local_workspace_id=workspace.id,
            media_id=first.id,
        )
        refreshed = _media(
            workspace.dam_workspace_id,
            media_id=first.id,
            version=2,
        )
        pages: list[int] = []

        class ReconcileClient:
            async def list_media(self, *, query, **_kwargs):
                pages.append(query["page"])
                item = first if query["page"] == 1 else second
                return SimpleNamespace(data=[item], total=2)

            async def get_media(self, *, media_id, **_kwargs):
                assert media_id == first.id
                return refreshed

        monkeypatch.setattr(
            "app.application.asset_service.get_dam_contract_client",
            lambda: ReconcileClient(),
        )
        task = TaskRun(
            task_type="dam.media.reconcile",
            entity_type="workspace",
            entity_id=workspace.id,
            params={
                "contract_version": "dam-content.v1",
                "local_user_id": str(user.id),
                "local_workspace_id": str(workspace.id),
                "observed_dam_actor_id": str(user.dam_actor_id),
                "observed_dam_workspace_id": str(workspace.dam_workspace_id),
                "page_size": 1,
            },
            status="running",
            max_attempts=1,
        )
        await execute_dam_media_reconcile_task(session, task)

        assert pages == [1, 2]
        assert asset.metadata_json["source"]["resource_version"] == 2
        assert await AssetService(session, storage=None)._find_dam_asset(workspace.id, second.id) is None


@pytest.mark.asyncio
async def test_dam_reference_parse_preserves_the_source_provenance_block(media_db, monkeypatch):
    """Extracted metadata must not replace the DAM source identity.

    `run_parse` writes ``metadata_json``. For a DAM reference that document also
    carries the source provenance (identity/version/availability) that
    short-lived access and lifecycle reconciliation read, so a parse must merge
    the extracted fields into it instead of overwriting the whole document.
    """
    _enable_real(monkeypatch)
    async with media_db() as session:
        workspace, user = await _seed_binding(session)
        projection = _media(workspace.dam_workspace_id)

        class StubClient:
            async def get_media(self, **_kwargs):
                return projection

            async def get_media_download(self, **_kwargs):
                return DamShortLivedAccess(
                    resource_id=projection.id,
                    resource_version=projection.resource_version,
                    url="https://objects.example/media",
                    expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
                    content_disposition="inline",
                    mime_type="image/jpeg",
                )

        monkeypatch.setattr(
            "app.application.asset_service.get_dam_contract_client",
            lambda: StubClient(),
        )
        async def _fake_stream(_url, dest):
            with open(dest, "wb") as handle:
                handle.write(b"probe")

        monkeypatch.setattr("app.application.asset_service._stream_source_to_file", _fake_stream)

        service = AssetService(session, storage=None)
        asset = await service.reference_dam_media(
            local_user_id=user.id,
            local_workspace_id=workspace.id,
            media_id=projection.id,
        )
        await session.commit()
        source_before = dict(asset.metadata_json["source"])

        extractor = SimpleNamespace(extract=AsyncMock(return_value={"width": 10}))
        parser = SimpleNamespace(parse=AsyncMock(return_value=[]))
        service._generate_image_thumbnail = AsyncMock(return_value=None)
        service._auto_tag = AsyncMock(return_value=None)
        service.job_repo.latest_by_asset = AsyncMock(
            return_value=SimpleNamespace(
                status="pending", started_at=None, finished_at=None, error_msg=None
            )
        )

        await service.run_parse(
            asset.id, extractor, parser, local_user_id=user.id
        )

        refreshed = await session.get(Asset, asset.id)
        source_after = refreshed.metadata_json["source"]
        assert source_after["availability"] == source_before["availability"] == "available"
        assert source_after["resource_version"] == source_before["resource_version"]
        assert refreshed.metadata_json["width"] == 10
        assert refreshed.parse_status == "done"
