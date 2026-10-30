"""Regression scenarios: upload persistence boundaries and provider-shaped KB output.

Failures covered: 10MiB+ truncation, exact limit, overflow without file/row;
seven valid categories, string candidate, missing fields, duplicate title/body,
invalid confidence and streamed malformed output without a second provider call.
"""
import json
from uuid import uuid4

import httpx
import pytest
from openai import AsyncOpenAI
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.ext.compiler import compiles

from app.adapters.ai import OpenAICompatibleAdapter
from app.adapters.storage import LocalStorageAdapter
from app.application.asset_service import AssetService
from app.exceptions import AppError
from app.models.asset import Asset
from app.models.asset_slice import AssetSlice
from app.schemas.asset import AssetUploadMeta


@compiles(JSONB, "sqlite")
def jsonb_sqlite(_type, _compiler, **_kwargs):
    return "JSON"


@pytest.mark.asyncio
@pytest.mark.parametrize("size,accepted", [(11 * 1024 * 1024, True), (25 * 1024 * 1024, True), (25 * 1024 * 1024 + 1, False)])
async def test_asset_upload_real_persistence_size_boundary(tmp_path, size, accepted):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Asset.__table__.create)
        await connection.run_sync(AssetSlice.__table__.create)
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            storage = LocalStorageAdapter(str(tmp_path))
            service = AssetService(session, storage)
            payload = b"a" * size
            meta = AssetUploadMeta(scope_type="offer", scope_id=uuid4(), asset_type="document", language="zh-CN")
            if accepted:
                saved = await service.upload(payload, "acceptance-size.txt", "text/plain", meta)
                await session.commit()
                assert await storage.get_file(saved.storage_uri) == payload
                assert await session.scalar(select(func.count()).select_from(Asset)) == 1
            else:
                with pytest.raises(AppError) as caught:
                    await service.upload(payload, "acceptance-size.txt", "text/plain", meta)
                assert caught.value.status_code == 413
                assert await session.scalar(select(func.count()).select_from(Asset)) == 0
                assert not list(tmp_path.rglob("*"))
    finally:
        await engine.dispose()


def output():
    return {category: [{"title": f"{category} heading", "content_raw": "Full details\nwith preserved line breaks", "confidence": 0.9}]
            for category in ("selling_point", "audience", "scenario", "pain_point", "faq", "objection", "proof")}


def adapter_for(payload, requests):
    def provider(request):
        requests.append(json.loads(request.content))
        content = json.dumps(payload)
        if requests[-1].get("stream"):
            event = {"id": "stub", "object": "chat.completion.chunk", "created": 1, "model": "stub", "choices": [{"index": 0, "delta": {"content": content}, "finish_reason": None}]}
            return httpx.Response(200, headers={"content-type": "text/event-stream"}, text=f"data: {json.dumps(event)}\n\ndata: [DONE]\n\n")
        return httpx.Response(200, json={"id": "stub", "object": "chat.completion", "created": 1, "model": "stub", "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}]})
    adapter = OpenAICompatibleAdapter("test", "http://stub.local/v1", "stub")
    adapter.client = AsyncOpenAI(api_key="test", base_url="http://stub.local/v1", max_retries=0, http_client=httpx.AsyncClient(transport=httpx.MockTransport(provider)))
    return adapter


@pytest.mark.asyncio
async def test_inference_provider_contract_for_all_categories():
    requests = []
    adapter = adapter_for(output(), requests)
    try:
        result = await adapter.infer_knowledge({"offer": {"name": "acceptance"}})
        assert len([v for k, v in result.items() if k != "description"]) == 7
        assert result["audience"][0]["content_raw"].endswith("line breaks")
        assert len(requests) == 1
    finally:
        await adapter.client.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("bad", ["whole text", {"title": "heading"}, {"title": "same", "content_raw": "same", "confidence": 0.8}, {"title": "heading", "content_raw": "body", "confidence": 2}])
async def test_invalid_provider_candidates_fail_without_string_fallback(bad):
    payload = output()
    payload["audience"] = [bad]
    requests = []
    adapter = adapter_for(payload, requests)
    try:
        with pytest.raises(ValueError):
            await adapter.infer_knowledge({"offer": {"name": "acceptance"}})
        assert len(requests) == 1
        events = [event async for event in adapter.infer_knowledge_stream({"offer": {"name": "acceptance"}})]
        assert any(kind == "error" for kind, _ in events)
        assert not any(kind == "result" for kind, _ in events)
        assert len(requests) == 2
    finally:
        await adapter.client.close()
