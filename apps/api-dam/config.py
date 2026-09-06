from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(BASE_DIR / ".env"), env_file_encoding="utf-8-sig", extra="ignore")

    # 数据库
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@postgres:5432/unified_platform"
    REDIS_URL: str = "redis://redis:6379/1"

    # JWT
    JWT_SECRET: str = "change-me"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_HOURS: int = 8

    # OSS
    STORAGE_BACKEND: str = "local"  # "oss" or "local"
    OSS_ACCESS_KEY_ID: str = ""
    OSS_ACCESS_KEY_SECRET: str = ""
    OSS_BUCKET_NAME: str = ""
    OSS_ENDPOINT: str = ""
    OSS_INTERNAL_ENDPOINT: str = ""
    OSS_PUBLIC_ENDPOINT: str = ""
    OSS_CALLBACK_URL: str = ""
    OSS_DOMAIN: str = ""

    # 上传/下载
    MEDIA_UPLOAD_EXPIRE_SECONDS: int = 600
    MEDIA_DOWNLOAD_EXPIRE_SECONDS: int = 3600
    FOLDER_DOWNLOAD_ASYNC_THRESHOLD_BYTES: int = 2 * 1024 ** 3
    FOLDER_DOWNLOAD_ZIP_EXPIRE_HOURS: int = 24
    ZIP_TEMP_DIR: str = "tmp_zip"

    # AI
    DASHSCOPE_API_KEY: str = ""

    # Content 服务
    CONTENT_API_BASE: str = "http://content-api:8001"
    CONTENT_CALLBACK_KEY: str = ""
    CONTENT_SERVICE_HMAC_CURRENT_KEY_ID: str = "content-dam-current"
    CONTENT_SERVICE_HMAC_CURRENT_SECRET: str = ""
    CONTENT_SERVICE_HMAC_PREVIOUS_KEY_ID: str = ""
    CONTENT_SERVICE_HMAC_PREVIOUS_SECRET: str = ""
    DAM_SERVICE_HMAC_CURRENT_KEY_ID: str = "dam-content-current"
    DAM_SERVICE_HMAC_CURRENT_SECRET: str = ""
    DAM_SERVICE_HMAC_PREVIOUS_KEY_ID: str = ""
    DAM_SERVICE_HMAC_PREVIOUS_SECRET: str = ""
    DAM_API_BASE: str = "http://dam-api:8002"

    DEBUG: bool = True

    @property
    def oss_server_endpoint(self) -> str:
        return self.OSS_INTERNAL_ENDPOINT or self.OSS_ENDPOINT

    @property
    def oss_public_host(self) -> str:
        return f"https://{self.OSS_BUCKET_NAME}.{self.OSS_PUBLIC_ENDPOINT}"


settings = Settings()



