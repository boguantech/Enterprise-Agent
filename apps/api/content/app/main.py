import asyncio
import logging
import re
from contextlib import asynccontextmanager, suppress
from collections.abc import AsyncIterator
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.api.health import health_router
from app.config import CACHE_TAG, VERSION, settings
from app.exceptions import register_exception_handlers
from app.libs.jwt_utils import decode_token
from app.libs.access_log_security import install_sensitive_access_log_filter
from app.runtime_security import DEFAULT_SECRET_KEYS as _DEFAULT_SECRET_KEYS
from app.runtime_security import validate_runtime_security as _validate_runtime_security

install_sensitive_access_log_filter()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    import asyncio
    import logging
    import os

    from app.libs.log_buffer import get_log_handler
    handler = get_log_handler()
    root = logging.getLogger()
    root.addHandler(handler)
    if root.level > logging.INFO:
        root.setLevel(logging.INFO)
    # Ensure uvicorn error logs (tracebacks) also reach the buffer
    logging.getLogger("uvicorn.error").addHandler(handler)

    os.makedirs(settings.STORAGE_BASE_PATH, exist_ok=True)
    os.makedirs(os.path.join(settings.STORAGE_BASE_PATH, "composited"), exist_ok=True)

    logger.info("Cache tag: %s — rotates on every process start", CACHE_TAG)
    _validate_runtime_security()
    dam_mode = settings.DAM_INTEGRATION_MODE.strip().lower()
    if dam_mode == "real":
        from app.adapters.dam_contract import require_real_mode_configuration

        require_real_mode_configuration()
    elif dam_mode != "compat":
        raise RuntimeError("DAM_INTEGRATION_MODE must be compat or real")

    # 0a. Warn in development if SECRET_KEY is still the default.
    if settings.SECRET_KEY in _DEFAULT_SECRET_KEYS and not settings.DISABLE_AUTH:
        logger.warning(
            "\n"
            "═══ INSECURE SECRET_KEY ══════════════════════════════════\n"
            "  SECRET_KEY is still the default value.\n"
            "  Anyone can forge JWT tokens and impersonate any user.\n"
            "  Set a strong random SECRET_KEY in your .env file.\n"
            "═════════════════════════════════════════════════════════\n"
        )

    # 0b. Verify database connectivity early — surface credential mismatches
    #    loudly instead of letting every request silently 500.
    try:
        from sqlalchemy import text
        from app.database import async_session_factory
        async with async_session_factory() as session:
            await session.execute(text("SELECT 1"))
        logger.info("Database connection verified")
    except Exception as e:
        logger.error(
            "═══ DATABASE CONNECTION FAILED ═══\n"
            "  %s\n"
            "  DATABASE_URL starts with: %s…\n"
            "  \n"
            "  Common fix: check that DB_USER / DB_PASSWORD in your .env\n"
            "  match the credentials the PostgreSQL volume was created with.\n"
            "  If you renamed the project or changed deployment defaults, your\n"
            "  .env may still have the old credentials while the DB volume\n"
            "  uses the new defaults. Update .env or recreate the DB volume.\n"
            "═══════════════════════════════════",
            e, settings.DATABASE_URL[:40],
        )
        raise

    # 1. Run alembic migrations
    try:
        proc = await asyncio.create_subprocess_exec(
            "alembic", "upgrade", "head",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        stdout, _ = await proc.communicate()
        output = stdout.decode().strip() if stdout else ""
        if proc.returncode != 0:
            logger.error("alembic upgrade head failed:\n%s", output)
            raise RuntimeError(f"Alembic migration failed (exit code {proc.returncode})")
        if output:
            logger.info("alembic upgrade head:\n%s", output)
    except FileNotFoundError:
        logger.warning("alembic not found in PATH, skipping auto-migration")

    # 1b. Auto-seed LLM config from env vars when a complete global
    # endpoint is provided and no DB config exists. We intentionally do
    # not bake provider-specific token URLs or model names into seed data;
    # operators own those global values.
    if settings.effective_llm_api_key and settings.effective_llm_base_url and settings.effective_llm_model:
        try:
            from sqlalchemy import select

            from app.application.setting_service import create_llm_config
            from app.database import async_session_factory
            from app.models.llm_config import LLMConfig
            from app.schemas.setting import LLMConfigCreate

            async with async_session_factory() as _seed_session:
                existing = await _seed_session.scalar(select(LLMConfig).limit(1))
                if not existing:
                    await create_llm_config(
                        _seed_session,
                        LLMConfigCreate(
                            label="LLM (auto-seeded)",
                            provider="openai",
                            api_key=settings.effective_llm_api_key,
                            base_url=settings.effective_llm_base_url,
                            model_name=settings.effective_llm_model,
                        ),
                    )
                    logger.info("Auto-seeded LLM config from env vars")
        except Exception as e:
            logger.warning("Failed to auto-seed LLM config: %s", e)

    # 2. Seed shipped content-generation prompts into the user overlay
    # ($STORAGE_BASE_PATH/<category>/) so self-hosters discover the
    # writable path naturally instead of editing the shipped .md files
    # in their git checkout (which conflict on the next git pull).
    # Idempotent — see app/libs/prompt_overlay.py for the full rationale.
    try:
        from app.libs.prompt_overlay import seed_user_overlay
        seed_user_overlay()
    except Exception as e:
        logger.warning("prompt overlay seeding failed: %s", e)

    # 3. Background startup tasks (hash backfill + re-queue stuck parses)
    task = asyncio.create_task(_startup_recovery())
    task.add_done_callback(_log_task_exception)
    worker_task = None
    if settings.CONTENT_API_EMBEDDED_WORKER:
        from app.application.task_service import task_worker_loop

        worker_task = asyncio.create_task(task_worker_loop(), name="task-runner")
        worker_task.add_done_callback(_log_task_exception)
    else:
        logger.info("Embedded API task worker disabled; expecting a separate content-worker process")

    # 4. APP_URL sanity — surface-clarify rather than silently embed bogus
    # preview_urls in MCP responses. Agents receive useless URLs like
    # "http://nihao.com/..." when this is left as a placeholder.
    from app.config import settings as _settings
    _app_url = (_settings.APP_URL or "").strip().lower()
    _placeholders = ("nihao.com", "example.com", "change-me")
    if not _app_url or any(p in _app_url for p in _placeholders):
        logger.warning(
            "APP_URL appears to be a placeholder ('%s'). Preview URLs served via MCP will be suppressed "
            "until you set APP_URL to a public, agent-reachable URL in your .env or Settings → MCP.",
            _settings.APP_URL,
        )

    # 5. Start MCP Streamable HTTP session manager. When FastMCP is run
    # as a standalone app it does this via its own lifespan hook — but
    # we're mounting it behind our top-level dispatcher, which only
    # forwards lifespan to FastAPI. So we have to run the session
    # manager here to avoid a "Task group is not initialized" error on
    # the first /mcp request. (SSE transport doesn't need this — it
    # initializes per-connection inside sse_app.)
    from app.mcp_server import mcp as _mcp_server
    try:
        async with _mcp_server.session_manager.run():
            yield
    finally:
        if worker_task is not None:
            worker_task.cancel()
            with suppress(asyncio.CancelledError):
                await worker_task


def _log_task_exception(task: "asyncio.Task") -> None:
    """Log unhandled exceptions from background tasks."""
    import logging
    if task.cancelled():
        return
    exc = task.exception()
    if exc:
        logging.getLogger(__name__).error(
            "Background task %s failed: %s", task.get_name(), exc, exc_info=exc,
        )


async def _startup_recovery() -> None:
    """Backfill missing file hashes and re-queue stuck assets on startup."""
    import hashlib
    import logging
    import os

    from sqlalchemy import select

    from app.adapters.storage import LocalStorageAdapter
    from app.database import async_session_factory
    from app.models.asset import Asset

    storage = LocalStorageAdapter()

    try:
        # 1. Backfill file_hash for assets that predate the feature
        async with async_session_factory() as session:
            result = await session.execute(
                select(Asset).where(Asset.file_hash.is_(None), Asset.storage_uri.isnot(None))
            )
            assets_no_hash = list(result.scalars().all())
            backfilled = 0
            for asset in assets_no_hash:
                try:
                    path = storage.get_absolute_path(asset.storage_uri)
                    if os.path.exists(path):
                        with open(path, "rb") as f:
                            asset.file_hash = hashlib.sha256(f.read()).hexdigest()
                        backfilled += 1
                except Exception as e:
                    logger.warning("Hash backfill failed for asset %s: %s", asset.id, e)
            if backfilled:
                await session.commit()
                logger.info("Startup: backfilled file_hash for %d assets", backfilled)

        # 2. Rebind legacy accounts to their historical workspace and
        #    recover task rows left running by a worker crash.
        async with async_session_factory() as session:
            from app.application.workspace_binding_service import (
                consolidate_historical_user_workspace_bindings,
                ensure_single_account_workspaces,
            )
            from app.application.task_service import requeue_stale_running_tasks
            binding_changes, pruned_workspaces = await consolidate_historical_user_workspace_bindings(session)
            workspace_splits = await ensure_single_account_workspaces(session)
            recovered = await requeue_stale_running_tasks(session)
            if binding_changes or pruned_workspaces or workspace_splits or recovered:
                await session.commit()
            if binding_changes:
                logger.info("Startup: rebound %d historical account/workspace binding(s)", len(binding_changes))
            if pruned_workspaces:
                logger.info("Startup: pruned %d empty unbound workspace(s)", len(pruned_workspaces))
            if workspace_splits:
                logger.info("Startup: split %d shared account/workspace binding(s)", len(workspace_splits))
            if recovered:
                logger.info("Startup: recovered %d stale running tasks", recovered)

        # 3. Re-queue assets stuck in pending/processing from a previous run
        async with async_session_factory() as session:
            result = await session.execute(
                select(Asset.id).where(
                    Asset.parse_status.in_(["pending", "processing"]),
                    # DAM references need the referencing actor to read their
                    # source, so they are re-queued by that actor's next
                    # parse request instead of an actor-less startup pass.
                    #
                    # `is_distinct_from`, not `is_not`: `is_not` renders `IS NOT
                    # $1`, which Postgres rejects for a value comparison (it only
                    # accepts IS [NOT] NULL/TRUE/FALSE/UNKNOWN). The syntax error
                    # aborted this whole recovery step on every boot, so stuck
                    # assets were never re-queued.
                    Asset.source_domain.is_distinct_from("dam"),
                )
            )
            stuck_ids = [row[0] for row in result]

        if stuck_ids:
            logger.info("Startup: re-queuing %d stuck assets", len(stuck_ids))
            from app.application.task_service import enqueue_asset_parse
            async with async_session_factory() as session:
                for asset_id in stuck_ids:
                    await enqueue_asset_parse(session, asset_id)
                await session.commit()

        # 4. Reconcile the google media-provider mirror with the current
        # gemini LLM config. The mirror is normally maintained by hooks in
        # LLM CRUD, but pre-existing gemini rows (created before the hooks
        # landed) need a one-shot backfill — and we run it every boot so
        # operator edits straight into the DB don't leave the mirror stale.
        async with async_session_factory() as session:
            from app.application.setting_service import _sync_google_media_mirror
            await _sync_google_media_mirror(session)
            await session.commit()

    except Exception as e:
        logger.warning("Startup recovery encountered an error: %s", e, exc_info=True)


_fastapi_app = FastAPI(
    title="钱言AI",
    description="钱言AI marketing workspace — structure enterprise content data so teams can create, review, and distribute consistently.",
    version=VERSION,
    lifespan=lifespan,
    docs_url="/docs" if settings.api_docs_enabled else None,
    redoc_url="/redoc" if settings.api_docs_enabled else None,
    openapi_url="/openapi.json" if settings.api_docs_enabled else None,
)

_cors_origins = ["*"] if settings.CORS_ORIGINS.strip() == "*" else [
    o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()
]
_cors_allow_credentials = settings.CORS_ORIGINS.strip() != "*"
_fastapi_app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=_cors_allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)


