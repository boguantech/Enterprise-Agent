from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.bot_service import BotService, extract_event_text
from app.config import settings
from app.database import get_db
from app.schemas.feishu_bot import (
    FeishuBotCardResponse,
    FeishuBotCommandRequest,
    FeishuBotEventRequest,
)

router = APIRouter(prefix="/feishu-bot", tags=["feishu-bot"])


@router.post("/commands", response_model=FeishuBotCardResponse)
async def run_feishu_bot_command(
    data: FeishuBotCommandRequest,
    bot_key: str | None = Query(None),
    x_openlucid_bot_key: str | None = Header(None),
    db: AsyncSession = Depends(get_db),
):
    _verify_bot_key(bot_key=bot_key, header_key=x_openlucid_bot_key)
    return await BotService(db).handle_command(data.text)


@router.post("/events")
async def handle_feishu_bot_event(
    data: FeishuBotEventRequest,
    bot_key: str | None = Query(None),
    x_openlucid_bot_key: str | None = Header(None),
    db: AsyncSession = Depends(get_db),
):
    _verify_bot_key(bot_key=bot_key, header_key=x_openlucid_bot_key)
    if data.challenge:
        return {"challenge": data.challenge}

    text = extract_event_text(data.model_dump())
    if not text:
        return await BotService(db).handle_command("")
    return await BotService(db).handle_command(text)


def _verify_bot_key(*, bot_key: str | None, header_key: str | None) -> None:
    if settings.DISABLE_AUTH:
        return
    expected = str(settings.FEISHU_BOT_VERIFICATION_TOKEN or "").strip()
    provided = str(header_key or bot_key or "").strip()
    if not expected:
        raise HTTPException(status_code=503, detail="FEISHU_BOT_VERIFICATION_TOKEN is not configured")
    if not provided or not secrets.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Invalid bot key")
