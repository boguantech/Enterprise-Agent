"""图文位置规划：选定图片的描述进入提示词，模型输出的 [[IMG:n]] 标记被保留。"""
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.application.script_writer_service import ScriptWriterService, _prepare_layout_images
from app.schemas.app import ScriptWriterRequest


def _request(**overrides):
    payload = dict(offer_id=uuid4(), topic="政企培训复盘", platform_id="wechat_gzh", language="zh-CN")
    payload.update(overrides)
    return ScriptWriterRequest(**payload)


@pytest.mark.asyncio
async def test_layout_images_are_described_and_numbered(monkeypatch):
    image_id = uuid4()
    asset = SimpleNamespace(
        id=image_id,
        asset_type="image",
        title="课堂全景",
        file_name="class.png",
        storage_uri="offers/class.png",
        source_domain=None,
        metadata_json=None,
    )
    session = SimpleNamespace(get=AsyncMock(return_value=asset))
    monkeypatch.setattr(
        "app.application.script_writer_service._describe_layout_image",
        AsyncMock(return_value="一间明亮的培训教室，学员围坐"),
    )

    block, figures = await _prepare_layout_images(session, _request(layout_image_ids=[str(image_id)]), uuid4())

    assert "图1" in block
    assert "一间明亮的培训教室" in block
    assert "[[IMG:n]]" in block
    assert figures == [{"n": 1, "asset_id": str(image_id), "description": "一间明亮的培训教室，学员围坐", "title": "课堂全景"}]


@pytest.mark.asyncio
async def test_layout_images_reject_other_offers(monkeypatch):
    offer_id = uuid4()
    foreign = SimpleNamespace(
        id=uuid4(),
        asset_type="image",
        title="别人的图",
        file_name="x.png",
        storage_uri="offers/x.png",
        source_domain=None,
        metadata_json=None,
        scope_type="offer",
        scope_id=uuid4(),
    )
    session = SimpleNamespace(get=AsyncMock(return_value=foreign))
    described = AsyncMock(return_value="不应被调用")
    monkeypatch.setattr("app.application.script_writer_service._describe_layout_image", described)

    block, figures = await _prepare_layout_images(session, _request(layout_image_ids=[str(foreign.id)]), offer_id)

    assert block == ""
    assert figures == []
    described.assert_not_called()


@pytest.mark.asyncio
async def test_generate_keeps_image_markers_and_stores_figures(monkeypatch):
    offer_id = uuid4()
    figures = [{"n": 1, "asset_id": str(uuid4()), "description": "教室", "title": "课堂"}]
    service = ScriptWriterService(session=SimpleNamespace())
    class _Adapter:
        async def _chat(self, system_prompt, user_message, temperature):
            return "开场\n[[IMG:1]]\n收尾"

    import app.application.script_writer_service as module

    monkeypatch.setattr(module, "OpenAICompatibleAdapter", _Adapter)
    monkeypatch.setattr(service, "_prepare", AsyncMock(return_value=(_Adapter(), "system", "user", 0, None, None)))
    monkeypatch.setattr(module, "_prepare_layout_images", AsyncMock(return_value=("图1：教室", figures)))
    saved = {}

    async def _save(request, content, structured_content):
        saved["content"] = content
        saved["structured"] = structured_content
        return "creation-1"

    monkeypatch.setattr(service, "_save_creation", _save)

    result = await service.generate(_request(offer_id=offer_id))

    assert "[[IMG:1]]" in result["script"]
    assert saved["structured"]["figures"] == figures