MAX_BODY_SIZE = 300 * 1024 * 1024  # 300 MB


@_fastapi_app.middleware("http")
async def limit_body_size(request: Request, call_next):
    """Reject requests whose Content-Length exceeds 300 MB."""
    cl = request.headers.get("content-length")
    if cl and int(cl) > MAX_BODY_SIZE:
        return JSONResponse({"detail": "Request body too large (max 300 MB)"}, status_code=413)
    return await call_next(request)


# ── Cache-bust middleware ─────────────────────────────────────────────
#
# Problem: after a `docker compose up --build -d`, browsers still show
# stale /js/ and /css/ until the user hits F12 + Disable cache + reload.
# We flip the contract:
#   1. HTML is *always* revalidated (Cache-Control: no-cache). Unchanged
#      bytes come back as 304s, so bandwidth stays flat.
#   2. The HTML body is rewritten at serve time — every local reference
#      to /js/foo.js, /css/bar.css, /images/baz.png gets a ?v=<CACHE_TAG>
#      query-string suffix. CACHE_TAG rotates on every process start, so
#      a rebuild guarantees a fresh URL → the browser has no choice but
#      to re-download the file.
#   3. Static assets fetched WITH the ?v= param are treated as immutable
#      (max-age=1y). Browsers cache them forever until the URL changes.
#
# Net effect: zero user action needed after a rebuild. All future page
# loads pick up the new assets immediately.

