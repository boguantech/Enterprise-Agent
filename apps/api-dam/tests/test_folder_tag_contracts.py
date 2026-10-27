from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from config import settings
from routers.folders import _folder_prefixes, _user_can_access_task, get_folder_download_link, list_folders
from routers.media import batch_download_link
from routers.tag_dimensions import _serialize
from schemas.media import MediaBatchDownloadRequest
from schemas.upload_task import normalize_folder_name, normalize_relative_upload_path


def test_folder_and_relative_path_normalization_rejects_traversal():
    with pytest.raises(ValueError):
        normalize_folder_name("../private")
    with pytest.raises(ValueError):
        normalize_folder_name("nested\\folder")
    with pytest.raises(ValueError):
        normalize_relative_upload_path("/absolute/file.jpg")
    with pytest.raises(ValueError):
        normalize_relative_upload_path("nested/../file.jpg")
    assert normalize_relative_upload_path("nested\\file.jpg") == "nested/file.jpg"


def test_folder_task_access_is_owner_or_admin_only():
    task = SimpleNamespace(requested_by=uuid.uuid4())
    assert _user_can_access_task(task, task.requested_by, "dam_downloader") is True
    assert _user_can_access_task(task, uuid.uuid4(), "dam_admin") is True
    assert _user_can_access_task(task, uuid.uuid4(), "dam_downloader") is False


@pytest.mark.asyncio
async def test_folder_list_aggregates_workspace_rows_and_paginates():
    workspace_id = uuid.uuid4()

    class Result:
        def all(self):
            return [("z-folder", "file.jpg", 20), ("a-folder", "file.jpg", 5), ("z-folder", "file-2.jpg", 10)]

    class DB:
        async def execute(self, _statement):
            return Result()

    response = await list_folders(workspace_id, DB(), prefix="", page=2, page_size=1)
    assert response["total"] == 2
    assert response["data"] == [{"name": "z-folder", "total_files": 2, "total_size": 30}]


def test_folder_prefixes_project_nested_relative_paths():
    assert _folder_prefixes("root", "nested/deeper/file.jpg") == ["root", "root/nested", "root/nested/deeper"]


@pytest.mark.asyncio
async def test_folder_download_fails_closed_without_oss_before_creating_task(monkeypatch):
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "local")

    class DB:
        async def execute(self, _statement):
            raise AssertionError("local storage must not query or create a download task")

    request = SimpleNamespace(state=SimpleNamespace(actor_id=uuid.uuid4(), actor_role="dam_downloader"))
    with pytest.raises(HTTPException) as exc:
        await get_folder_download_link(uuid.uuid4(), request, DB(), "photos", "content")
    assert exc.value.status_code == 503
    assert exc.value.detail == "STORAGE_PROVIDER_UNAVAILABLE"


@pytest.mark.asyncio
async def test_batch_download_fails_closed_without_oss_and_does_not_return_url(monkeypatch):
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "local")
    media_ids = [uuid.uuid4(), uuid.uuid4()]

    class Result:
        def all(self):
            return [(media_ids[0], "available"), (media_ids[1], "available")]

    class DB:
        async def execute(self, _statement):
            return Result()

    with pytest.raises(HTTPException) as exc:
        await batch_download_link(uuid.uuid4(), MediaBatchDownloadRequest(media_ids=media_ids), DB())
    assert exc.value.status_code == 503
    assert exc.value.detail == "STORAGE_PROVIDER_UNAVAILABLE"


def test_tag_dimension_projection_is_workspace_safe_and_contains_sorted_options():
    dimension = SimpleNamespace(
        id=uuid.uuid4(), workspace_id=uuid.uuid4(), name="地域", is_system=False,
        ai_prompt="", order=0,
        options=[
            SimpleNamespace(id=uuid.uuid4(), dimension_id=uuid.uuid4(), value="B", ai_style_prompt="", order=2),
            SimpleNamespace(id=uuid.uuid4(), dimension_id=uuid.uuid4(), value="A", ai_style_prompt="", order=1),
        ],
    )
    projection = _serialize(dimension)
    assert projection["workspace_id"] == dimension.workspace_id
    assert [item["value"] for item in projection["options"]] == ["A", "B"]


@pytest.mark.asyncio
async def test_any_folder_size_creates_an_async_archive_task(monkeypatch):
    """Size no longer selects the code path: small folders get a real task.

    The old logic only enqueued when ``total_size > 2GB`` and answered
    ``503 FOLDER_DOWNLOAD_PROVIDER_UNAVAILABLE`` otherwise (no synchronous ZIP
    provider exists). Both sizes now take the worker-backed async path.
    """
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "s3")
    workspace_id = uuid.uuid4()
    actor_id = uuid.uuid4()
    seen: dict[str, object] = {}

    class DB:
        def add(self, task):
            seen["task"] = task

        async def commit(self):
            seen["committed"] = True

        async def refresh(self, task):
            task.id = uuid.uuid4()

        async def execute(self, _statement):
            class Result:
                def one(self):
                    return (2, 1_048_576)  # 1 MiB: far below the old 2 GiB threshold

            return Result()

    request = SimpleNamespace(state=SimpleNamespace(actor_id=actor_id, actor_role="dam_downloader"))
    response = await get_folder_download_link(workspace_id, request, DB(), "small-folder", "content")

    task = seen["task"]
    assert task.folder_name == "small-folder"
    assert task.status == "pending"
    assert task.total_files == 2
    assert task.total_size == 1_048_576
    assert seen["committed"] is True
    assert response["data"]["mode"] == "async"
    assert response["data"]["task_id"] == task.id
    assert response["data"]["status"] == "pending"
    assert response["meta"]["contract_version"] == "dam-content.v1"


def test_folder_archive_routes_are_covered_by_the_openapi_surface():
    """Both D-05.folders-* routes are mounted with signed-actor authorization."""
    from main import app

    paths = app.openapi()["paths"]
    for path in (
        "/api/v1/dam/{workspace_id}/media/folders/download-link",
        "/api/v1/dam/{workspace_id}/media/folders/download-tasks/{task_id}",
    ):
        operation = paths[path]["get"]
        parameters = {parameter["name"] for parameter in operation["parameters"]}
        assert "actor_id" in parameters
        assert "workspace_id" in parameters
