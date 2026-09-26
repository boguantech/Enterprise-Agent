"""
FastAPI 应用入口。
"""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.exceptions import HTTPException, RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import settings
from routers import upload_tasks, media, videos, review_tasks, iam
from routers.tag_dimensions import router as tag_dimensions_router
from integrations.contract import redact_log_value, contract_meta
from integrations.oss_client import StorageProviderError
from routers.folders import router as folders_router
from routers.scripts import router as scripts_router

@asynccontextmanager
async def lifespan(_app: FastAPI):
    await validate_startup_configuration()
    yield


app = FastAPI(
    title="DAM API",
    version="0.1.0",
    # Gated on ENVIRONMENT so the exposure follows the production switch, not
    # a per-service debug flag that the shared .env hands to every container.
    docs_url="/docs" if settings.api_docs_enabled else None,
    redoc_url="/redoc" if settings.api_docs_enabled else None,
    openapi_url="/openapi.json" if settings.api_docs_enabled else None,
    lifespan=lifespan,
)


class RequestBodyLimitMiddleware:
    """Buffer at most the configured bytes before authentication or routing."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("path") == "/health":
            await self.app(scope, receive, send)
            return
        headers = {key.lower(): value for key, value in scope.get("headers", [])}
        raw_length = headers.get(b"content-length")
        if raw_length is not None:
            try:
                if int(raw_length) > settings.REQUEST_BODY_MAX_BYTES:
                    await self._error(scope, receive, send, 413, "REQUEST_BODY_TOO_LARGE")
                    return
            except ValueError:
                await self._error(scope, receive, send, 400, "CONTENT_LENGTH_INVALID")
                return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > settings.REQUEST_BODY_MAX_BYTES:
                await self._error(scope, receive, send, 413, "REQUEST_BODY_TOO_LARGE")
                return
            if not message.get("more_body", False):
                break
        delivered = False

        async def replay_receive():
            nonlocal delivered
            if delivered:
                return {"type": "http.request", "body": b"", "more_body": False}
            delivered = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay_receive, send)

    @staticmethod
    async def _error(scope, receive, send, status_code: int, code: str):
        response = JSONResponse(
            status_code=status_code,
            content={
                "error": {"code": code, "message": code, "retryable": False},
                "meta": contract_meta(),
            },
        )
        await response(scope, receive, send)
@app.exception_handler(HTTPException)
async def contract_http_exception_handler(request: Request, exc: HTTPException):
    code = str(exc.detail) if isinstance(exc.detail, str) else "REQUEST_INVALID"
    correlation_id = getattr(request.state, "correlation_id", None)
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": code,
                "message": code,
                "retryable": exc.status_code >= 500,
            },
            "meta": {
                "request_id": str(__import__('uuid').uuid4()),
                "correlation_id": str(correlation_id or __import__('uuid').uuid4()),
                "contract_version": "dam-content.v1",
            },
        },
    )


@app.exception_handler(RequestValidationError)
async def contract_validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "REQUEST_INVALID",
                "message": "Request validation failed",
                "retryable": False,
            },
            "meta": {
                "request_id": str(__import__('uuid').uuid4()),
                "correlation_id": str(getattr(request.state, "correlation_id", None) or __import__('uuid').uuid4()),
                "contract_version": "dam-content.v1",
            },
        },
    )


async def validate_startup_configuration() -> None:
    # Gate on ENVIRONMENT, NOT on DEBUG.
    #
    # ``DEBUG`` used to short-circuit this entire function, and ``DEBUG=true``
    # reaches every DAM service through ``env_file: [.env]`` — one shared
    # key holding one service's debug flag switched off the production guards
    # for dam-api, dam-worker and dam-migrate alike. Because the default was
    # already safe (``False``) but no operator ever sets ``ENVIRONMENT``, the
    # fix is to make the *documented production switch* the thing that arms the
    # guards, and to fail closed when the value is unrecognised.
    environment = (settings.ENVIRONMENT or "").strip().lower()
    production_like = environment in {"prod", "production", "staging"}
    if production_like:
        if not settings.DATABASE_URL.startswith("postgresql"):
            raise RuntimeError("DATABASE_URL must use PostgreSQL in production")
        if "postgres:postgres@" in settings.DATABASE_URL or settings.STORAGE_ACCESS_KEY_ID == "minioadmin" or settings.STORAGE_SECRET_ACCESS_KEY == "minioadmin":
            raise RuntimeError("Default development credentials are forbidden in production")
        if settings.JWT_SECRET:
            raise RuntimeError("Legacy JWT secrets are disabled in production")
        if not settings.CONTENT_SERVICE_HMAC_CURRENT_SECRET or not settings.DAM_SERVICE_HMAC_CURRENT_SECRET:
            raise RuntimeError("Directional HMAC keys are required in production")
        if settings.STORAGE_BACKEND.strip().lower() in {"s3", "oss"}:
            if not settings.STORAGE_BUCKET_NAME and not settings.OSS_BUCKET_NAME:
                raise RuntimeError("Object storage configuration is incomplete")
            if not settings.STORAGE_ENDPOINT and not settings.OSS_ENDPOINT:
                raise RuntimeError("Object storage endpoint is required")
        if settings.REQUEST_BODY_MAX_BYTES <= 0:
            raise RuntimeError("Request body limit must be positive")
        if not settings.cors_origins or "*" in settings.cors_origins:
            raise RuntimeError("CORS origins must be an explicit allowlist")
        if any(not origin.startswith("https://") for origin in settings.cors_origins):
            raise RuntimeError("Production CORS origins must use HTTPS")
    elif environment not in {"dev", "development", "test", "local", "ci", ""}:
        # An unrecognised environment must not silently run unguarded.
        raise RuntimeError(
            f"ENVIRONMENT={settings.ENVIRONMENT!r} is not recognised; "
            "use development, test, staging or production"
        )
    if not production_like and settings.DEBUG:
        logging.getLogger(__name__).warning(
            "DAM_DEBUG_ENABLED environment=%s — startup guards are inactive and "
            "/docs is exposed; never run this way on a reachable host",
            environment or "(unset)",
        )


@app.exception_handler(StorageProviderError)
async def storage_exception_handler(request: Request, exc: StorageProviderError):
    return JSONResponse(status_code=503, content={
        "error": {"code": "STORAGE_PROVIDER_RETRYABLE", "message": "Object storage unavailable", "retryable": True},
        "meta": contract_meta(correlation_id=getattr(request.state, "correlation_id", None)),
    })


@app.exception_handler(Exception)
async def safe_exception_handler(request: Request, exc: Exception):
    logging.getLogger(__name__).error(
        "unhandled DAM exception path_ref=%s error_type=%s correlation_id=%s",
        redact_log_value(request.url.path),
        type(exc).__name__,
        getattr(request.state, "correlation_id", ""),
    )
    return JSONResponse(
        status_code=500,
        content={"error": {"code": "INTERNAL_ERROR", "message": "Internal server error", "retryable": False},
                 "meta": contract_meta(correlation_id=getattr(request.state, "correlation_id", None))},
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=[
        "Content-Type", "Idempotency-Key", "X-Service-Id", "X-Key-Id",
        "X-Timestamp", "X-Nonce", "X-Content-Signature", "X-Correlation-Id",
    ],
)
app.add_middleware(RequestBodyLimitMiddleware)

# 所有路由挂在 /api/v1/dam/{workspace_id}/ 下
# workspace_id 作为路径参数由各 router 声明
PREFIX = "/api/v1/dam/{workspace_id}"

app.include_router(iam.router, prefix="/api/v1")
app.include_router(upload_tasks.router, prefix=PREFIX)
app.include_router(folders_router, prefix=PREFIX)
app.include_router(media.router, prefix=PREFIX)
app.include_router(tag_dimensions_router, prefix=PREFIX)
app.include_router(videos.router, prefix=PREFIX)
app.include_router(review_tasks.router, prefix=PREFIX)
app.include_router(scripts_router, prefix=PREFIX)
# ``routers.proposals`` is deliberately NOT registered: the 6
# ``/proposals/local*`` routes had no caller in any surface
# (``close-content-unwired-surface-gaps``, removed requirement "DAM
# proposal module is exposed as a contract surface"). The
# ``dam.dam_proposals`` table and its Alembic migration history stay —
# only the route exposure is withdrawn.


@app.get("/health")
async def health():
    return {"status": "ok"}