_CACHE_BUST_SUFFIX = f"?v={CACHE_TAG}".encode()
# Matches local asset URLs in src/href attributes. Skips anything that
# already has a query (`?`) or fragment (`#`) so re-runs are idempotent
# and externally-versioned CDN paths don't get double-tagged.
_ASSET_HREF_RE = re.compile(rb'(src|href)="(/(?:js|css|images)/[^"?#]+)"')


def _rewrite_asset_ref(m: "re.Match[bytes]") -> bytes:
    return m.group(1) + b'="' + m.group(2) + _CACHE_BUST_SUFFIX + b'"'


@_fastapi_app.middleware("http")
async def cache_control(request: Request, call_next):
    response = await call_next(request)
    content_type = (response.headers.get("content-type") or "").lower()
    path = request.url.path

    # HTML: rewrite asset refs + force revalidation.
    if "text/html" in content_type:
        body = b""
        async for chunk in response.body_iterator:
            body += chunk if isinstance(chunk, (bytes, bytearray)) else chunk.encode()
        body = _ASSET_HREF_RE.sub(_rewrite_asset_ref, body)
        headers = dict(response.headers)
        headers["cache-control"] = "no-store, no-cache, must-revalidate, max-age=0"
        headers["pragma"] = "no-cache"
        headers["expires"] = "0"
        headers["content-length"] = str(len(body))
        # Length changed — drop any chunked-transfer markers the original
        # response may have carried so downstream honors the new length.
        headers.pop("transfer-encoding", None)
        # Strip validators: StaticFiles populates Last-Modified/ETag from
        # the file's mtime, but our rewritten body changes every process
        # start (new CACHE_TAG). If we left the validators, browsers would
        # send If-Modified-Since on next load, StaticFiles would return 304,
        # and the browser would keep its stale pre-rewrite cached HTML.
        # Drop them → browser has no basis to 304 → always gets fresh body.
        headers.pop("last-modified", None)
        headers.pop("etag", None)
        return Response(
            content=body,
            status_code=response.status_code,
            headers=headers,
            media_type="text/html",
        )

    # Static assets served with a ?v= param are content-addressed — safe
    # to cache aggressively. Without the param (someone typed /js/foo.js
    # directly), let the default short-cache behavior stand.
    if path.startswith(("/js/", "/css/", "/images/")) and request.query_params.get("v"):
        response.headers["cache-control"] = "public, max-age=31536000, immutable"

    return response


