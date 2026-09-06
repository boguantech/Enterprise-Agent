from __future__ import annotations

import httpx

from app.adapters.publish.base import DeliveryPackage, DeliveryResult, split_text_chunks
from app.application.channel_secrets import ChannelSecretError, decrypt_channel_endpoint


class DiscordWebhookAdapter:
    async def send(self, channel, package: DeliveryPackage) -> DeliveryResult:
        webhook = channel.endpoint_url
        if not webhook:
            return DeliveryResult(False, normalized_error="Discord webhook endpoint_url is required", retryable=False)
        content = package.text
        if package.image_urls:
            content += "\n\n" + "\n".join(package.image_urls[:3])
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(webhook, json={"content": content})
        if 200 <= resp.status_code < 300:
            return DeliveryResult(True, raw_response=resp.text, retryable=False)
        return DeliveryResult(False, raw_response=resp.text, normalized_error=f"Discord webhook {resp.status_code}: {resp.text[:300]}", retryable=resp.status_code >= 500)


class FeishuBotAdapter:
    async def send(self, channel, package: DeliveryPackage) -> DeliveryResult:
        try:
            webhook = decrypt_channel_endpoint(channel.endpoint_url)
        except ChannelSecretError:
            return DeliveryResult(False, normalized_error="Feishu webhook endpoint is unavailable", retryable=False)
        if not webhook:
            return DeliveryResult(False, normalized_error="Feishu webhook endpoint_url is required", retryable=False)
        body = {"msg_type": "interactive", "card": _build_feishu_card(package)}
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(webhook, json=body)
        except httpx.HTTPError:
            return DeliveryResult(
                False,
                normalized_error="Feishu webhook is temporarily unreachable",
                retryable=True,
            )
        raw_response = resp.text
        if not 200 <= resp.status_code < 300:
            return DeliveryResult(
                False,
                raw_response=raw_response,
                normalized_error=f"Feishu webhook {resp.status_code}: {raw_response[:300]}",
                retryable=resp.status_code >= 500,
                http_status=resp.status_code,
            )

        parsed = None
        try:
            parsed = resp.json()
        except Exception:
            parsed = None

        if isinstance(parsed, dict):
            error = _extract_feishu_error(parsed)
            if error:
                return DeliveryResult(
                    False,
                    raw_response=parsed,
                    normalized_error=f"Feishu webhook error: {error}",
                    retryable=False,
                    http_status=resp.status_code,
                )
            return DeliveryResult(True, raw_response=parsed, retryable=False, http_status=resp.status_code)

        return DeliveryResult(True, raw_response=raw_response, retryable=False, http_status=resp.status_code)


class WeComBotAdapter:
    async def send(self, channel, package: DeliveryPackage) -> DeliveryResult:
        webhook = channel.endpoint_url
        if not webhook:
            return DeliveryResult(False, normalized_error="WeCom webhook endpoint_url is required", retryable=False)
        body = {"msgtype": "text", "text": {"content": package.text}}
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(webhook, json=body)
        if 200 <= resp.status_code < 300:
            return DeliveryResult(True, raw_response=resp.text, retryable=False)
        return DeliveryResult(False, raw_response=resp.text, normalized_error=f"WeCom webhook {resp.status_code}: {resp.text[:300]}", retryable=resp.status_code >= 500)


class TelegramBotAdapter:
    async def send(self, channel, package: DeliveryPackage) -> DeliveryResult:
        token = (channel.auth_config or {}).get("bot_token")
        chat_id = (channel.routing_config or {}).get("chat_id")
        if not token or not chat_id:
            return DeliveryResult(False, normalized_error="Telegram requires auth_config.bot_token and routing_config.chat_id", retryable=False)
        base = (channel.endpoint_url or "https://api.telegram.org").rstrip("/")
        url = f"{base}/bot{token}/sendMessage"
        body = {"chat_id": str(chat_id), "text": package.text}
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, json=body)
        if 200 <= resp.status_code < 300:
            try:
                data = resp.json()
            except Exception:
                data = resp.text
            remote_id = None
            if isinstance(data, dict):
                remote_id = str((((data.get("result") or {}).get("message_id")) or ""))
            return DeliveryResult(True, remote_id=remote_id or None, raw_response=data, retryable=False)
        return DeliveryResult(False, raw_response=resp.text, normalized_error=f"Telegram bot {resp.status_code}: {resp.text[:300]}", retryable=resp.status_code >= 500)


def _extract_feishu_error(payload: dict) -> str | None:
    for key in ("code", "StatusCode"):
        if key in payload and not _is_zeroish(payload.get(key)):
            return str(
                payload.get("msg")
                or payload.get("message")
                or payload.get("StatusMessage")
                or payload.get(key)
            )
    return None


def _is_zeroish(value) -> bool:
    return value in (None, "", 0, "0")


def _build_feishu_card(package: DeliveryPackage) -> dict:
    title = (package.title or "待发送内容").strip() or "待发送内容"
    stage = "待发送审核" if package.stage == "review" else "待发送分发"
    platform = str((package.metadata or {}).get("platform") or "").strip()
    preview = _first_nonempty_line(package.text) or "无正文内容"

    summary_lines = [f"**阶段**：{stage}"]
    if platform:
        summary_lines.append(f"**平台**：{platform}")
    summary_lines.append(f"**标题**：{title}")
    summary_lines.append(f"**摘要**：{_truncate_text(preview, 180)}")
    if package.image_urls:
        summary_lines.append("**素材**：" + " / ".join(f"[链接{i + 1}]({url})" for i, url in enumerate(package.image_urls[:3]) if url))

    panel_blocks = [
        {"tag": "markdown", "content": chunk}
        for chunk in split_text_chunks(package.text or title, limit=1200)
    ] or [{"tag": "markdown", "content": "无正文内容"}]
    if package.image_urls:
        panel_blocks.append(
            {
                "tag": "markdown",
                "content": "**图片链接**\n" + "\n".join(
                    f"- [素材{i + 1}]({url})" for i, url in enumerate(package.image_urls) if url
                ),
            }
        )

    return {
        "schema": "2.0",
        "header": {
            "title": {"tag": "plain_text", "content": title},
            "subtitle": {"tag": "plain_text", "content": stage},
            "template": "blue",
        },
        "body": {
            "direction": "vertical",
            "padding": "12px 12px 12px 12px",
            "elements": [
                {"tag": "markdown", "content": "\n".join(summary_lines)},
                {
                    "tag": "collapsible_panel",
                    "expanded": False,
                    "header": {
                        "title": {"tag": "plain_text", "content": "查看完整正文"},
                    },
                    "elements": panel_blocks,
                },
            ],
        },
    }


def _first_nonempty_line(text: str) -> str:
    for raw in str(text or "").splitlines():
        line = raw.strip()
        if line:
            return line
    return ""


def _truncate_text(text: str, limit: int) -> str:
    value = str(text or "").strip()
    if len(value) <= limit:
        return value
    return value[: max(limit - 1, 1)].rstrip() + "…"


def _to_feishu_markdown(text: str) -> str:
    normalized = str(text or "").replace("\r\n", "\n").strip()
    return normalized or "无正文内容"
