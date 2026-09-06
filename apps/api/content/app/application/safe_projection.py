"""Safe projections shared by Content settings and publishing responses.

The browser is an untrusted presentation surface.  Keep credentials, opaque
identifiers, host commands, and executor diagnostics out of response payloads
instead of relying on the settings page to hide them.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit, urlunsplit


_SECRET_ASSIGNMENT_RE = re.compile(
    r"(?i)\b(?:authorization|cookie|set-cookie|od_access_token|od_refresh_token|access_token|refresh_token|api_key|app_secret|bot_token|token|secret)\b\s*([=:])\s*[^\s,;]+"
)
_AUTHORIZATION_VALUE_RE = re.compile(
    r"(?i)(?P<prefix>\b(?:authorization|proxy-authorization)\b\s*[:=]\s*(?:bearer|basic)\s+)[^\s,;]+"
)
_INTERNAL_ASSIGNMENT_RE = re.compile(
    r"(?i)\b(?:debug_ref|debug_path|executor_ref|executor_path|host_command|raw_command|command|cmd)\b\s*([=:])\s*[^\s,;]+"
)
_COOKIE_LIST_RE = re.compile(r"(?i)\bcookies?\s*=\s*\[[^\]]*\]")
_IDENTIFIER_ASSIGNMENT_RE = re.compile(
    r"(?i)\b(?:workspace_id|user_id|account_id|tenant_id|workspace|user)\b\s*([=:])\s*[^\s,;]+"
)
_UUID_RE = re.compile(
    r"(?i)\b[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b"
)
_RETIRED_COMMAND_RE = re.compile(
    r"(?i)(?:/api/v1/publishing-executors|publishing[-_]executors|\bssh\b|\bpip\s+install\b|qianyan\s+reload)"
)
_TOKEN_LIKE_URL_RE = re.compile(
    r"(?i)(?:[?&](?:api[_-]?key|access[_-]?token|refresh[_-]?token|token|secret|sig|signature)=|\b(?:api[_-]?key|access[_-]?token|refresh[_-]?token|token|secret)\s*=)"
)


def safe_endpoint_url(value: str | None) -> str:
    """Keep an endpoint recognizable without returning embedded credentials.

    Endpoint values are persisted as-is for the server runtime.  The browser
    receives only scheme/host/path; query strings, fragments and userinfo are
    never part of the ordinary settings projection.
    """

    text = str(value or "").strip()
    if not text:
        return ""
    if _TOKEN_LIKE_URL_RE.search(text):
        try:
            parsed = urlsplit(text)
            if parsed.scheme and parsed.netloc:
                hostname = parsed.hostname or ""
                if not hostname:
                    return "[已隐藏]"
                try:
                    port = f":{parsed.port}" if parsed.port else ""
                except ValueError:
                    port = ""
                return urlunsplit((parsed.scheme, f"{hostname}{port}", parsed.path, "", ""))
        except ValueError:
            pass
        return "[已隐藏]"
    try:
        parsed = urlsplit(text)
        if parsed.scheme and parsed.netloc:
            hostname = parsed.hostname or ""
            if not hostname:
                return "[已隐藏]"
            try:
                port = f":{parsed.port}" if parsed.port else ""
            except ValueError:
                port = ""
            return urlunsplit((parsed.scheme, f"{hostname}{port}", parsed.path, "", ""))
    except ValueError:
        return "[已隐藏]"
    return "[已隐藏]" if _TOKEN_LIKE_URL_RE.search(text) else text


def safe_log_line(value: str) -> str:
    """Return a browser-safe log line without secrets or internal IDs."""

    text = str(value or "")
    if _RETIRED_COMMAND_RE.search(text):
        return "系统运维日志已隐藏"
    # Hide the assignment label as well as its value. Cookie names and
    # credential-key names are sensitive metadata even when their values are
    # already masked.
    text = _AUTHORIZATION_VALUE_RE.sub("[已隐藏]", text)
    text = _COOKIE_LIST_RE.sub("[已隐藏]", text)
    text = _SECRET_ASSIGNMENT_RE.sub("[已隐藏]", text)
    text = _INTERNAL_ASSIGNMENT_RE.sub("[已隐藏]", text)
    text = _IDENTIFIER_ASSIGNMENT_RE.sub("[已隐藏]", text)
    return _UUID_RE.sub("[ID]", text)


def safe_log_lines(lines: list[str] | None) -> list[str]:
    return [safe_log_line(line) for line in (lines or [])]


def safe_business_error(exc: Exception, *, fallback: str) -> str:
    """Map transport/upstream failures to stable business-facing copy."""

    response = getattr(exc, "response", None)
    status = getattr(response, "status_code", None) or getattr(exc, "status_code", None)
    if status == 404:
        return "可选能力尚未配置或资源不存在，请先完成连接配置。"
    if status is not None and 400 <= int(status) < 500:
        return "上游拒绝了请求，请检查连接配置与权限。"
    if bool(getattr(exc, "retryable", False)) or (status is not None and int(status) >= 500):
        return "上游服务暂不可用，请稍后重试。"
    text = str(exc or "").lower()
    if any(marker in text for marker in ("timeout", "timed out", "connection", "network", "connecterror")):
        return "暂时无法连接上游服务，请稍后重试。"
    return fallback


def public_channel_auth_config(value: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """Expose configuration presence only; never return channel credentials/IDs."""

    if not isinstance(value, Mapping):
        return None
    return {
        "approval_configured": bool(str(value.get("approval_code") or "").strip()),
        "bot_configured": any(
            bool(str(value.get(key) or "").strip())
            for key in ("bot_token", "bot_verification_token")
        ),
    }


def public_channel_routing_config(value: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(value, Mapping):
        return None
    return {
        "chat_configured": bool(str(value.get("chat_id") or "").strip()),
        "approver_configured": bool(
            value.get("node_approver_open_id_list") or value.get("node_approver_user_id_list")
        ),
    }


def public_channel_message_preset(value: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(value, Mapping):
        return None
    health = value.get("health")
    if not isinstance(health, Mapping):
        return None
    message = _safe_health_message(health.get("message"))
    return {
        "health": {
            "ok": bool(health.get("ok")),
            "message": message,
            "checked_at": health.get("checked_at"),
        }
    }


def _safe_health_message(value: Any) -> str:
    message = str(value or "").strip()
    if not message:
        return "连接检查未通过。"
    safe = safe_log_line(message)
    if safe == "系统运维日志已隐藏" or "[已隐藏]" in safe or "[ID]" in safe:
        return "连接检查未通过。"
    return safe


def public_channel_health(value: Mapping[str, Any] | None) -> dict[str, Any]:
    """Project the immediate channel-check response without raw detail."""

    if not isinstance(value, Mapping):
        return {"ok": False, "checked_at": None, "message": "连接检查未通过。", "detail": None}
    message = _safe_health_message(value.get("message"))
    return {
        "ok": bool(value.get("ok")),
        "checked_at": value.get("checked_at"),
        "message": message,
        "detail": None,
    }
