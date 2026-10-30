from __future__ import annotations

import base64
import json
import inspect
from types import SimpleNamespace

import httpx
import pytest

from app.adapters.image.base import GenerateImageRequest, GenerateWithReferencesRequest
from app.adapters.image.async_image import AsyncImageProvider
from app.adapters.image.factory import get_image_provider
from app.exceptions import AppError
from app.application import image_service
from app.application.image_service import _capture_provider_task, _to_response


PNG = b"\x89PNG\r\n\x1a\nprovider.test-test"


def test_factory_selects_injected_async_adapter_with_model_override() -> None:
    provider = get_image_provider(
        "async_image",
        {"api_key": "runtime-only-test-key", "base_url": "https://provider.test"},
        model="deployment-image-model",
    )
    assert isinstance(provider, AsyncImageProvider)
    assert provider.model == "deployment-image-model"
    assert provider.request_timeout_seconds == 20.0


def test_provider_task_reference_stays_server_side_and_dto_is_redacted() -> None:
    provider = SimpleNamespace(last_task_id="server-task-only")
    job = SimpleNamespace(
        id="job-1",
        mode="poster",
        creation_id=None,
        offer_id=None,
        brandkit_id=None,
        template_id=None,
        provider="async_image",
        provider_config_id=None,
        provider_task_id=None,
        status="failed",
        params={
            "retryable": True,
            "provider_task_id": "must-not-leak",
            "raw_response": {"private": True},
            "credential_hint": "must-not-leak",
        },
        image_url=None,
        preview_url=None,
        progress=None,
        error_message="failed",
        started_at=None,
        finished_at=None,
        created_at=None,
        updated_at=None,
    )
    _capture_provider_task(job, provider)
    response = _to_response(job)

    assert job.provider_task_id == "server-task-only"
    assert response.params == {"retryable": True}
    assert "provider_task_id" not in type(response).model_fields


def test_all_image_flows_reuse_generated_asset_persistence() -> None:
    source = inspect.getsource(image_service)
    # Every completion goes through the one registration, which both stores
    # the Asset and opens the Creation the review center reads.
    assert source.count("await _register_generated_image(") == 4
    assert source.count("await _persist_generated_asset(") == 1
    assert "generated_asset_id" in source


def provider_for(status_payloads, *, max_polls=4, use_url=False, submit_path=None, base_url="https://provider.test/v1"):
    statuses = list(status_payloads)
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.method == "POST":
            return httpx.Response(200, json={"task_id": "task-safe-1", "status": "submitted"})
        if request.url.path == "/result.png":
            return httpx.Response(200, content=PNG, headers={"content-type": "image/png"})
        payload = statuses.pop(0) if statuses else {"status": "running"}
        if payload.get("status") == "completed":
            payload = dict(payload)
            if use_url:
                payload.setdefault("data", [{"url": "https://provider.test/result.png"}])
            else:
                payload.setdefault("data", [{"b64_json": base64.b64encode(PNG).decode()}])
        return httpx.Response(200, json=payload)

    async def no_sleep(_seconds: float) -> None:
        return None

    kwargs = {}
    if submit_path is not None:
        kwargs["submit_path"] = submit_path
    provider = AsyncImageProvider(
        api_key="runtime-only-test-key",
        base_url=base_url,
        model="test-image-model",
        max_polls=max_polls,
        poll_interval_seconds=0,
        transport=httpx.MockTransport(handler),
        sleep=no_sleep,
        **kwargs,
    )
    return provider, requests


@pytest.mark.asyncio
@pytest.mark.parametrize("non_terminal", ["submitted", "running"])
async def test_submitted_and_running_states_poll_to_completed(non_terminal: str) -> None:
    provider, requests = provider_for([{"status": non_terminal}, {"status": "completed"}])
    result = await provider.generate_image(GenerateImageRequest(prompt="safe prompt"))

    submitted = json.loads(requests[0].content)
    assert requests[0].url.path == "/v1/images/generations"
    assert requests[1].url.path == "/v1/tasks/task-safe-1"
    assert submitted["async"] is True
    assert submitted["model"] == "test-image-model"
    assert result.image_bytes == PNG
    assert provider.last_task_id == "task-safe-1"


