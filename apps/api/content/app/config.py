import secrets

from pydantic import AliasChoices, Field, field_validator

# The published placeholders. Declared here rather than imported from
# `runtime_security`, which imports this module — importing it back would be a
# cycle. `runtime_security.DEFAULT_SECRET_KEYS` must stay equal to this set.
DEFAULT_SECRET_KEYS = frozenset(
    {
        "change-me-in-production-use-a-long-random-string",
        "change-me-in-production",
    }
)
from pydantic_settings import BaseSettings

VERSION = "1.6.4"


def normalize_async_database_url(value: str) -> str:
    """Return a database URL with a driver compatible with async SQLAlchemy.

    PostgreSQL's bare ``postgresql://`` URL resolves to the synchronous
    psycopg2 driver.  The application owns an async engine, so normalize the
    common bare/synchronous PostgreSQL forms at the configuration boundary.
    Other schemes are preserved for SQLite tests and future adapters.
    """
    raw = str(value or "").strip()
    if raw.startswith("postgres://"):
        raw = "postgresql://" + raw[len("postgres://") :]
    for prefix in ("postgresql://", "postgresql+psycopg2://"):
        if raw.startswith(prefix):
            return "postgresql+asyncpg://" + raw[len(prefix) :]
    return raw

# Browser cache-bust token. VERSION alone isn't enough — we don't bump it
# for every frontend tweak, but we still need users to see the change on
# the next page load (not after F12 + hard-reload). A random suffix is
# regenerated every process start, so any docker rebuild (new container →
# new process) rotates this automatically. Served HTML has every local
# /js/, /css/, /images/ URL rewritten with ?v=<CACHE_TAG>; those URLs are
# then marked immutable so the browser caches them until the tag changes.
CACHE_TAG = f"{VERSION}-{secrets.token_hex(4)}"


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env file."""

    DATABASE_URL: str = "postgresql+asyncpg://openlucid:openlucid@localhost:5432/openlucid"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        return normalize_async_database_url(value)
    STORAGE_BASE_PATH: str = "./uploads"
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000
    LOG_LEVEL: str = "INFO"
    ENVIRONMENT: str = "production"

    # Auth rate limiting (app/libs/rate_limit.py). Configurable because the
    # acceptance harness signs in as the same seeded account many times per
    # minute, which legitimately exceeds a production brute-force budget; that
    # harness must be able to raise the limit explicitly rather than the limit
    # being hard-coded. Keep the defaults tight on any reachable deployment.
    AUTH_RATE_LIMIT_MAX_REQUESTS: int = 5
    AUTH_RATE_LIMIT_WINDOW_SECONDS: int = 60

    @property
    def api_docs_enabled(self) -> bool:
        """Interactive/OpenAPI documentation is never exposed in production."""
        return self.ENVIRONMENT.strip().lower() in {"development", "test"}

    @field_validator("ENVIRONMENT", mode="after")
    @classmethod
    def reject_unknown_environment(cls, value: str) -> str:
        # Fail closed on a typo. ``ENVIRONMENT=prodction`` previously fell
        # through to the development branch and silently disabled every
        # production guard in runtime_security.
        normalised = (value or "").strip().lower()
        if normalised not in {
            "dev",
            "development",
            "test",
            "local",
            "ci",
            "staging",
            "prod",
            "production",
        }:
            raise ValueError(
                f"ENVIRONMENT={value!r} is not recognised; "
                "use development, test, staging or production"
            )
        return value

    @field_validator("SECRET_KEY", mode="after")
    @classmethod
    def require_strong_secret_key(cls, value: str) -> str:
        """Reject a missing or published SECRET_KEY wherever ENVIRONMENT says.

        Runs unconditionally rather than only in production: an unset
        ENVIRONMENT is exactly the case that used to let the published default
        through, and a JWKS-signing key is not a value that should ever have a
        silent fallback. Development/test processes set it explicitly.
        """
        if not (value or "").strip() or value in DEFAULT_SECRET_KEYS:
            raise ValueError(
                "SECRET_KEY is unset or still the published placeholder. Generate one with "
                "`openssl rand -hex 32` and set it in the deployment environment; see "
                "apps/api/content/.env.example."
            )
        return value

    # Auth
    # No published default. `SECRET_KEY` used to default to
    # "change-me-in-production-use-a-long-random-string" — the exact value
    # shipped in the tracked `apps/api/content/.env.example`. The
    # `validate_runtime_security` guard rejects that literal in production, but
    # it only runs when ENVIRONMENT says production, so an unset ENVIRONMENT
    # meant the deployment signed JWTs with a value published in the repo. An
    # empty default makes the omission fail loudly wherever `create_access_token`
    # is first called, independent of ENVIRONMENT.
    SECRET_KEY: str = ""
    JWT_EXPIRE_HOURS: int = 168
    CONTENT_GLOBAL_ADMIN_EMAILS: str = ""

    # Email (optional — if neither configured, reset URL is logged instead)
    MAIL_TYPE: str = ""  # "resend" or "smtp"; empty = disabled
    MAIL_FROM: str = "no-reply@openlucid.com"

    # Resend
    RESEND_API_KEY: str = ""

    # SMTP
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""

    # Feedback widget — when FEEDBACK_TO_EMAIL is set + a mail provider is
    # configured, submissions are emailed to that address. Otherwise the
    # widget only shows when FEEDBACK_FALLBACK_URL is explicitly configured.
    FEEDBACK_TO_EMAIL: str = ""
    FEEDBACK_FALLBACK_URL: str = ""

    APP_URL: str = "http://localhost:8000"

    # CORS
    CORS_ORIGINS: str = "*"

    # Set true to skip auth (e.g. in tests)
    DISABLE_AUTH: bool = False
    ALLOW_OPEN_ACCESS: bool = False
    CONTENT_API_EMBEDDED_WORKER: bool = True
    PI_RUNTIME_URL: str = "http://pi-runtime:8787"
    PI_RUNTIME_TIMEOUT_SECONDS: float = 600.0
    OTEL_EXPORTER_OTLP_ENDPOINT: str = ""

    # OpenAI-compatible Images API model name. Override when a provider
    # uses a deployment-specific model identifier.
    IMAGE_MODEL: str = ""
    # Runtime-selected image adapter. Provider-specific deployments should
    # inject IMAGE_PROVIDER/IMAGE_API_KEY/IMAGE_BASE_URL instead of requiring
    # application code changes.
    IMAGE_PROVIDER: str = ""
    IMAGE_API_KEY: str = ""
    IMAGE_BASE_URL: str = ""
    # Endpoint paths are provider facts, not code facts. Both are joined onto
    # IMAGE_BASE_URL: a leading "/" anchors at the host root, any other value
    # is relative to the base — the same convention LLM_BASE_URL implies for
    # its "/chat/completions". No vendor's path segment is baked into the
    # adapter, so switching vendors stays configuration-only.
    IMAGE_SUBMIT_PATH: str = "/v1/images/generations"
    IMAGE_TASK_PATH_TEMPLATE: str = "/v1/tasks/{task_id}"
    IMAGE_MAX_POLLS: int = 180
    IMAGE_POLL_INTERVAL_SECONDS: float = 2.0
    IMAGE_REQUEST_TIMEOUT_SECONDS: float = 20.0
    IMAGE_POLL_RETRY_ATTEMPTS: int = 5
    IMAGE_WALL_TIMEOUT_SECONDS: float = 600.0
    REFERENCE_UPLOAD_TTL_SECONDS: int = 86400

    # Oransim runtime consumed by Content prediction tasks.
    ORANSIM_BASE_URL: str = "http://oransim:8001"

    # DAM/Content contract adapter. Production remains compatibility mode until
    # an operator explicitly supplies every real-mode prerequisite.
    DAM_INTEGRATION_MODE: str = "compat"
    DAM_CONTRACT_VERSION: str = "dam-content.v1"
    DAM_SERVICE_ID: str = "content"
    DAM_EXPECTED_SERVICE_ID: str = "dam"
    DAM_API_BASE: str = Field(
        default="http://dam-api:8002",
        validation_alias=AliasChoices("DAM_API_BASE", "DAM_API_BASE_URL"),
    )
    DAM_HMAC_CURRENT_KEY_ID: str = ""
    DAM_HMAC_CURRENT_SECRET: str = ""
    DAM_HMAC_PREVIOUS_KEY_ID: str = ""
    DAM_HMAC_PREVIOUS_SECRET: str = ""
    # HMAC credentials used when Content verifies requests sent by DAM.
    DAM_SERVICE_HMAC_CURRENT_KEY_ID: str = ""
    DAM_SERVICE_HMAC_CURRENT_SECRET: str = ""
    DAM_SERVICE_HMAC_PREVIOUS_KEY_ID: str = ""
    DAM_SERVICE_HMAC_PREVIOUS_SECRET: str = ""
    DAM_CONNECT_TIMEOUT_SECONDS: float = 3.0
    DAM_TOTAL_TIMEOUT_SECONDS: float = 15.0
    DAM_HMAC_CLOCK_SKEW_SECONDS: int = 300
    DAM_NONCE_TTL_SECONDS: int = 600
    DAM_EVENT_RECEIPT_TTL_DAYS: int = 30
    DAM_CONTRACT_PROBE_VERIFIED: bool = False
    CONTENT_TASK_WORKER_READINESS_FILE: str = ""
    DAM_PROXY_MAX_BYTES: int = 50 * 1024 * 1024

    # External publishing executor runtime. Real browser/profile execution is
    # owned by the worker process, never by the API request lifecycle.
    CONTENT_EXECUTOR_ENABLED: bool = False
    CONTENT_EXECUTOR_FAKE: bool = False
    CONTENT_EXECUTOR_ARTIFACT_DIR: str = "executor-artifacts"
    CONTENT_EXECUTOR_ALLOW_DIRECT: bool = False
    CONTENT_EXECUTOR_COMMAND_TIMEOUT_SECONDS: int = 180
    CONTENT_EXECUTOR_PROFILE_ROOT: str = "profiles"
    OPENCLI_BIN: str = "opencli"
    WECHATSYNC_BRIDGE_BIN: str = ""
    WECHAT_OFFICIAL_API_BASE: str = "https://api.weixin.qq.com/cgi-bin"
    CONTENT_BROWSER_HANDOFF_BASE_URL: str = ""
    CONTENT_BROWSER_HANDOFF_TOKEN_TTL_SECONDS: int = 600
    CONTENT_BROWSER_HANDOFF_SECRET: str = ""
    CONTENT_BROWSER_RUNTIME_ENABLED: bool = False
    CONTENT_BROWSER_GATEWAY_ENABLED: bool = False
    CONTENT_BROWSER_WORKER_HOST: str = "content-worker"
    CONTENT_BROWSER_MAX_SESSIONS: int = 4
    CONTENT_BROWSER_VNC_PORT_BASE: int = 5901
    CONTENT_BROWSER_CDP_PORT_BASE: int = 9222
    CONTENT_BROWSER_CDP_RELAY_PORT_BASE: int = 9322
    CONTENT_BROWSER_SCREEN_GEOMETRY: str = "1440x900x24"
    CONTENT_BROWSER_CHROMIUM_BIN: str = "chromium"
    CONTENT_BROWSER_SESSION_IDLE_SECONDS: int = 900
    CONTENT_BROWSER_SESSION_ABSOLUTE_SECONDS: int = 1800
    CONTENT_BROWSER_NOVNC_ASSET_URL: str = "http://content-worker-novnc:6080"
    CONTENT_BROWSER_RUNTIME_READINESS_FILE: str = "/profiles/.content-worker-readiness.json"
    OPENCLI_BROWSER_EXTENSION_DIR: str = "/opt/opencli-extension"

    # Channel endpoint encryption.  The explicit key is preferred; SECRET_KEY
    # remains the local compatibility fallback so existing environments do not
    # need a second secret before new acceptance channels can be seeded.
    CONTENT_CHANNEL_ENCRYPTION_KEY: str = ""

    # LLM — auto-seeded on startup when set. Survives docker compose
    # down -v because the config is recreated from env vars every boot.
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = ""
    LLM_MODEL: str = ""
    # Budget for one non-streaming LLM call, split into a per-attempt ceiling and
    # an overall deadline. These were hardcoded (180s per attempt, 3 attempts),
    # so a slow model could occupy 180*3+6 = 546s — far past the 300s that nginx
    # and the Next.js rewrite proxy allow. The caller then got a 504 and, because
    # a disconnected request cancels the handler, nothing was persisted either.
    # ``LLM_TOTAL_BUDGET_SECONDS`` must stay under the proxy ceiling; each
    # attempt's timeout is clamped to whatever is left of it, so a retry can
    # still absorb a fast transient error without ever exceeding the budget.
    LLM_REQUEST_TIMEOUT_SECONDS: float = 180.0
    # 240s leaves ~60s under the 300s ceiling for the response (including an
    # error response) to be serialised and returned. 280s was too close: a
    # measured run hit the proxy ceiling at +300s and the caller got a 500.
    LLM_TOTAL_BUDGET_SECONDS: float = 240.0
    LLM_MAX_ATTEMPTS: int = 3
    # Reasoning effort for models that think before answering. This is the
    # dominant cost on such models, not the prompt: measured on the knowledge
    # prompt, 72% of completion tokens were reasoning tokens, and the call took
    # 183-272s. ``low`` cut it to 48s with every category still populated.
    # The provider rejects attempts to disable thinking entirely
    # ("该模型始终思考，不支持关闭思考；请使用 low、high 或 max"), so ``low`` is
    # the supported floor. Empty string omits the field for models that reject
    # it (non-reasoning models 400 on it), and the adapter falls back
    # automatically when the parameter is refused.
    LLM_REASONING_EFFORT: str = "low"
    # Private-env aliases used by the acceptance codexapis runtime.
    # They are accepted as input aliases only; the app stores the runtime
    # config as an OpenAI Chat-compatible LLM row after validation.
    ANTHROPIC_AUTH_TOKEN: str = ""
    ANTHROPIC_BASE_URL: str = ""
    ANTHROPIC_MODEL: str = ""

    @property
    def effective_llm_api_key(self) -> str:
        return (self.LLM_API_KEY or self.ANTHROPIC_AUTH_TOKEN or "").strip()

    @property
    def effective_llm_base_url(self) -> str:
        return (self.LLM_BASE_URL or self.ANTHROPIC_BASE_URL or "").strip()

    @property
    def effective_llm_model(self) -> str:
        return (self.LLM_MODEL or self.ANTHROPIC_MODEL or "").strip()

    # Feishu approval integration.
    FEISHU_APP_ID: str = ""
    FEISHU_APP_SECRET: str = ""
    FEISHU_BOT_VERIFICATION_TOKEN: str = ""
    FEISHU_TEST_APPROVAL_CODE: str = ""
    FEISHU_TEST_APPROVAL_NODE_ID: str = ""
    FEISHU_TEST_APPLICANT_USER_ID: str = ""
    FEISHU_TEST_APPLICANT_OPEN_ID: str = ""
    FEISHU_TEST_APPLICANT_PHONE: str = ""
    FEISHU_TEST_APPROVER_USER_ID: str = ""
    FEISHU_TEST_APPROVER_OPEN_ID: str = ""
    FEISHU_TEST_APPROVER_PHONE: str = ""
    ACCEPTANCE_FEISHU_WEBHOOK_URL: str = ""
    OPENLUCID_TEST_MERCHANT_ID: str = ""
    OPENLUCID_TEST_CREATION_ID: str = ""

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


settings = Settings()
