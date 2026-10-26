from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent


def normalize_async_database_url(value: str) -> str:
    """Normalize PostgreSQL URLs before constructing DAM's async engine."""
    raw = str(value or "").strip()
    if raw.startswith("postgres://"):
        raw = "postgresql://" + raw[len("postgres://") :]
    for prefix in ("postgresql://", "postgresql+psycopg2://"):
        if raw.startswith(prefix):
            return "postgresql+asyncpg://" + raw[len(prefix) :]
    return raw


MAX_UPLOAD_BYTES = 500 * 1024 * 1024


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(BASE_DIR / ".env"), env_file_encoding="utf-8-sig", extra="ignore")

    # 数据库
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@postgres:5432/unified_platform"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        return normalize_async_database_url(value)

    # JWT
    JWT_SECRET: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_HOURS: int = 8

    # Provider-neutral object storage; oss_* names remain migration aliases.
    STORAGE_BACKEND: str = "local"  # "s3", "oss" (S3-compatible), or "local"
    STORAGE_PROVIDER: str = "s3"
    STORAGE_ENDPOINT: str = ""
    STORAGE_PUBLIC_ENDPOINT: str = ""
    STORAGE_ACCESS_KEY_ID: str = ""
    STORAGE_SECRET_ACCESS_KEY: str = ""
    STORAGE_BUCKET_NAME: str = ""
    STORAGE_REGION: str = "us-east-1"
    STORAGE_ADDRESSING_STYLE: str = "path"
    OSS_ACCESS_KEY_ID: str = ""
    OSS_ACCESS_KEY_SECRET: str = ""
    OSS_BUCKET_NAME: str = ""
    OSS_ENDPOINT: str = ""
    OSS_INTERNAL_ENDPOINT: str = ""
    OSS_PUBLIC_ENDPOINT: str = ""
    OSS_DOMAIN: str = ""

    # 上传/下载
    MEDIA_UPLOAD_EXPIRE_SECONDS: int = 600
    MEDIA_DOWNLOAD_EXPIRE_SECONDS: int = 3600
    FOLDER_DOWNLOAD_ASYNC_THRESHOLD_BYTES: int = 2 * 1024 ** 3
    FOLDER_DOWNLOAD_ZIP_EXPIRE_HOURS: int = 24
    ZIP_TEMP_DIR: str = "tmp_zip"
    REQUEST_BODY_MAX_BYTES: int = 2 * 1024 * 1024
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    TASK_LEASE_SECONDS: int = 300
    AI_TAG_MAX_ATTEMPTS: int = 3

    # Content 服务
    CONTENT_API_BASE: str = "http://content-api:8001"
    CONTENT_SERVICE_HMAC_CURRENT_KEY_ID: str = "content-dam-current"
    CONTENT_SERVICE_HMAC_CURRENT_SECRET: str = ""
    CONTENT_SERVICE_HMAC_PREVIOUS_KEY_ID: str = ""
    CONTENT_SERVICE_HMAC_PREVIOUS_SECRET: str = ""
    DAM_SERVICE_HMAC_CURRENT_KEY_ID: str = "dam-content-current"
    DAM_SERVICE_HMAC_CURRENT_SECRET: str = ""
    DAM_SERVICE_HMAC_PREVIOUS_KEY_ID: str = ""
    DAM_SERVICE_HMAC_PREVIOUS_SECRET: str = ""
    DAM_API_BASE: str = "http://dam-api:8002"

    DEBUG: bool = False

    # The documented production switch. `validate_startup_configuration`
    # arms the production guards on this value rather than on `DEBUG`, which
    # arrives from the shared .env and would otherwise let one service's debug
    # flag disarm every guard for dam-api, dam-worker and dam-migrate at once.
    ENVIRONMENT: str = "development"

    @property
    def api_docs_enabled(self) -> bool:
        """Interactive/OpenAPI documentation is never exposed outside dev."""
        return self.ENVIRONMENT.strip().lower() in {"dev", "development", "test", "local", "ci"}

    @property
    def oss_server_endpoint(self) -> str:
        return self.STORAGE_ENDPOINT or self.OSS_INTERNAL_ENDPOINT or self.OSS_ENDPOINT

    @property
    def oss_public_host(self) -> str:
        return self.STORAGE_PUBLIC_ENDPOINT or self.OSS_PUBLIC_ENDPOINT or self.OSS_ENDPOINT


settings = Settings()