@pytest.mark.asyncio
async def test_submit_path_is_configurable_not_baked_in() -> None:
    """A deployment whose vendor lives elsewhere must not need a code change."""
    provider, requests = provider_for(
        [{"status": "completed"}],
        submit_path="/gateway/v2/render",
        base_url="https://provider.test",
    )
    await provider.generate_image(GenerateImageRequest(prompt="safe prompt"))
    assert requests[0].url.path == "/gateway/v2/render"


def test_base_url_keeps_its_path_prefix() -> None:
    """``_normalize_site_base`` no longer deletes a real ``/v1`` prefix."""
    provider = AsyncImageProvider(
        api_key="runtime-only-test-key",
        base_url="https://provider.test/v1",
    )
    assert provider.site_base_url == "https://provider.test/v1"
    assert provider._endpoint("/v1/tasks/x") == "https://provider.test/v1/tasks/x"
    assert provider._endpoint("tasks/x") == "https://provider.test/v1/tasks/x"


def test_default_config_supply_is_not_vendor_baked() -> None:
    """The submit/task paths come from settings, so env alone retargets them."""
    from app.config import settings

    assert settings.IMAGE_SUBMIT_PATH == "/v1/images/generations"
    assert settings.IMAGE_TASK_PATH_TEMPLATE == "/v1/tasks/{task_id}"


@pytest.mark.asyncio
async def test_async_submit_response_with_data_list_is_not_read_as_completed() -> None:
    """The real async vendor answers ``{"code":200,"data":[{"status":"submitted",…}]}``.

    A non-empty ``data`` list must not short-circuit the poll loop: doing so
    reported completion immediately and then failed to find any image.
    """
    polls = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return httpx.Response(
                200,
                json={"code": 200, "data": [{"status": "submitted", "task_id": "task-list-1"}]},
            )
        if request.url.path == "/result.png":
            return httpx.Response(200, content=PNG, headers={"content-type": "image/png"})
        polls["count"] += 1
        if polls["count"] == 1:
            return httpx.Response(
                200,
                json={"code": 200, "data": [{"id": "task-list-1", "status": "submitted", "progress": 0}]},
            )
        return httpx.Response(
            200,
            json={
                "code": 200,
                "data": [
                    {
                        "id": "task-list-1",
                        "status": "completed",
                        "progress": 100,
                        "result": {"images": [{"url": ["https://provider.test/result.png"]}]},
                    }
                ],
            },
        )

    async def no_sleep(_seconds: float) -> None:
        return None

    provider = AsyncImageProvider(
        api_key="runtime-only-test-key",
        base_url="https://provider.test",
        model="test-image-model",
        max_polls=5,
        poll_interval_seconds=0,
        transport=httpx.MockTransport(handler),
        sleep=no_sleep,
    )
    result = await provider.generate_image(GenerateImageRequest(prompt="safe prompt"))

    assert polls["count"] == 2
    assert provider.last_task_id == "task-list-1"
    assert result.image_bytes == PNG


@pytest.mark.asyncio
async def test_nested_result_images_url_list_is_unwrapped() -> None:
    """Completion shape: ``data[0].result.images[0].url`` is a LIST of URLs."""
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return httpx.Response(
                200, json={"code": 200, "data": [{"status": "submitted", "task_id": "task-nested-1"}]}
            )
        if request.url.path == "/result.png":
            return httpx.Response(200, content=PNG, headers={"content-type": "image/png"})
        return httpx.Response(
            200,
            json={
                "code": 200,
                "data": [
                    {
                        "id": "task-nested-1",
                        "status": "completed",
                        "actual_time": 36,
                        "result": {"images": [{"url": ["https://provider.test/result.png"]}]},
                    }
                ],
            },
        )

    async def no_sleep(_seconds: float) -> None:
        return None

    provider = AsyncImageProvider(
        api_key="runtime-only-test-key",
        base_url="https://provider.test",
        model="test-image-model",
        max_polls=3,
        poll_interval_seconds=0,
        transport=httpx.MockTransport(handler),
        sleep=no_sleep,
    )
    result = await provider.generate_image(GenerateImageRequest(prompt="safe prompt"))
    assert result.image_bytes == PNG


@pytest.mark.asyncio
async def test_slow_in_progress_task_completes_with_extended_poll_budget() -> None:
    provider, _ = provider_for([{"status": "in_progress"}] * 31 + [{"data": [{"b64_json": base64.b64encode(PNG).decode()}]}], max_polls=40)

    result = await provider.generate_image(GenerateImageRequest(prompt="slow but valid task"))

    assert result.image_bytes == PNG


