from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import time
import uuid
from datetime import datetime, timezone
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from app.config import settings
from app.models.platform_account import PlatformAccount
from app.models.task_run import TaskRun

_TARGET_URLS = {
    "xiaohongshu": "https://creator.xiaohongshu.com/",
    "wechat_official_account": "https://mp.weixin.qq.com/",
}
_HANDOFF_VERSION = "content-browser-handoff.v2"
_SESSION_VERSION = "content-browser-session.v1"


class BrowserHandoffError(ValueError):
    pass


class BrowserHandoffService:
    @property
    def provider_name(self) -> str | None:
        return "authenticated-gateway" if self.is_configured else None

    @property
    def is_configured(self) -> bool:
        return bool(settings.CONTENT_BROWSER_GATEWAY_ENABLED)

    def build_handoff(
        self,
        *,
        account: PlatformAccount,
        task_run: TaskRun,
        browser_profile: str,
    ) -> dict[str, Any]:
        if not self.is_configured:
            raise BrowserHandoffError("云端登录网关尚未启用")
        params = task_run.params if isinstance(task_run.params, dict) else {}
        requested_by = str(params.get("requested_by_user_id") or "").strip()
        if not requested_by:
            raise BrowserHandoffError("登录任务缺少发起用户，无法创建安全入口")
        platform = str(account.platform)
        target_url = target_url_for_platform(platform)
        if target_url is None:
            raise BrowserHandoffError("该平台暂不支持云端扫码登录")
        now = int(time.time())
        expires_at_ts = now + max(60, int(settings.CONTENT_BROWSER_HANDOFF_TOKEN_TTL_SECONDS))
        payload = {
            "v": _HANDOFF_VERSION,
            "user_id": requested_by,
            "workspace_id": str(account.workspace_id),
            "platform_account_id": str(account.id),
            "task_run_id": str(task_run.id),
            "platform": platform,
            "browser_profile": browser_profile,
            "target_url": target_url,
            "nonce": uuid.uuid4().hex,
            "exp": expires_at_ts,
        }
        return {
            "url": _append_query(
                "/api/v1/platform-accounts/browser-handoff/open",
                {"token": self.sign(payload)},
            ),
            "expires_at": datetime.fromtimestamp(expires_at_ts, timezone.utc).isoformat(),
            "provider": self.provider_name,
        }

    def build_session_ticket(self, payload: dict[str, Any], *, session_id: str) -> str:
        now = int(time.time())
        absolute = max(60, int(settings.CONTENT_BROWSER_SESSION_ABSOLUTE_SECONDS))
        ticket = {
            "v": _SESSION_VERSION,
            "user_id": str(payload["user_id"]),
            "workspace_id": str(payload["workspace_id"]),
            "platform_account_id": str(payload["platform_account_id"]),
            "task_run_id": str(payload["task_run_id"]),
            "session_id": session_id,
            "iat": now,
            "exp": now + absolute,
        }
        return self.sign(ticket)

    def validate_session_ticket(self, token: str) -> dict[str, Any]:
        return self._validate_signed(token, version=_SESSION_VERSION, require_profile=False)

    def sign(self, payload: dict[str, Any]) -> str:
        body = _b64url(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8"))
        signature = _b64url(hmac.new(_secret(), body.encode("ascii"), hashlib.sha256).digest())
        return f"{body}.{signature}"

    def validate(self, token: str) -> dict[str, Any]:
        payload = self._validate_signed(token, version=_HANDOFF_VERSION, require_profile=True)
        if target_url_for_platform(str(payload.get("platform") or "")) != payload.get("target_url"):
            raise BrowserHandoffError("登录入口与平台不匹配")
        return payload

    def _validate_signed(self, token: str, *, version: str, require_profile: bool) -> dict[str, Any]:
        try:
            body, signature = token.split(".", 1)
        except ValueError as exc:
            raise BrowserHandoffError("登录入口无效") from exc
        expected = _b64url(hmac.new(_secret(), body.encode("ascii"), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            raise BrowserHandoffError("登录入口签名无效")
        try:
            payload = json.loads(_b64url_decode(body))
        except (ValueError, json.JSONDecodeError, UnicodeDecodeError, binascii.Error) as exc:
            raise BrowserHandoffError("登录入口内容无效") from exc
        if payload.get("v") != version or int(payload.get("exp") or 0) <= int(time.time()):
            raise BrowserHandoffError("登录入口已过期")
        for field in ("user_id", "workspace_id", "platform_account_id", "task_run_id"):
            _validate_uuid(payload.get(field), field)
        if require_profile and not str(payload.get("browser_profile") or "").strip():
            raise BrowserHandoffError("登录入口缺少账号会话")
        return payload


def target_url_for_platform(platform: str) -> str | None:
    return _TARGET_URLS.get(platform)


def _secret() -> bytes:
    return (settings.CONTENT_BROWSER_HANDOFF_SECRET or settings.SECRET_KEY).encode("utf-8")


def _append_query(url: str, params: dict[str, str]) -> str:
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query.update(params)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


def _b64url(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _b64url_decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _validate_uuid(value: Any, field: str) -> None:
    try:
        uuid.UUID(str(value))
    except (TypeError, ValueError) as exc:
        raise BrowserHandoffError(f"登录入口缺少有效 {field}") from exc