# ── Admin / configuration paths ─────────────────────────────────────────
#
# Paths that must require a real authenticated owner regardless of which
# non-owner identity reached the middleware (open-access fallback or future
# identity types). These leak secrets (API keys, MCP
# tokens) on read OR mutate the deployment on write — neither is
# something a shared-link visitor or an unconfigured deployment should
# get for free.
#
# ALL_PREFIXES: every method blocked (GET responses include API keys).
# WRITE_PREFIXES: only mutating methods blocked (GETs power content apps).
ADMIN_ALL_PREFIXES: tuple[str, ...] = ("/api/v1/settings/", "/api/v1/admin/")
ADMIN_WRITE_PREFIXES: tuple[str, ...] = ("/api/v1/brandkits/", "/api/v1/knowledge/")
ADMIN_WRITE_METHODS: frozenset[str] = frozenset({"POST", "PUT", "PATCH", "DELETE"})

# Open-access is intentionally narrow. Fresh deployments without an MCP token
# may expose a few harmless utility endpoints before the operator signs in, but
# tenant data APIs must still require authentication.
OPEN_ACCESS_ALLOWLIST: tuple[tuple[str, str], ...] = (
    # ``GET /api/v1/ai/status`` was here until
    # ``close-content-unwired-surface-gaps`` removed the route itself
    # (no caller in any surface); keeping the entry would advertise a
    # path that no longer exists. The other probes below stay.
    ("POST", "/api/v1/ai/extract-text"),
    ("POST", "/api/v1/ai/infer-offer-knowledge"),
    ("POST", "/api/v1/ai/infer-offer-knowledge-stream"),
    ("POST", "/api/v1/feedback"),
)


def _path_matches_prefix(path: str, prefix: str) -> bool:
    """True if ``path`` is governed by ``prefix`` —— either the
    collection root itself (``/api/v1/brandkits``) OR any sub-path
    (``/api/v1/brandkits/abc``). Plain ``startswith(prefix)`` with
    the trailing-slash form misses the collection-root case (a real
    POST target for "create resource" — that's exactly the gap that
    let no-auth callers POST to /brandkits and /knowledge in earlier
    v1.3.x snapshots). Plain ``startswith`` without the slash would
    over-match (``/brandkits-something-else``); requiring exact OR
    sub-path is the precise rule.
    """
    bare = prefix.rstrip("/")
    return path == bare or path.startswith(bare + "/")


def _is_admin_path(method: str, path: str) -> bool:
    """True iff this (method, path) names a configuration / admin
    operation that must be restricted to real authenticated owners.

    Used by open-access middleware so configuration remains owner-only.
    """
    if any(_path_matches_prefix(path, p) for p in ADMIN_ALL_PREFIXES):
        return True
    if method in ADMIN_WRITE_METHODS and any(_path_matches_prefix(path, p) for p in ADMIN_WRITE_PREFIXES):
        return True
    return False


def _open_access_allowed(method: str, path: str) -> bool:
    return any(method == m and _path_matches_prefix(path, p) for m, p in OPEN_ACCESS_ALLOWLIST)


