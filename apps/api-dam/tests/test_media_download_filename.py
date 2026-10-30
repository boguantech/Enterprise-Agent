"""Download route + storage contract tests with explicit DB/S3 stubs."""
from __future__ import annotations

import uuid
from types import SimpleNamespace
from urllib.parse import quote

import pytest

from config import settings
from integrations import oss_client
from routers.media import download_media, preview_media


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("original_filename", "title", "expected"),
    [
        ("manual-oat-upload.png", "manual-oat-upload", "manual-oat-upload.png"),
        ("manual-oat-demo.mp4", "manual-oat-demo", "manual-oat-demo.mp4"),
        ("手册验收·工位早餐.png", "重命名后的素材", "手册验收·工位早餐.png"),
        ("", "legacy-image.png", "legacy-image.png"),
        ("", "", "file"),
    ],
)
@pytest.mark.parametrize("audience", ["browser", "service"])
async def test_media_download_preserves_original_filename(
    monkeypatch, original_filename, title, expected, audience,
):
    media = SimpleNamespace(
        id=uuid.uuid4(), workspace_id=uuid.uuid4(), title=title,
        original_filename=original_filename, availability="available",
        storage_key="stub/manual-object", resource_version=1,
        mime_type="application/octet-stream",
    )
    observed = {}

    class StubDB:
        async def execute(self, statement):
            return SimpleNamespace(scalar_one_or_none=lambda: media)

    class StubS3:
        def generate_presigned_url(self, operation, *, Params, ExpiresIn):
            observed.update(operation=operation, params=Params, expires=ExpiresIn)
            return "https://storage.stub.invalid/download"

    def stub_client(*, public):
        observed["public"] = public
        return StubS3()

    monkeypatch.setattr(oss_client, "_enabled", lambda: True)
    monkeypatch.setattr(oss_client, "_bucket_name", lambda: "stub-bucket")
    monkeypatch.setattr(oss_client, "_client", stub_client)

    response = await download_media(media.workspace_id, media.id, StubDB(), audience)

    encoded = quote(expected, safe="")
    assert observed["params"]["ResponseContentDisposition"] == (
        f'attachment; filename="{encoded}"; filename*=UTF-8\'\'{encoded}'
    )
    assert observed["operation"] == "get_object"
    assert observed["params"]["Key"] == media.storage_key
    assert observed["public"] == (audience == "browser")
    assert observed["expires"] == min(settings.MEDIA_DOWNLOAD_EXPIRE_SECONDS, 3600)
    assert response["data"]["url"] == "https://storage.stub.invalid/download"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("representation", "expected_key", "expected_mime"),
    [
        ("thumbnail", "stub/thumb.jpg", "image/jpeg"),
        ("original", "stub/original.png", "image/png"),
    ],
)
async def test_media_preview_selects_thumbnail_or_original(monkeypatch, representation, expected_key, expected_mime):
    media = SimpleNamespace(
        id=uuid.uuid4(), workspace_id=uuid.uuid4(), availability="available", file_type="image",
        thumbnail_key="stub/thumb.jpg", storage_key="stub/original.png", mime_type="image/png",
        resource_version=3,
    )
    observed = {}

    class StubDB:
        async def execute(self, statement):
            return SimpleNamespace(scalar_one_or_none=lambda: media)

    def stub_preview(storage_key, *, public):
        observed["key"] = storage_key
        observed["public"] = public
        return "https://storage.stub.invalid/preview"

    monkeypatch.setattr("routers.media.get_preview_url", stub_preview)
    response = await preview_media(media.workspace_id, media.id, StubDB(), "browser", representation)

    assert observed == {"key": expected_key, "public": True}
    assert response["data"]["mime_type"] == expected_mime