@pytest.mark.asyncio
async def test_completed_url_result_is_normalized() -> None:
    provider, _ = provider_for([{"status": "completed"}], use_url=True)
    result = await provider.generate_image(GenerateImageRequest(prompt="safe prompt"))
    assert result.image_bytes == PNG


@pytest.mark.asyncio
async def test_official_images_completion_shape_without_status_is_supported() -> None:
    provider, _ = provider_for(
        [{"created": 1782800000, "data": [{"url": "https://provider.test/result.png"}]}]
    )
    result = await provider.generate_image(GenerateImageRequest(prompt="safe prompt"))
    assert result.image_bytes == PNG


@pytest.mark.asyncio
async def test_failed_state_is_retryable_failure() -> None:
    provider, _ = provider_for([{"status": "failed"}])
    with pytest.raises(AppError, match="IMAGE_PROVIDER_FAILED"):
        await provider.generate_image(GenerateImageRequest(prompt="safe prompt"))


@pytest.mark.asyncio
async def test_timeout_is_bounded() -> None:
    provider, requests = provider_for([{"status": "running"}] * 3, max_polls=3)
    with pytest.raises(AppError, match="IMAGE_PROVIDER_TIMEOUT"):
        await provider.generate_image(GenerateImageRequest(prompt="safe prompt"))
    assert len([request for request in requests if request.method == "GET"]) == 3


@pytest.mark.asyncio
async def test_poll_retries_transient_status_read_and_preserves_interval_budget() -> None:
    attempts = 0
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        if request.method == "POST":
            return httpx.Response(200, json={"task_id": "retry-task", "status": "processing"})
        attempts += 1
        if attempts == 1:
            return httpx.Response(503, json={"error": "temporary"})
        return httpx.Response(200, json={"status": "completed", "data": [{"b64_json": base64.b64encode(PNG).decode()}]})

    async def record_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    provider = AsyncImageProvider(
        api_key="runtime-only-test-key",
        base_url="https://provider.test",
        model="test-image-model",
        max_polls=2,
        poll_interval_seconds=3,
        poll_retry_attempts=2,
        transport=httpx.MockTransport(handler),
        sleep=record_sleep,
    )
    result = await provider.generate_image(GenerateImageRequest(prompt="retryable status read"))

    assert result.image_bytes == PNG
    assert attempts == 2
    assert sleeps == [2]


def test_article_cover_route_enqueues_and_worker_wraps_same_job_with_wall_timeout() -> None:
    from app.api import image_generation
    from app.application import task_service

    route_source = inspect.getsource(image_generation.generate_article_cover)
    worker_source = inspect.getsource(task_service._handle_article_cover_generation)
    service_source = inspect.getsource(image_service.enqueue_article_cover_job)

    assert "enqueue_article_cover_job" in route_source
    assert "create_article_cover_job" not in route_source
    assert 'task_type="image.article_cover.generate"' in service_source
    assert "entity_id=job.id" in service_source
    assert "asyncio.wait_for" in worker_source
    assert "existing_job_id=task.entity_id" in worker_source
    assert "IMAGE_WALL_TIMEOUT_SECONDS" in worker_source


def test_article_cover_openapi_declares_pending_submission() -> None:
    from fastapi import FastAPI
    from app.api.router import api_router

    runtime = FastAPI()
    runtime.include_router(api_router, prefix="/api/v1")
    operation = runtime.openapi()["paths"]["/api/v1/creations/{creation_id}/cover"]["post"]

    assert "202" in operation["responses"]


@pytest.mark.asyncio
async def test_invalid_completed_result_fails_closed() -> None:
    provider, _ = provider_for([{"status": "completed", "data": []}])
    with pytest.raises(AppError, match="IMAGE_PROVIDER_INVALID_RESULT"):
        await provider.generate_image(GenerateImageRequest(prompt="safe prompt"))


@pytest.mark.asyncio
async def test_reference_and_refine_use_same_async_submission() -> None:
    provider, requests = provider_for([{"status": "completed"}])
    await provider.generate_with_references(
        GenerateWithReferencesRequest(prompt="refine this image", references=[PNG])
    )
    submitted = json.loads(requests[0].content)
    assert submitted["async"] is True
    assert submitted["image"][0].startswith("data:image/png;base64,")