def _required_domain(path: str) -> str | None:
    """Which domain a protected path belongs to, or None when domain-neutral.

    ``/api/v1/auth/*`` is the session surface: an identity must be able to read
    its own session and sign out even when no domain is sold to it, so it carries
    no domain gate at all. ``/api/v1/dam-proxy/*`` is the DAM domain surface served
    by Content, so it gates on DAM access — gating it on Content access would lock
    a DAM-only identity (``content_role='none'``) out of its own domain. Everything
    else under ``/api/`` is the Content domain.
    """
    if path.startswith("/api/v1/auth/"):
        return None
    if path.startswith("/api/v1/dam-proxy/"):
        return "dam"
    return "content"


@_fastapi_app.middleware("http")
async def auth_middleware(request: Request, call_next):
    path = request.url.path

    # Guest authentication has been removed. Reject every legacy cookie before
    # route dispatch, including non-API paths, and expire it in the same
    # response. This prevents a stale long-lived cookie from falling through to
    # open access or reaching a former Portal/business handler.
    if request.cookies.get("od_guest"):
        response = JSONResponse({"detail": "Guest access has been removed"}, status_code=401)
        response.delete_cookie("od_guest", path="/")
        return response

    # Only protect /api/* routes
    if not path.startswith("/api/"):
        return await call_next(request)

    # Public auth endpoints (no token required)
    PUBLIC = {
        "/api/v1/auth/setup-status",
        "/api/v1/auth/setup",
        "/api/v1/auth/signin",
        "/api/v1/auth/signout",
        "/api/v1/auth/forgot-password",
        "/api/v1/auth/reset-password",
        "/api/v1/feishu-bot/commands",
        "/api/v1/feishu-bot/events",
        "/api/v1/publish/callback",
        "/api/v1/integrations/dam/events",
        "/api/v1/integrations/dam/visual-tags",
        "/health",
    }
    service_projection_path = (
        path == "/api/v1/publish/jobs"
        or re.fullmatch(
            r"/api/v1/publish/jobs/[0-9a-fA-F-]{36}",
            path,
        )
        is not None
    )
    if request.headers.get("X-Service-Id") == "dam" and service_projection_path:
        return await call_next(request)

    if path in PUBLIC:
        return await call_next(request)

    # Allow bypass in test/dev mode
    if settings.DISABLE_AUTH:
        return await call_next(request)

    # 1. Try cookie-based JWT auth (owner session)
    token = request.cookies.get("od_access_token")
    if token:
        try:
            payload = decode_token(token)
        except Exception:
            # Stale or expired cookie. Don't 401 here — fall through to
            # the other auth paths (Bearer / open-access). On a
            # locked deployment the request still ends up at step 4's
            # "Not authenticated" 401; on an open-access deployment it
            # passes as SENTINEL_NO_AUTH instead of locking the user
            # out behind a dead cookie they can't easily clear.
            pass
        else:
            from app.application.domain_grant_service import domain_access_granted
            from app.database import async_session_factory
            from app.models.user import User
            from uuid import UUID

            domain = _required_domain(path)
            try:
                async with async_session_factory() as session:
                    user = await session.get(User, UUID(str(payload["user_id"])))
                    granted = domain is None or await domain_access_granted(session, user, domain)
            except Exception:
                user = None
                granted = False
            if user is None or not user.is_active:
                response = JSONResponse({"detail": "Not authenticated"}, status_code=401)
                response.delete_cookie("od_access_token", path="/")
                return response
            if not granted:
                detail = "DAM access is not enabled" if domain == "dam" else "Content access is not enabled"
                return JSONResponse({"detail": detail}, status_code=403)
            request.state.user_id = payload["user_id"]
            return await call_next(request)

    # 2. Try Bearer token auth
    # Priority: JWT (user access_token) → MCP token (API key)
    auth_header = request.headers.get("authorization", "")
    if auth_header.startswith("Bearer "):
        raw_token = auth_header[7:]

        # 2a. Try JWT decode first (content user access_token)
        try:
            payload = decode_token(raw_token)
            from app.application.domain_grant_service import domain_access_granted
            from app.database import async_session_factory
            from app.models.user import User
            from uuid import UUID

            domain = _required_domain(path)
            async with async_session_factory() as session:
                user = await session.get(User, UUID(str(payload["user_id"])))
                if user and user.is_active and (
                    domain is None or await domain_access_granted(session, user, domain)
                ):
                    request.state.user_id = payload["user_id"]
                    return await call_next(request)
        except Exception:
            pass

        # 2b. Fall back to MCP token (CLI / API key access)
        import hashlib
        from sqlalchemy import select
        from app.database import async_session_factory
        from app.models.mcp_token import McpToken

        token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
        try:
            async with async_session_factory() as session:
                match = await session.scalar(
                    select(McpToken).where(McpToken.token_hash == token_hash)
                )
            from datetime import datetime, timezone
            if match and match.is_active and match.workspace_id and match.created_by_user_id and (
                match.expires_at is None or match.expires_at > datetime.now(timezone.utc)
            ):
                from app.api.auth import SENTINEL_API_TOKEN
                request.state.user_id = SENTINEL_API_TOKEN
                return await call_next(request)
        except Exception:
            pass
        return JSONResponse({"detail": "Invalid API token"}, status_code=401)

    # 3. "No tokens configured" open-access fallback.
    # Mirrors the MCP endpoint's policy in ``_mcp_token_check``: when the
    # deployment has never minted an MCP token, treat unauthenticated
    # requests as allowed. Rationale:
    #   * The MCP path already behaves this way — an agent-caller on a
    #     fresh deployment can hit /mcp/* without a token. Having /api/*
    #     diverge ("MCP open, API locked") was the bug surfacing as
    #     "openlucid refuses to work even though no tokens are set".
    #   * Once the operator mints a token (Web UI → Settings → MCP), BOTH
    #     /mcp/* and /api/* require it — consistent lock/unlock semantics.
    #   * The owner's WebUI still uses cookie auth (step 1 above), so
    #     minting a token doesn't lock the owner out of the browser.
    # Skipped when ``DISABLE_AUTH`` is explicitly False (via an env, for
    # hardened deployments — unaffected here since DISABLE_AUTH was
    # already handled above).
    # IMPORTANT: scope this except to the DB lookup ONLY. Wrapping
    # ``call_next(request)`` in the same try would swallow any downstream
    # handler exception (e.g. an AttributeError in a service method) and
    # convert it into a misleading 401 "Not authenticated" — that's how
    # the v1.2.2-era OfferService.list indentation bug masqueraded as an
    # auth problem for ~30 minutes of debugging.
    open_access = False
    if settings.ALLOW_OPEN_ACCESS:
        try:
            from sqlalchemy import func, select
            from app.database import async_session_factory
            from app.models.mcp_token import McpToken

            async with async_session_factory() as session:
                token_count = await session.scalar(select(func.count()).select_from(McpToken))
            open_access = not token_count
        except Exception:
            # DB lookup failed — better to reject than to accidentally open
            # under an error path.
            open_access = False

    if open_access:
        # Even in open-access mode, configuration / admin surfaces
        # require real authentication. A signed-out visitor on a
        # fresh deployment must NOT be able to read API keys via
        # /settings/* or rewrite the KB / brandkit. Once the
        # operator signs in (cookie JWT) or mints an MCP token,
        # those sessions reach the path above and bypass this gate.
        if _is_admin_path(request.method, path):
            return JSONResponse({"detail": "Sign in required"}, status_code=401)
        if not _open_access_allowed(request.method, path):
            return JSONResponse({"detail": "Sign in required"}, status_code=401)

        from app.api.auth import SENTINEL_NO_AUTH
        request.state.user_id = SENTINEL_NO_AUTH
        return await call_next(request)

    return JSONResponse({"detail": "Not authenticated"}, status_code=401)


