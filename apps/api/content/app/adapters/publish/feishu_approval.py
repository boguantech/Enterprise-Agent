from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from app.adapters.publish.base import DeliveryPackage, DeliveryResult
from app.application.feishu_approval_service import (
    FeishuApprovalError,
    FeishuApprovalService,
)


_CHINA_TZ = timezone(timedelta(hours=8))


class FeishuApprovalAdapter:
    def __init__(self, service: FeishuApprovalService | None = None) -> None:
        self.service = service or FeishuApprovalService()

    async def send(self, channel, package: DeliveryPackage) -> DeliveryResult:
        try:
            config = _load_channel_config(channel)
            form = _build_form_items(package, config["form_mapping"])
            result = await self.service.create_approval_instance(
                workspace_id=channel.workspace_id,
                approval_code=config["approval_code"],
                open_id=config.get("open_id"),
                user_id=config.get("user_id"),
                department_id=config.get("department_id"),
                node_approver_open_id_list=config.get("node_approver_open_id_list"),
                node_approver_user_id_list=config.get("node_approver_user_id_list"),
                form=form,
                title=package.title,
                title_display_method=config.get("title_display_method", 1),
                uuid_value=config.get("uuid"),
            )
            instance_code = str(result.get("instance_code") or "").strip()
            return DeliveryResult(
                True,
                remote_id=instance_code or None,
                raw_response=result.get("raw_response") or result,
                retryable=False,
            )
        except FeishuApprovalError as exc:
            return DeliveryResult(
                False,
                raw_response=exc.raw_response,
                normalized_error=str(exc),
                retryable=exc.retryable,
            )


def _load_channel_config(channel) -> dict[str, Any]:
    auth_config = dict(channel.auth_config or {})
    routing_config = dict(channel.routing_config or {})
    message_preset = dict(channel.message_preset or {})
    form_mapping = message_preset.get("form_mapping") or message_preset.get("field_mapping")
    if not isinstance(form_mapping, dict) or not form_mapping:
        form_mapping = _infer_form_mapping(message_preset.get("form_schema"))
    if not isinstance(form_mapping, dict) or not form_mapping:
        raise FeishuApprovalError(
            "飞书审批通道缺少表单字段映射，请在设置页重新选择审批定义后保存",
            retryable=False,
        )
    return {
        "approval_code": str(auth_config.get("approval_code") or "").strip(),
        "open_id": _clean_str(auth_config.get("open_id")),
        "user_id": _clean_str(auth_config.get("user_id")),
        "department_id": _clean_str(auth_config.get("department_id")),
        "node_approver_open_id_list": routing_config.get("node_approver_open_id_list"),
        "node_approver_user_id_list": routing_config.get("node_approver_user_id_list"),
        "title_display_method": int(message_preset.get("title_display_method") or 1),
        "uuid": _clean_str(message_preset.get("uuid")),
        "form_mapping": form_mapping,
    }


def _infer_form_mapping(form_schema: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(form_schema, list):
        return {}
    semantic_order = [
        ("title", ("标题", "title", "主题", "名称")),
        ("content", ("正文", "内容", "脚本", "body", "content")),
        ("roi_p50", ("roi p50", "roi", "p50", "预测")),
        ("roi_range", ("区间", "range", "p35", "p65")),
        ("bitable_url", ("多维", "表格", "链接", "url", "link")),
        ("compliance_result", ("合规", "审核", "compliance")),
        ("platform", ("平台", "platform")),
        ("publish_date", ("日期", "时间", "date")),
    ]
    mapping: dict[str, dict[str, Any]] = {}
    used: set[str] = set()
    for semantic_key, hints in semantic_order:
        for field in form_schema:
            if not isinstance(field, dict):
                continue
            field_id = _clean_str(field.get("id"))
            if not field_id or field_id in used:
                continue
            haystack = " ".join(
                str(field.get(k) or "")
                for k in ("id", "custom_id", "name", "type")
            ).lower()
            if any(str(h).lower() in haystack for h in hints):
                item = {"id": field_id, "type": _clean_str(field.get("type")) or "input"}
                if field.get("custom_id"):
                    item["custom_id"] = str(field["custom_id"])
                if field.get("name"):
                    item["name"] = str(field["name"])
                mapping[semantic_key] = item
                used.add(field_id)
                break
    return mapping


def _build_form_items(package: DeliveryPackage, form_mapping: dict[str, Any]) -> list[dict[str, Any]]:
    source_values = _semantic_values(package)
    items: list[dict[str, Any]] = []
    for source_key, field in form_mapping.items():
        if not isinstance(field, dict):
            raise FeishuApprovalError(
                f"Feishu approval form mapping for {source_key} must be an object",
                retryable=False,
            )
        field_id = _clean_str(field.get("id"))
        field_type = _clean_str(field.get("type")) or "input"
        if not field_id:
            raise FeishuApprovalError(
                f"Feishu approval form mapping for {source_key} is missing id",
                retryable=False,
            )
        item = {"id": field_id, "type": field_type}
        if field.get("custom_id"):
            item["custom_id"] = str(field["custom_id"])
        if field.get("name"):
            item["name"] = str(field["name"])
        item["value"] = _coerce_form_value(field_type, source_values.get(source_key))
        items.append(item)
    return items


def _semantic_values(package: DeliveryPackage) -> dict[str, Any]:
    metadata = dict(package.metadata or {})
    return {
        "title": package.title,
        "content": metadata.get("approval_content") or metadata.get("content_full") or package.text,
        "publish_date": metadata.get("publish_date"),
        "image_codes": metadata.get("image_codes"),
        "attachment_codes": metadata.get("attachment_codes"),
        "bitable_url": metadata.get("bitable_url"),
        "roi_p50": metadata.get("roi_p50"),
        "roi_p35": metadata.get("roi_p35"),
        "roi_p65": metadata.get("roi_p65"),
        "roi_range": metadata.get("roi_range"),
        "compliance_result": metadata.get("compliance_result"),
        "platform": metadata.get("platform"),
    }


def _coerce_form_value(field_type: str, value: Any) -> Any:
    if field_type == "date":
        return _coerce_date_value(value)
    if field_type in {"number", "amount", "formula"}:
        if value in (None, ""):
            return 0
        return value
    if field_type in {"attachment", "attachmentV2", "image", "imageV2"}:
        if value is None:
            return []
        if isinstance(value, list):
            return [str(item) for item in value if str(item or "").strip()]
        return [str(value)]
    if field_type in {"checkbox", "checkboxV2"}:
        if value is None:
            return []
        return value if isinstance(value, list) else [str(value)]
    if field_type in {"radio", "radioV2"}:
        return "" if value is None else str(value)
    if isinstance(value, (dict, list)):
        return value
    return "" if value is None else str(value)


def _clean_str(value: Any) -> str | None:
    text = str(value or "").strip()
    return text or None


def _coerce_date_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, date):
        dt = datetime(value.year, value.month, value.day, tzinfo=_CHINA_TZ)
    else:
        text = str(value).strip()
        if not text:
            return ""
        if "T" in text:
            try:
                dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
            except ValueError:
                return text
        else:
            try:
                parsed = date.fromisoformat(text)
            except ValueError:
                return text
            dt = datetime(parsed.year, parsed.month, parsed.day, tzinfo=_CHINA_TZ)

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=_CHINA_TZ)
    return dt.isoformat()
