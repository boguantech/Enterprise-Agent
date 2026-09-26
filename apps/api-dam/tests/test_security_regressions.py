from __future__ import annotations

import json
from contextlib import aclosing
from pathlib import Path
import uuid

import httpx
import pytest

from config import settings
from integrations import oss_client
from main import app, safe_exception_handler, validate_startup_configuration
from models.upload_task import UploadTask


class _ChunkedBody(httpx.AsyncByteStream):
    def __init__(self, chunks: list[bytes]):
        self.chunks = chunks

    def __aiter__(self):
        return self

    async def __anext__(self):
        if not self.chunks:
            raise StopAsyncIteration
        return self.chunks.pop(0)

    async def aclose(self):
        return None


def test_iam_write_paths_are_hidden_and_read_projection_is_the_only_openapi_surface():
    paths = app.openapi()["paths"]
    assert "/api/v1/iam/actors" not in paths
    actor_path = paths["/api/v1/iam/actors/{target_actor_id}"]
    assert set(actor_path) == {"get"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("post", "/api/v1/iam/actors", {"content_user_id": str(uuid.uuid4()), "email": "a@example.com", "workspace_id": str(uuid.uuid4())}),
        ("patch", f"/api/v1/iam/actors/{uuid.uuid4()}", {"display_name": "updated"}),
        ("delete", f"/api/v1/iam/actors/{uuid.uuid4()}", None),
    ],
)
async def test_iam_write_http_contract_returns_content_authority(method, path, body):
    app.dependency_overrides.clear()
    app.dependency_overrides[__import__("dependencies.service_auth", fromlist=["verify_content_hmac"]).verify_content_hmac] = lambda: "content"
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://dam.test") as client:
            response = await client.request(method, path, json=body)
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "CONTENT_IAM_AUTHORITY"
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_chunked_body_limit_runs_without_content_length():
    stream = _ChunkedBody([b"x" * 700_000, b"y" * 700_000, b"z" * 700_000, b"w" * 200_000])
    transport = httpx.ASGITransport(app=app)
    async with aclosing(stream):
        async with httpx.AsyncClient(transport=transport, base_url="http://dam.test") as client:
            response = await client.post(
                "/api/v1/dam/00000000-0000-4000-8000-000000000002/upload-tasks",
                content=stream,
            )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "REQUEST_BODY_TOO_LARGE"


@pytest.mark.asyncio
async def test_exception_response_and_log_redact_secret_and_traceback(caplog):
    request = httpx.Request("GET", "http://dam.test/private/object")
    scope = {"type": "http", "method": "GET", "path": "/private/object", "headers": []}
    from starlette.requests import Request

    with caplog.at_level("ERROR"):
        response = await safe_exception_handler(
            Request(scope),
            ValueError("secret-token object-key traceback payload"),
        )
    assert response.status_code == 500
    assert json.loads(response.body)["error"]["code"] == "INTERNAL_ERROR"
    assert "secret-token" not in caplog.text
    assert "object-key" not in caplog.text
    assert "Traceback" not in caplog.text


def test_runtime_security_and_callback_compatibility_symbols_are_removed():
    source_root = Path(__file__).parents[1]
    runtime_files = [
        path
        for path in source_root.rglob("*.py")
        if "tests" not in path.parts and "alembic" not in path.parts and "__pycache__" not in path.parts
    ]
    source = "\n".join(path.read_text(encoding="utf-8") for path in runtime_files)
    assert "require_dam_role" not in source
    assert "ServicePrincipal" not in source
    assert "verify_oss_callback" not in source
    assert "OSS_CALLBACK_URL" not in source
    assert "CONTENT_CALLBACK_KEY" not in source
    assert "callback_received_at" not in source
    assert not hasattr(oss_client, "verify_oss_callback")
    assert "callback_received_at" not in UploadTask.__table__.columns


def _valid_production_settings(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "DEBUG", False)
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql+asyncpg://dam:strong-password@db:5432/unified")
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "s3")
    monkeypatch.setattr(settings, "STORAGE_ENDPOINT", "https://objects.example.com")
    monkeypatch.setattr(settings, "STORAGE_BUCKET_NAME", "dam")
    monkeypatch.setattr(settings, "STORAGE_ACCESS_KEY_ID", "access")
    monkeypatch.setattr(settings, "STORAGE_SECRET_ACCESS_KEY", "secret")
    monkeypatch.setattr(settings, "JWT_SECRET", "")
    monkeypatch.setattr(settings, "CONTENT_SERVICE_HMAC_CURRENT_SECRET", "content-secret")
    monkeypatch.setattr(settings, "DAM_SERVICE_HMAC_CURRENT_SECRET", "dam-secret")
    monkeypatch.setattr(settings, "REQUEST_BODY_MAX_BYTES", 2 * 1024 * 1024)
    monkeypatch.setattr(settings, "CORS_ORIGINS", "https://app.example.com")


@pytest.mark.asyncio
async def test_debug_flag_alone_does_not_disarm_the_startup_guards(monkeypatch):
    """`DEBUG=true` used to return before every check.

    It reaches dam-api/dam-worker/dam-migrate through one shared
    ``env_file: [.env]``, so a single per-service flag switched the production
    guards off for the whole DAM tier. The guards are now gated on
    ENVIRONMENT, and debug only warns.
    """
    _valid_production_settings(monkeypatch)
    monkeypatch.setattr(settings, "DEBUG", True)
    monkeypatch.setattr(settings, "STORAGE_ACCESS_KEY_ID", "minioadmin")
    with pytest.raises(RuntimeError, match="Default development credentials"):
        await validate_startup_configuration()


@pytest.mark.asyncio
async def test_unknown_environment_is_rejected(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "prodction")
    with pytest.raises(RuntimeError, match="is not recognised"):
        await validate_startup_configuration()


@pytest.mark.asyncio
async def test_development_environment_skips_guards_but_is_allowed(monkeypatch):
    _valid_production_settings(monkeypatch)
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    monkeypatch.setattr(settings, "STORAGE_ACCESS_KEY_ID", "minioadmin")
    await validate_startup_configuration()


@pytest.mark.asyncio
async def test_production_startup_rejects_default_credentials_and_cors(monkeypatch):
    _valid_production_settings(monkeypatch)
    monkeypatch.setattr(settings, "STORAGE_ACCESS_KEY_ID", "minioadmin")
    with pytest.raises(RuntimeError, match="Default development credentials"):
        await validate_startup_configuration()

    _valid_production_settings(monkeypatch)
    monkeypatch.setattr(settings, "CORS_ORIGINS", "*")
    with pytest.raises(RuntimeError, match="explicit allowlist"):
        await validate_startup_configuration()

    _valid_production_settings(monkeypatch)
    monkeypatch.setattr(settings, "CORS_ORIGINS", "http://app.example.com")
    with pytest.raises(RuntimeError, match="HTTPS"):
        await validate_startup_configuration()


@pytest.mark.asyncio
async def test_production_startup_accepts_explicit_secure_configuration(monkeypatch):
    _valid_production_settings(monkeypatch)
    await validate_startup_configuration()