register_exception_handlers(_fastapi_app)

_fastapi_app.include_router(health_router)
_fastapi_app.include_router(api_router, prefix="/api/v1")


# Return an empty favicon response so the browser doesn't keep showing the
# removed legacy logo in the tab bar. Registered BEFORE the "/" static mount
# so the route wins the match. Accepts GET (browsers) and HEAD (crawlers).
@_fastapi_app.api_route("/favicon.ico", methods=["GET", "HEAD"], include_in_schema=False)
async def _favicon():
    return Response(status_code=204)


Path(settings.STORAGE_BASE_PATH).mkdir(parents=True, exist_ok=True)
_fastapi_app.mount("/uploads", StaticFiles(directory=settings.STORAGE_BASE_PATH), name="uploads")
_fastapi_app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")


# ── MCP: completely isolated from FastAPI middleware chain ─────────
#
# BaseHTTPMiddleware wraps ALL response bodies in a streaming pipeline
# that breaks SSE (causes AssertionError + ClosedResourceError).
# Mounting MCP inside FastAPI means it goes through that pipeline.
#
# Solution: top-level ASGI dispatcher routes /mcp/* to the MCP app
# BEFORE FastAPI's middleware stack ever sees the request.

from app.mcp_server import mcp as mcp_server  # noqa: E402

# Dual-transport MCP exposure:
#   /mcp/sse       → SSE (legacy transport — Claude Code, Cursor, OpenClaw)
#   /mcp           → Streamable HTTP (modern transport — Hermes, newer SDKs)
#
# Both transports share the same tool registry + token auth. Clients that
# implement only one of the two can pick the matching URL. This keeps the
# server future-proof: Streamable HTTP is the MCP spec's direction of
# travel (SSE is being deprecated), but we can't drop SSE yet because
# most deployed clients still speak it.
_mcp_sse_app = mcp_server.sse_app()
_mcp_streamable_app = mcp_server.streamable_http_app()


