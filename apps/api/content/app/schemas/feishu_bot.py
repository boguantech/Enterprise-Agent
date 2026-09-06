from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class FeishuBotCommandRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=500)
    chat_id: str | None = None
    open_id: str | None = None


class FeishuBotEventRequest(BaseModel):
    challenge: str | None = None
    header: dict[str, Any] | None = None
    event: dict[str, Any] | None = None


class FeishuBotCardResponse(BaseModel):
    msg_type: Literal["interactive"] = "interactive"
    card: dict[str, Any]
