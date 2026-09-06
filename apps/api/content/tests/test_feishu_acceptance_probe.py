from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest

from app.adapters.publish.base import DeliveryPackage
from app.adapters.publish.webhook_adapters import FeishuBotAdapter
from app.application import channel_secrets
from app.application.publishing_service import PublishingService
from scripts import seed_acceptance_feishu_probe as seed


def test_new_channel_endpoint_is_encrypted_and_round_trips(monkeypatch):
    monkeypatch.setattr(channel_secrets.settings, "CONTENT_CHANNEL_ENCRYPTION_KEY", "acceptance-key")
    monkeypatch.setattr(channel_secrets.settings, "SECRET_KEY", "fallback-key")

    encrypted = channel_secrets.encrypt_channel_endpoint(
        "https://open.feishu.cn/open-apis/bot/v2/hook/acceptance-secret"
    )

    assert encrypted.startswith(channel_secrets.ENCRYPTED_PREFIX)
    assert "acceptance-secret" not in encrypted
    assert channel_secrets.decrypt_channel_endpoint(encrypted).endswith("acceptance-secret")


def test_malformed_endpoint_is_never_configured(monkeypatch):
    monkeypatch.setattr(channel_secrets.settings, "CONTENT_CHANNEL_ENCRYPTION_KEY", "acceptance-key")
    assert channel_secrets.channel_endpoint_configured("enc:v1:not-a-valid-token") is False


def test_seed_contract_is_fixed_and_requires_official_runtime_url(monkeypatch):
    monkeypatch.setenv(
        "ACCEPTANCE_FEISHU_WEBHOOK_URL",
        "https://open.feishu.cn/open-apis/bot/v2/hook/acceptance-secret",
    )
    assert seed.CHANNEL_NAME.startswith("acceptance-")
    assert seed.CHANNEL_ID == seed.uuid.UUID("f3a5c8e1-0718-4c00-8000-000000000007")
    assert seed._webhook_url().startswith("https://open.feishu.cn/")
    monkeypatch.setenv("ACCEPTANCE_FEISHU_WEBHOOK_URL", "https://example.invalid/hook")
    with pytest.raises(RuntimeError):
        seed._webhook_url()


@pytest.mark.asyncio
async def test_status_does_not_expose_workspace_identifier():
    class ScalarResult:
        def __init__(self, value):
            self.value = value

        def __await__(self):
            async def resolve():
                return self.value

            return resolve().__await__()

    class Session:
        async def get(self, *_args):
            return SimpleNamespace(
                workspace_id="workspace-private",
                name=seed.CHANNEL_NAME,
                adapter_type="feishu_bot",
                endpoint_url=None,
            )

        def scalar(self, _statement):
            return ScalarResult(0)

    payload = await seed._status(Session())

    assert "workspace_id" not in payload
    assert payload["workspace_configured"] is True


@pytest.mark.asyncio
async def test_seed_refuses_duplicate_acceptance_name():
    class Session:
        async def scalar(self, _statement):
            return uuid.UUID("f3a5c8e1-0718-4c00-8000-000000000008")

    with pytest.raises(RuntimeError, match="already owned"):
        await seed._ensure_acceptance_name_is_unique(Session(), uuid.UUID("11111111-1111-4111-8111-111111111111"))


@pytest.mark.asyncio
async def test_create_channel_encrypts_feishu_endpoint(monkeypatch):
    monkeypatch.setattr(channel_secrets.settings, "CONTENT_CHANNEL_ENCRYPTION_KEY", "acceptance-key")

    class Repo:
        async def create(self, **kwargs):
            self.kwargs = kwargs
            return SimpleNamespace(**kwargs)

    service = PublishingService.__new__(PublishingService)
    service.channel_repo = Repo()
    data = SimpleNamespace(
        model_dump=lambda: {
            "workspace_id": "workspace-1",
            "name": "acceptance-feishu-probe",
            "role": "dispatch",
            "adapter_type": "feishu_bot",
            "endpoint_url": "https://open.feishu.cn/open-apis/bot/v2/hook/acceptance-secret",
            "auth_config": None,
            "routing_config": None,
            "message_preset": {"acceptance_probe": True},
            "is_active": True,
        }
    )

    created = await service.create_channel(data)

    assert created.endpoint_url.startswith(channel_secrets.ENCRYPTED_PREFIX)
    assert channel_secrets.decrypt_channel_endpoint(created.endpoint_url).endswith("acceptance-secret")


class _Response:
    def __init__(self, status_code: int, payload):
        self.status_code = status_code
        self._payload = payload
        self.text = str(payload)

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


class _Client:
    response = None
    posted = []

    def __init__(self, **_kwargs):
        self.__class__.posted = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return None

    async def post(self, url, json):
        self.__class__.posted.append((url, json))
        return self.__class__.response


@pytest.mark.asyncio
async def test_probe_accepts_http_2xx_only_when_body_is_success(monkeypatch):
    monkeypatch.setattr(channel_secrets.settings, "CONTENT_CHANNEL_ENCRYPTION_KEY", "acceptance-key")
    endpoint = channel_secrets.encrypt_channel_endpoint(
        "https://open.feishu.cn/open-apis/bot/v2/hook/acceptance-secret"
    )
    channel = SimpleNamespace(endpoint_url=endpoint)
    package = DeliveryPackage(stage="dispatch", title="acceptance-probe", text="acceptance-probe")
    monkeypatch.setattr("app.adapters.publish.webhook_adapters.httpx.AsyncClient", _Client)

    _Client.response = _Response(200, {"code": 0, "msg": "success"})
    success = await FeishuBotAdapter().send(channel, package)
    assert success.success is True
    assert success.http_status == 200
    assert _Client.posted[0][0].startswith("https://open.feishu.cn/")
    assert _Client.posted[0][1]["card"]["header"]["title"]["content"] == "acceptance-probe"

    _Client.response = _Response(200, {"code": 19001, "msg": "rejected"})
    failure = await FeishuBotAdapter().send(channel, package)
    assert failure.success is False
    assert failure.http_status == 200
    assert "rejected" in failure.normalized_error


@pytest.mark.asyncio
async def test_probe_rejects_malformed_ciphertext_without_network_call(monkeypatch):
    monkeypatch.setattr("app.adapters.publish.webhook_adapters.httpx.AsyncClient", _Client)
    _Client.posted = []
    channel = SimpleNamespace(endpoint_url="enc:v1:malformed")

    result = await FeishuBotAdapter().send(
        channel,
        DeliveryPackage(stage="dispatch", title="acceptance-probe", text="acceptance-probe"),
    )

    assert result.success is False
    assert result.http_status is None
    assert _Client.posted == []


@pytest.mark.asyncio
async def test_probe_non_2xx_is_failure(monkeypatch):
    monkeypatch.setattr(channel_secrets.settings, "CONTENT_CHANNEL_ENCRYPTION_KEY", "acceptance-key")
    endpoint = channel_secrets.encrypt_channel_endpoint(
        "https://open.feishu.cn/open-apis/bot/v2/hook/acceptance-secret"
    )
    channel = SimpleNamespace(endpoint_url=endpoint)
    monkeypatch.setattr("app.adapters.publish.webhook_adapters.httpx.AsyncClient", _Client)
    _Client.response = _Response(403, {"code": 1, "msg": "denied"})

    result = await FeishuBotAdapter().send(
        channel,
        DeliveryPackage(stage="dispatch", title="acceptance-probe", text="acceptance-probe"),
    )

    assert result.success is False
    assert result.http_status == 403
    assert result.retryable is False