async def _asgi_json_response(send, status: int, body: dict):
    """Send a JSON error response via raw ASGI."""
    import json as _json
    payload = _json.dumps(body).encode()
    await send({
        "type": "http.response.start",
        "status": status,
        "headers": [
            [b"content-type", b"application/json"],
            [b"content-length", str(len(payload)).encode()],
        ],
    })
    await send({"type": "http.response.body", "body": payload})


async def _mcp_token_check(scope, receive, send) -> bool:
    """Check MCP token auth. Returns True if request is allowed.
    Production always requires an existing McpToken. Explicit open access is
    limited to non-production bootstrap environments."""
    import hashlib
    from sqlalchemy import select, func
    from app.database import async_session_factory
    from app.models.mcp_token import McpToken

    headers = dict(scope.get("headers", []))
    auth_header = (headers.get(b"authorization", b"")).decode()

    if not auth_header.startswith("Bearer "):
        await _asgi_json_response(send, 401, {"detail": "MCP token required"})
        return False

    # Token provided — validate it (single query)
    raw_token = auth_header[7:]
    from app.mcp_security import current_principal, decode_delegation
    # Assistant turns use a short-lived, stateless delegation JWT. It is
    # deliberately checked before the database-backed external token path.
    if raw_token.count(".") == 2:
        try:
            principal = decode_delegation(raw_token)
            from app.models.user import User
            from app.security_roles import can_manage_content_accounts, is_super_admin
            async with async_session_factory() as session:
                actor = await session.get(User, principal.actor_id)
            if not can_manage_content_accounts(actor):
                await _asgi_json_response(send, 403, {"detail": "Assistant MCP is restricted to Content administrators"})
                return False
            if not is_super_admin(actor) and getattr(actor, "workspace_id", None) is not None and getattr(actor, "workspace_id") != principal.workspace_id:
                await _asgi_json_response(send, 403, {"detail": "Assistant delegation Workspace is not authorized"})
                return False
            current_principal.set(principal)
            return True
        except Exception:
            await _asgi_json_response(send, 401, {"detail": "Invalid MCP delegation"})
            return False
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
    async with async_session_factory() as session:
        match = await session.scalar(
            select(McpToken).where(McpToken.token_hash == token_hash)
        )
        from app.mcp_security import principal_from_scoped_token
        try:
            principal = principal_from_scoped_token(match)
        except Exception:
            await _asgi_json_response(send, 401, {"detail": "Invalid MCP token"})
            return False
        from app.models.user import User
        from app.security_roles import can_manage_content_accounts, is_super_admin
        actor = await session.get(User, principal.actor_id)
        if not can_manage_content_accounts(actor):
            await _asgi_json_response(send, 403, {"detail": "MCP is restricted to Content administrators"})
            return False
        if not is_super_admin(actor) and getattr(actor, "workspace_id", None) is not None and getattr(actor, "workspace_id") != principal.workspace_id:
            await _asgi_json_response(send, 403, {"detail": "MCP token Workspace is not authorized for this actor"})
            return False
        # Record usage — feeds the "Connected Agents" list in Settings.
        from datetime import datetime, timezone
        match.last_used_at = datetime.now(timezone.utc)
        await session.commit()
    current_principal.set(principal)
    return True


async def _assistant_model_gateway(scope, receive, send) -> None:
    """Private NDJSON model gateway used only by the Node PI service."""
    import json as _json
    from app.mcp_security import decode_delegation
    headers = dict(scope.get("headers", []))
    from app.observability import current_traceparent, normalize_traceparent, trace_span
    traceparent = normalize_traceparent(headers.get(b"traceparent", b"").decode())
    trace_token = current_traceparent.set(traceparent)
    raw = headers.get(b"x-assistant-delegation", b"").decode()
    try:
        decode_delegation(raw)
    except Exception:
        await _asgi_json_response(send, 401, {"detail": "Invalid Assistant delegation"})
        return
    chunks: list[bytes] = []
    while True:
        event = await receive()
        if event.get("type") == "http.disconnect":
            return
        chunks.append(event.get("body", b""))
        if not event.get("more_body"):
            break
    try:
        payload = _json.loads(b"".join(chunks) or b"{}")
        from app.adapters.ai import StubAIAdapter, get_ai_adapter
        from app.database import async_session_factory
        async with trace_span(traceparent, "model.stream", component="python-model"):
            async with async_session_factory() as session:
                adapter = await get_ai_adapter(session, scene_key="assistant", config_id=payload.get("config_id"), model_override=payload.get("model_override"))
                if isinstance(adapter, StubAIAdapter) or not hasattr(adapter, "stream_agent"):
                    raise RuntimeError("ASSISTANT_PROVIDER_NATIVE_TOOLS_REQUIRED")
                await send({"type": "http.response.start", "status": 200, "headers": [[b"content-type", b"application/x-ndjson"], [b"cache-control", b"no-cache"]]})
                async for item in adapter.stream_agent(
                    payload.get("messages") or [],
                    payload.get("tools") or [],
                    tool_choice=payload.get("tool_choice", "auto"),
                    temperature=float(payload.get("temperature", 0.35)),
                    max_tokens=int(payload.get("max_tokens", 4096)),
                    abort_signal=None,
                ):
                    await send({"type": "http.response.body", "body": (_json.dumps(item, ensure_ascii=False, default=str) + "\n").encode(), "more_body": True})
                await send({"type": "http.response.body", "body": b"", "more_body": False})
    except Exception as exc:
        # Keep provider responses and credentials out of the HTTP body. The
        # client receives a stable business error and can correlate details
        # through the request trace in server logs.
        logger.warning(
            "assistant model gateway failed code=%s status=%s",
            getattr(exc, "code", None) or exc.__class__.__name__,
            getattr(exc, "status_code", None) or getattr(exc, "status", None) or 0,
        )
        await _asgi_json_response(send, 502, {"detail": "Assistant model gateway failed", "code": "ASSISTANT_MODEL_GATEWAY_FAILED"})
    finally:
        current_traceparent.reset(trace_token)


