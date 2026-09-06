from __future__ import annotations

from app.adapters.publish.webhook_adapters import (
    DiscordWebhookAdapter,
    FeishuBotAdapter,
    TelegramBotAdapter,
    WeComBotAdapter,
)
from app.adapters.publish.feishu_approval import FeishuApprovalAdapter


_ADAPTERS = {
    "discord_webhook": DiscordWebhookAdapter,
    "telegram_bot": TelegramBotAdapter,
    "feishu_bot": FeishuBotAdapter,
    "feishu_approval": FeishuApprovalAdapter,
    "wecom_bot": WeComBotAdapter,
}


def get_publish_adapter(adapter_type: str, **kwargs):
    adapter_cls = _ADAPTERS.get(adapter_type)
    if adapter_cls is None:
        raise ValueError(f"Unsupported publish adapter: {adapter_type}")
    if adapter_type == "feishu_approval":
        return adapter_cls(**kwargs)
    return adapter_cls()
