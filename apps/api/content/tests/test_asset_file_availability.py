from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.adapters.storage import LocalStorageAdapter
from app.api import assets as assets_api
from app.application import image_service
from app.application.asset_service import AssetService
from app.models.asset import Asset


def _image_asset(*, storage_uri: str, preview_uri: str | None) -> Asset:
    now = datetime.now(timezone.utc)
    return Asset(
        id=uuid.uuid4(),
        scope_type="offer",
        scope_id=uuid.uuid4(),
        asset_type="image",
        file_name="acceptance-availability.png",
        title="acceptance-availability",
        mime_type="image/png",
        storage_uri=storage_uri,
        preview_uri=preview_uri,
        metadata_json={"source": "acceptance"},
        parse_status="done",
        status="ready",
        language="zh-CN",
        tags_json=None,
        source_domain=None,
        source_resource_id=None,
        created_at=now,
        updated_at=now,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("original_exists", "preview_exists", "expected_availability", "expected_preview", "served"),
    [
        (True, True, "available", "available", "preview"),
        (True, False, "available", "unavailable", None),
        (False, True, "unavailable", "available", "preview"),
        (False, False, "unavailable", "unavailable", None),
    ],
)
async def test_asset_projection_and_thumbnail_cover_all_file_states(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    original_exists: bool,
    preview_exists: bool,
    expected_availability: str,
    expected_preview: str,
    served: str | None,
) -> None:
    storage = LocalStorageAdapter(str(tmp_path))
    original_uri = "original.png"
    preview_uri = "preview.jpg"
    if original_exists:
        Path(storage.get_absolute_path(original_uri)).write_bytes(b"original")
    if preview_exists:
        Path(storage.get_absolute_path(preview_uri)).write_bytes(b"preview")
    asset = _image_asset(storage_uri=original_uri, preview_uri=preview_uri)
    service = AssetService(SimpleNamespace(), storage)

    projected = service.project_asset(asset)

    assert projected.availability == expected_availability
    assert projected.preview_availability == expected_preview

    monkeypatch.setattr(assets_api, "get_storage", lambda: storage)
    monkeypatch.setattr(assets_api, "ensure_asset_access", AsyncMock())
    monkeypatch.setattr(AssetService, "get", AsyncMock(return_value=asset))
    request = SimpleNamespace(state=SimpleNamespace(user_id=uuid.uuid4()), cookies={})
    if served is None:
        with pytest.raises(HTTPException) as caught:
            await assets_api.get_thumbnail(asset.id, request, SimpleNamespace())
        assert caught.value.status_code == 404
    else:
        response = await assets_api.get_thumbnail(asset.id, request, SimpleNamespace())
        expected_path = preview_uri if served == "preview" else original_uri
        assert Path(response.path) == Path(storage.get_absolute_path(expected_path))
    if original_exists and preview_exists:
        from PIL import Image
        generated_uri = 'generated.png'
        generated_path = Path(storage.get_absolute_path(generated_uri))
        with Image.new('RGB', (2048, 1024), 'navy') as generated:
            generated.save(generated_path)
        original_size = generated_path.stat().st_size
        persisted = AsyncMock(return_value=asset)
        monkeypatch.setattr(image_service.AssetRepository, 'create', persisted)
        await image_service._persist_generated_asset(SimpleNamespace(), offer_id=asset.scope_id,
            job_id=uuid.uuid4(), storage_uri=generated_uri, storage=storage)
        values = persisted.call_args.kwargs
        assert values['preview_uri'] != generated_uri
        assert 'file_hash' not in values
        with Image.open(storage.get_absolute_path(values['preview_uri'])) as preview:
            assert max(preview.size) == 512
        assert generated_path.stat().st_size == original_size


@pytest.mark.asyncio
async def test_image_job_delete_preserves_asset_owned_bytes(monkeypatch: pytest.MonkeyPatch) -> None:
    job_id = uuid.uuid4()
    storage_uri = f"generated_images/{job_id}.png"
    job = SimpleNamespace(id=job_id, image_url=f"/uploads/{storage_uri}")
    session = SimpleNamespace(
        get=AsyncMock(return_value=job),
        scalar=AsyncMock(return_value=uuid.uuid4()),
        execute=AsyncMock(),
        delete=AsyncMock(),
        commit=AsyncMock(),
    )
    delete_file = AsyncMock()
    monkeypatch.setattr(LocalStorageAdapter, "delete_file", delete_file)

    await image_service.delete_image_job(session, job_id)

    delete_file.assert_not_awaited()
    session.delete.assert_awaited_once_with(job)
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_image_job_delete_cleans_job_owned_bytes(monkeypatch: pytest.MonkeyPatch) -> None:
    job_id = uuid.uuid4()
    storage_uri = f"generated_images/{job_id}.png"
    job = SimpleNamespace(id=job_id, image_url=f"/uploads/{storage_uri}")
    session = SimpleNamespace(
        get=AsyncMock(return_value=job),
        scalar=AsyncMock(return_value=None),
        execute=AsyncMock(),
        delete=AsyncMock(),
        commit=AsyncMock(),
    )
    delete_file = AsyncMock()
    monkeypatch.setattr(LocalStorageAdapter, "delete_file", delete_file)

    await image_service.delete_image_job(session, job_id)

    delete_file.assert_awaited_once_with(storage_uri)