class _TopLevelDispatcher:
    """Top-level ASGI app that routes MCP traffic to the right transport
    and everything else to FastAPI. MCP apps stay outside FastAPI's
    middleware stack because BaseHTTPMiddleware wraps response bodies in
    a streaming pipeline that breaks both SSE and streamable-http.

    Routing:
      /mcp            → streamable_http_app (Streamable HTTP transport)
      /mcp/sse        → sse_app (SSE transport, legacy)
      /mcp/messages/* → sse_app (SSE's back-channel POST endpoint)
      else            → FastAPI (all the REST routes + static frontend)
    """

    def __init__(self, fastapi_app, mcp_sse_app, mcp_streamable_app):
        self.fastapi_app = fastapi_app
        self.mcp_sse_app = mcp_sse_app
        self.mcp_streamable_app = mcp_streamable_app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            # Forward lifespan to FastAPI (DB migrations, startup tasks, etc.).
            # MCP transports manage per-connection lifecycles internally.
            return await self.fastapi_app(scope, receive, send)

        if scope["type"] == "http":
            path = scope.get("path", "")

            if path == "/internal/assistant/model-stream":
                return await _assistant_model_gateway(scope, receive, send)

            # Streamable HTTP: exact /mcp (with optional trailing slash).
            # Client libraries typically POST JSON-RPC here; the streamable
            # app's internal router also expects the literal path "/mcp",
            # so we pass scope through unchanged (no prefix strip).
            if path == "/mcp" or path == "/mcp/":
                from app.mcp_security import current_principal
                from app.observability import current_traceparent, normalize_traceparent
                headers = dict(scope.get("headers", []))
                trace_token = current_traceparent.set(
                    normalize_traceparent(headers.get(b"traceparent", b"").decode())
                )
                principal_token = current_principal.set(None)
                try:
                    if not await _mcp_token_check(scope, receive, send):
                        return
                    # Normalize to /mcp so the internal route matches.
                    if path == "/mcp/":
                        scope = dict(scope)
                        scope["path"] = "/mcp"
                    return await self.mcp_streamable_app(scope, receive, send)
                finally:
                    current_principal.reset(principal_token)
                    current_traceparent.reset(trace_token)

            # SSE transport: /mcp/sse, /mcp/messages/...
            # The SSE app expects paths without the /mcp prefix.
            if path.startswith("/mcp/"):
                from app.mcp_security import current_principal
                from app.observability import current_traceparent, normalize_traceparent
                headers = dict(scope.get("headers", []))
                trace_token = current_traceparent.set(
                    normalize_traceparent(headers.get(b"traceparent", b"").decode())
                )
                principal_token = current_principal.set(None)
                try:
                    scope = dict(scope)
                    scope["path"] = path[4:] or "/"
                    scope["root_path"] = scope.get("root_path", "") + "/mcp"
                    if not await _mcp_token_check(scope, receive, send):
                        return
                    return await self.mcp_sse_app(scope, receive, send)
                finally:
                    current_principal.reset(principal_token)
                    current_traceparent.reset(trace_token)

        return await self.fastapi_app(scope, receive, send)


# This is the ASGI app that uvicorn runs.
# `/mcp`         → Streamable HTTP app (Hermes, newer SDKs)
# `/mcp/sse/*`   → SSE app (Claude Code, Cursor, OpenClaw, ...)
# `/*`           → FastAPI app (with full middleware stack)
app = _TopLevelDispatcher(_fastapi_app, _mcp_sse_app, _mcp_streamable_app)
